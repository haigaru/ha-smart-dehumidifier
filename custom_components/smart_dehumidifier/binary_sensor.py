"""Báo két nước đầy hoặc chưa lắp."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)

from .const import CONF_POWER
from .controller import ControllerEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    if entry.options.get(CONF_POWER):
        async_add_entities([TankFull(entry.runtime_data, "tank_full")])


class TankFull(ControllerEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> bool | None:
        return self.controller.tank_full
