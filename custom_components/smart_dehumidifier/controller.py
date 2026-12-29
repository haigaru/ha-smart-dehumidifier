"""Bộ điều khiển: quyết định bật/tắt ổ cắm và phát hiện két nước đầy."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
import math

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_OFF,
    STATE_ON,
    UnitOfPower,
)
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import PowerConverter

from .const import (
    CONF_FULL_DELAY,
    CONF_FULL_WATTS,
    CONF_HUMIDITY,
    CONF_MIN_CYCLE,
    CONF_OFF_LEVEL,
    CONF_OFFSET,
    CONF_ON_LEVEL,
    CONF_POWER,
    CONF_SENSOR_TIMEOUT,
    CONF_SWITCH,
    CONF_TEMPERATURE,
    DOMAIN,
    MAX_LEVEL,
    MIN_GAP,
    MIN_LEVEL,
)

_LOGGER = logging.getLogger(__name__)

# Sau khi gửi lệnh, ổ cắm có thể báo lại trạng thái cũ trong chốc lát.
COMMAND_GRACE = timedelta(seconds=30)


class DehumidifierController:
    """is_on = người dùng cho phép chạy; desired = ổ cắm nên bật hay tắt."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.is_on = False
        self.desired: bool | None = None  # None: chưa biết trạng thái ổ cắm
        self.tank_full: bool | None = None
        self.sensor_humidity: float | None = None
        self._humidity_seen = dt_util.utcnow()
        self._switched_at: datetime | None = None
        self._command_at: datetime | None = None
        self._low_since: datetime | None = None
        self._cancel_low: Callable[[], None] | None = None
        self._listeners: list[Callable[[], None]] = []
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            model="Smart Dehumidifier",
        )

    # --- Đọc trạng thái ---

    def number(self, entity_id: str | None) -> float | None:
        """Giá trị số của một cảm biến, None nếu không đọc được."""
        if not entity_id or not (state := self.hass.states.get(entity_id)):
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        return value if math.isfinite(value) else None

    @property
    def plug_on(self) -> bool | None:
        state = self.hass.states.get(self.entry.options[CONF_SWITCH])
        if state is None or state.state not in (STATE_ON, STATE_OFF):
            return None
        return state.state == STATE_ON

    @property
    def humidity(self) -> float | None:
        """Độ ẩm sau khi bù độ lệch, dùng để hiển thị và quyết định."""
        if self.sensor_humidity is None:
            return None
        value = self.sensor_humidity + self.entry.options[CONF_OFFSET]
        return round(min(100, max(0, value)), 2)

    @property
    def temperature(self) -> float | None:
        return self.number(self.entry.options.get(CONF_TEMPERATURE))

    @property
    def power(self) -> float | None:
        """Công suất, luôn tính bằng W."""
        entity_id = self.entry.options.get(CONF_POWER)
        if (value := self.number(entity_id)) is None:
            return None
        unit = self.hass.states.get(entity_id).attributes.get(ATTR_UNIT_OF_MEASUREMENT)
        if unit in PowerConverter.VALID_UNITS:
            return PowerConverter.convert(value, unit, UnitOfPower.WATT)
        return value

    @property
    def sensor_lost(self) -> bool:
        timeout = timedelta(hours=self.entry.options[CONF_SENSOR_TIMEOUT])
        return dt_util.utcnow() - self._humidity_seen > timeout

    @property
    def status(self) -> str:
        if self.plug_on is None:
            return "plug_offline"
        if not self.is_on:
            return "off"
        if self.tank_full:
            return "tank_full"
        if self.sensor_lost:
            return "sensor_lost"
        return "running" if self.plug_on else "idle"

    # --- Khởi động ---

    @callback
    def async_start(self) -> None:
        """Gọi sau khi entity chính đã khôi phục is_on."""
        options = self.entry.options
        track = self.entry.async_on_unload
        track(
            async_track_state_change_event(
                self.hass, options[CONF_SWITCH], self._plug_changed
            )
        )
        sensors = [
            options[key]
            for key in (CONF_HUMIDITY, CONF_POWER, CONF_TEMPERATURE)
            if options.get(key)
        ]
        track(async_track_state_change_event(self.hass, sensors, self._refresh))
        track(
            async_track_time_interval(self.hass, self._refresh, timedelta(minutes=1))
        )
        track(self._stop_low_timer)
        self._adopt_plug()
        self._refresh()

    @callback
    def async_listen(self, update: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    # --- Lệnh từ người dùng ---

    async def async_set_on(self, is_on: bool) -> None:
        self.is_on = is_on
        self._command_at = None
        self._refresh(force=True)

    @callback
    def async_set_option(self, key: str, value: float) -> None:
        """Lưu một thông số; giữ mức bật luôn cao hơn mức tắt."""
        options = {**self.entry.options, key: value}
        if options[CONF_ON_LEVEL] - options[CONF_OFF_LEVEL] < MIN_GAP:
            if key == CONF_ON_LEVEL:
                options[CONF_OFF_LEVEL] = max(MIN_LEVEL, value - MIN_GAP)
                options[CONF_ON_LEVEL] = options[CONF_OFF_LEVEL] + max(
                    MIN_GAP, value - options[CONF_OFF_LEVEL]
                )
            else:
                options[CONF_ON_LEVEL] = min(MAX_LEVEL, value + MIN_GAP)
                options[CONF_OFF_LEVEL] = min(value, MAX_LEVEL - MIN_GAP)
        self.hass.config_entries.async_update_entry(self.entry, options=options)
        self._refresh()

    # --- Ổ cắm ---

    @callback
    def _adopt_plug(self) -> None:
        """Lần đầu thấy ổ cắm: đang bật thì coi như máy đang được dùng."""
        if self.desired is None and (plug := self.plug_on) is not None:
            self.is_on = self.is_on or plug
            self.desired = plug

    @callback
    def _plug_changed(self, event: Event[EventStateChangedData]) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        plug = self.plug_on
        now = dt_util.utcnow()
        self._adopt_plug()
        if (
            old
            and new
            and {old.state, new.state} == {STATE_ON, STATE_OFF}
            and plug != self.desired
            and (self._command_at is None or now - self._command_at > COMMAND_GRACE)
        ):
            # Có người bấm nút trên ổ cắm: làm theo họ, không bật/tắt ngược lại.
            _LOGGER.debug("Plug switched outside the integration: %s", new.state)
            self.is_on = self.desired = plug
            self._switched_at = now
        self._refresh()

    @callback
    def _sync_plug(self) -> None:
        """Gửi lệnh khi ổ cắm chưa đúng; tự gửi lại ở lần kiểm tra sau nếu trượt."""
        plug = self.plug_on
        if plug is None or self.desired is None or plug == self.desired:
            return
        now = dt_util.utcnow()
        if self._command_at and now - self._command_at < COMMAND_GRACE:
            return
        self._command_at = now
        self.entry.async_create_task(
            self.hass,
            self.hass.services.async_call(
                "switch",
                "turn_on" if self.desired else "turn_off",
                {"entity_id": self.entry.options[CONF_SWITCH]},
            ),
        )

    # --- Quyết định ---

    @callback
    def _refresh(self, _event=None, *, force: bool = False) -> None:
        self._read_humidity()
        self._decide(force)
        self._sync_plug()
        self._check_tank()
        for update in self._listeners:
            update()

    @callback
    def _read_humidity(self) -> None:
        # Mất kết nối ngắn thì vẫn dùng số cuối, đến khi quá sensor_timeout.
        entity_id = self.entry.options[CONF_HUMIDITY]
        if (value := self.number(entity_id)) is not None:
            self.sensor_humidity = value
            self._humidity_seen = self.hass.states.get(entity_id).last_reported

    @callback
    def _decide(self, force: bool) -> None:
        if self.desired is None:
            return
        want = self.desired
        if not self.is_on or self.sensor_lost:
            want = False
        elif self.humidity is not None:
            options = self.entry.options
            if self.humidity <= options[CONF_OFF_LEVEL]:
                want = False
            elif force or self.humidity >= options[CONF_ON_LEVEL]:
                # Bấm bật bằng tay thì chạy luôn, không đợi tới mức bật.
                want = True
        if want == self.desired:
            return
        now = dt_util.utcnow()
        min_cycle = timedelta(minutes=self.entry.options[CONF_MIN_CYCLE])
        if not force and self._switched_at and now - self._switched_at < min_cycle:
            return  # bảo vệ máy nén, xét lại ở lần kiểm tra sau
        self.desired = want
        self._switched_at = now
        self._command_at = None

    # --- Két nước ---

    @callback
    def _check_tank(self) -> None:
        plug, power = self.plug_on, self.power
        if plug is False:
            self._stop_low_timer()
            self.tank_full = False
        elif plug is None or power is None:
            self._stop_low_timer()  # không đủ dữ liệu, giữ kết luận cũ
        elif power >= self.entry.options[CONF_FULL_WATTS]:
            self._stop_low_timer()
            self.tank_full = False
        else:
            now = dt_util.utcnow()
            self._low_since = self._low_since or now
            left = self.entry.options[CONF_FULL_DELAY] - (
                now - self._low_since
            ).total_seconds()
            if left <= 0:
                self.tank_full = True
            elif self._cancel_low is None:
                self._cancel_low = async_call_later(self.hass, left, self._low_expired)

    @callback
    def _low_expired(self, _now: datetime) -> None:
        self._cancel_low = None
        self._refresh()

    @callback
    def _stop_low_timer(self) -> None:
        self._low_since = None
        if self._cancel_low:
            self._cancel_low()
            self._cancel_low = None


class ControllerEntity:
    """Phần chung của mọi entity."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, controller: DehumidifierController, key: str) -> None:
        self.controller = controller
        self._attr_unique_id = f"{controller.entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = controller.device_info

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.controller.async_listen(self.async_write_ha_state))
