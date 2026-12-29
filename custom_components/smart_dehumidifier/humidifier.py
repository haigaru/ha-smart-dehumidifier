"""Entity chính: máy hút ẩm."""

from __future__ import annotations

from typing import Any

from homeassistant.components.humidifier import (
    HumidifierAction,
    HumidifierDeviceClass,
    HumidifierEntity,
)
from homeassistant.const import STATE_ON
from homeassistant.helpers.restore_state import RestoreEntity

from .const import CONF_OFF_LEVEL, CONF_ON_LEVEL, MAX_LEVEL, MIN_GAP, MIN_LEVEL
from .controller import ControllerEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([Dehumidifier(entry.runtime_data, "dehumidifier")])


class Dehumidifier(ControllerEntity, HumidifierEntity, RestoreEntity):
    """Độ ẩm đặt trên thẻ chính là mức tắt."""

    _attr_name = None
    _attr_device_class = HumidifierDeviceClass.DEHUMIDIFIER
    _attr_min_humidity = MIN_LEVEL
    _attr_max_humidity = MAX_LEVEL - MIN_GAP

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if last := await self.async_get_last_state():
            self.controller.is_on = last.state == STATE_ON

    @property
    def is_on(self) -> bool:
        return self.controller.is_on

    @property
    def available(self) -> bool:
        return self.controller.plug_on is not None

    @property
    def current_humidity(self) -> float | None:
        return self.controller.humidity

    @property
    def target_humidity(self) -> float:
        return self.controller.entry.options[CONF_OFF_LEVEL]

    @property
    def action(self) -> HumidifierAction:
        return {
            "running": HumidifierAction.DRYING,
            "off": HumidifierAction.OFF,
        }.get(self.controller.status, HumidifierAction.IDLE)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "turn_on_humidity": self.controller.entry.options[CONF_ON_LEVEL],
            "sensor_humidity": self.controller.sensor_humidity,
            "current_temperature": self.controller.temperature,
            "tank_full": self.controller.tank_full,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.controller.async_set_on(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.controller.async_set_on(False)

    async def async_set_humidity(self, humidity: int) -> None:
        self.controller.async_set_option(CONF_OFF_LEVEL, humidity)
