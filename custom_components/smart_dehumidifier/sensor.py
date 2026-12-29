"""Tình trạng máy bằng chữ, để hiện trên dashboard."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from .controller import ControllerEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([Status(entry.runtime_data, "status")])


class Status(ControllerEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [
        "off", "idle", "running", "tank_full", "sensor_lost", "plug_offline",
    ]

    @property
    def native_value(self) -> str:
        return self.controller.status
