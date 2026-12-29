from datetime import timedelta

import pytest
from homeassistant.core import State
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    mock_restore_cache,
)

from custom_components.smart_dehumidifier.const import DEFAULTS, DOMAIN

OPT = {
    **DEFAULTS,
    "switch": "switch.plug",
    "humidity_sensor": "sensor.h",
    "temperature_sensor": "sensor.t",
    "power_sensor": "sensor.w",
}
E = "humidifier.may_hut_am"


@pytest.fixture(autouse=True)
def _enable(enable_custom_integrations): ...


class Rig:
    def __init__(self, hass, freezer):
        self.hass, self.freezer, self.sent, self.dead = hass, freezer, [], False

    async def set(self, **values):
        ids = {"h": "sensor.h", "w": "sensor.w", "t": "sensor.t", "plug": "switch.plug"}
        for k, v in values.items():
            attrs = {"unit_of_measurement": "W"} if k == "w" else {}
            self.hass.states.async_set(ids[k], str(v), attrs)
        await self.hass.async_block_till_done()

    async def later(self, **delta):
        self.freezer.tick(timedelta(**delta))
        async_fire_time_changed(self.hass)
        await self.hass.async_block_till_done()

    async def call(self, service, domain="humidifier", entity=E, **data):
        await self.hass.services.async_call(
            domain, service, {"entity_id": entity, **data}, blocking=True
        )
        await self.hass.async_block_till_done()

    def st(self, entity=E):
        return self.hass.states.get(entity).state

    @property
    def full(self):
        return self.hass.states.get(E).attributes["tank_full"]

    @property
    def plug(self):
        return self.st("switch.plug")


@pytest.fixture
async def rig(hass, freezer):
    r = Rig(hass, freezer)

    async def switch(call):
        r.sent.append(call.service)
        if not r.dead:
            hass.states.async_set("switch.plug", call.service.removeprefix("turn_"))

    hass.services.async_register("switch", "turn_on", switch)
    hass.services.async_register("switch", "turn_off", switch)
    await r.set(h=70, w=0, t=21, plug="off")
    return r


async def setup(hass, title="Máy hút ẩm", **options):
    entry = MockConfigEntry(domain=DOMAIN, title=title, options={**OPT, **options})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_humidity_cycle(hass, rig):
    entry = await setup(hass)
    assert rig.st() == "off" and rig.sent == []
    await rig.set(h=90)
    assert rig.sent == []  # chưa cho phép chạy thì không tự bật
    await rig.set(h=70)
    await rig.call("turn_on")
    assert rig.plug == "on"  # bật tay: chạy luôn dù chưa tới 75
    await rig.set(w=150)
    await rig.later(minutes=6)
    assert hass.states.get(E).attributes["action"] == "drying"
    assert hass.states.get(E).attributes["current_temperature"] == 21
    await rig.set(h=65)
    assert rig.plug == "off" and rig.st() == "on"
    await rig.later(minutes=6)
    await rig.set(h=74)
    assert rig.plug == "off"
    await rig.set(h=75)
    assert rig.plug == "on"
    await rig.set(h=60)
    assert rig.plug == "on"  # chưa đủ 5 phút
    await rig.later(minutes=5, seconds=1)
    assert rig.plug == "off"
    await rig.call("turn_off")
    assert rig.st() == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_tank(hass, rig):
    await setup(hass)
    await rig.set(h=80)
    await rig.call("turn_on")
    # Két đầy sẵn từ lúc bật: công suất chưa hề vượt ngưỡng.
    await rig.set(w=0.84)
    await rig.later(seconds=30)
    assert rig.full is not True
    await rig.set(w=0.56)
    await rig.later(seconds=31)
    assert rig.full is True and rig.st("sensor.may_hut_am_status") == "tank_full"
    assert rig.st("binary_sensor.may_hut_am_tank_full") == "on"
    assert rig.plug == "on"  # giữ ổ bật để biết lúc đổ nước
    await rig.set(w="unavailable")
    assert rig.full is True
    await rig.set(w=140)
    assert rig.full is False
    # Chỉ chạy quạt 25 W không phải đầy
    await rig.set(w=25)
    await rig.later(minutes=3)
    assert rig.full is False
    # Đầy giữa chừng, rồi đổi ngưỡng
    await rig.set(w=8)
    await rig.later(minutes=2)
    assert rig.full is False
    await rig.call("set_value", "number", "number.may_hut_am_tank_full_threshold", value=10)
    await rig.later(seconds=61)
    assert rig.full is True
    await rig.call("turn_off")
    assert rig.full is False


async def test_plug_button_and_dropouts(hass, rig):
    await setup(hass)
    await rig.set(h=80)
    await rig.call("turn_on")
    await rig.later(minutes=1)
    await rig.set(plug="off")  # bấm nút trên ổ
    assert rig.st() == "off"
    n = len(rig.sent)
    await rig.later(minutes=10)
    assert len(rig.sent) == n
    await rig.set(plug="on")
    assert rig.st() == "on"
    await rig.set(h=70)
    await rig.set(plug="unavailable")
    assert rig.st() == "unavailable"
    await rig.set(plug="off")  # mất điện rồi có lại: chạy tiếp
    assert rig.plug == "on" and rig.st() == "on"
    await rig.set(h="unavailable")
    await rig.later(hours=3)
    assert rig.plug == "on"
    await rig.later(hours=1, minutes=1)
    assert rig.plug == "off" and rig.st("sensor.may_hut_am_status") == "sensor_lost"
    await rig.later(minutes=6)
    await rig.set(h=80)
    assert rig.plug == "on"


async def test_lost_command_is_retried(hass, rig):
    await setup(hass)
    await rig.set(h=80)
    rig.dead = True
    await rig.call("turn_on")
    assert rig.plug == "off"
    rig.dead = False
    await rig.later(minutes=1)
    assert rig.sent == ["turn_on", "turn_on"] and rig.plug == "on"
    # Ổ báo lại trạng thái cũ ngay sau lệnh: không coi là người bấm
    await rig.set(plug="off")
    assert rig.st() == "on"
    await rig.later(minutes=1)
    assert rig.plug == "on"


async def test_off_while_offline(hass, rig):
    await setup(hass)
    await rig.set(h=80)
    await rig.call("turn_on")
    await rig.set(plug="unavailable")
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    await entry.runtime_data.async_set_on(False)
    await rig.set(plug="on")
    assert rig.plug == "off"


async def test_levels(hass, rig):
    entry = await setup(hass)
    levels = lambda: (entry.options["on_level"], entry.options["off_level"])
    await rig.call("set_humidity", humidity=60)
    assert levels() == (75, 60)
    await rig.call("set_humidity", humidity=80)
    assert levels() == (82, 80)
    on = "number.may_hut_am_turn_on_level"
    await rig.call("set_value", "number", on, value=70)
    assert levels() == (70, 68)
    await rig.call("set_value", "number", on, value=32)
    assert levels() == (32, 30)
    await rig.call("set_humidity", humidity=93)
    assert levels() == (95, 93)
    assert rig.st("number.may_hut_am_turn_off_level") == "93"


async def test_restart(hass, rig):
    mock_restore_cache(hass, [State(E, "on")])
    await rig.set(h=80, plug="unavailable")
    await setup(hass)
    assert rig.sent == []
    await rig.set(plug="off")
    assert rig.st() == "on" and rig.plug == "on"


async def test_restart_plug_already_on(hass, rig):
    await rig.set(h=70, plug="on", w=0.7)
    await setup(hass)
    assert rig.st() == "on" and rig.sent == []
    await rig.later(seconds=61)
    assert rig.full is True


async def test_kilowatts_and_no_power(hass, rig):
    entry = await setup(hass)
    hass.states.async_set("sensor.w", "0.15", {"unit_of_measurement": "kW"})
    assert entry.runtime_data.power == pytest.approx(150)
    reg = er.async_get(hass)
    assert len(er.async_entries_for_config_entry(reg, entry.entry_id)) == 7
    options = {k: v for k, v in entry.options.items() if k != "power_sensor"}
    hass.config_entries.async_update_entry(entry, options=options)
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert len(er.async_entries_for_config_entry(reg, entry.entry_id)) == 5


async def test_flow(hass, rig):
    form = {k: v for k, v in OPT.items() if k not in ("full_delay", "min_cycle", "sensor_timeout")}
    adv = {"advanced": {"full_delay": 60, "min_cycle": 5, "sensor_timeout": 4}}
    init = hass.config_entries.flow.async_init
    r = await init(DOMAIN, context={"source": "user"})
    go = hass.config_entries.flow.async_configure
    r = await go(r["flow_id"], {"name": "Máy hút ẩm", **form, **adv, "on_level": 60})
    assert r["errors"] == {"on_level": "levels"}
    r = await go(r["flow_id"], {"name": "Máy hút ẩm", **form, **adv})
    assert r["type"] == "create_entry"
    await hass.async_block_till_done()
    assert rig.st() == "off"
    entry = r["result"]
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {**form, **adv, "off_level": 55}
    )
    await hass.async_block_till_done()
    assert hass.states.get(E).attributes["humidity"] == 55
    r = await init(DOMAIN, context={"source": "user"})
    r = await go(r["flow_id"], {"name": "x", **form, **adv})
    assert r["reason"] == "already_configured"


async def test_offset(hass, rig):
    entry = await setup(hass)
    offset = "number.may_hut_am_humidity_offset"
    await rig.call("set_value", "number", offset, value=-3)
    attrs = hass.states.get(E).attributes
    assert attrs["current_humidity"] == 67 and attrs["sensor_humidity"] == 70
    await rig.call("turn_on")
    await rig.later(minutes=6)
    assert rig.plug == "on"
    await rig.set(h=68)  # 68 - 3 = 65
    assert rig.plug == "off"
    await rig.later(minutes=6)
    await rig.set(h=77)
    assert rig.plug == "off"
    await rig.set(h=78)
    assert rig.plug == "on"
    await rig.set(h=99)
    await rig.call("set_value", "number", offset, value=5)
    assert hass.states.get(E).attributes["current_humidity"] == 100
    assert entry.options["humidity_offset"] == 5


async def test_upgrade_from_1_0(hass, rig):
    old = {k: v for k, v in OPT.items() if k != "humidity_offset"} | {"full_watts": 10}
    entry = MockConfigEntry(domain=DOMAIN, title="Máy hút ẩm", options=old)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.options["humidity_offset"] == 0 and entry.options["full_watts"] == 10
    assert hass.states.get(E).attributes["current_humidity"] == 70
