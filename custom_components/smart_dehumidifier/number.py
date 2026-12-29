"""Các ngưỡng chỉnh được ngay trên dashboard."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfPower

from .const import (
    CONF_FULL_WATTS,
    CONF_OFF_LEVEL,
    CONF_OFFSET,
    CONF_ON_LEVEL,
    CONF_POWER,
    MAX_LEVEL,
    MAX_OFFSET,
    MIN_GAP,
    MIN_LEVEL,
)
from .controller import ControllerEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    controller = entry.runtime_data
    entities = [
        Setting(controller, CONF_ON_LEVEL, MIN_LEVEL + MIN_GAP, MAX_LEVEL, 1, PERCENTAGE),
        Setting(controller, CONF_OFF_LEVEL, MIN_LEVEL, MAX_LEVEL - MIN_GAP, 1, PERCENTAGE),
        Setting(controller, CONF_OFFSET, -MAX_OFFSET, MAX_OFFSET, 0.5, PERCENTAGE),
    ]
    if entry.options.get(CONF_POWER):
        entities.append(
            Setting(controller, CONF_FULL_WATTS, 0.5, 200, 0.5, UnitOfPower.WATT)
        )
    async_add_entities(entities)


class Setting(ControllerEntity, NumberEntity):
    """Đọc và ghi thẳng vào cấu hình, nên luôn khớp với form cài đặt."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, controller, key, low, high, step, unit) -> None:
        super().__init__(controller, key)
        self._key = key
        self._attr_native_min_value = low
        self._attr_native_max_value = high
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self) -> float:
        return self.controller.entry.options[self._key]

    async def async_set_native_value(self, value: float) -> None:
        self.controller.async_set_option(self._key, value)
