"""Máy hút ẩm thường, điều khiển qua ổ cắm thông minh có đo điện."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_FULL_WATTS, CONF_POWER, DEFAULTS
from .controller import DehumidifierController

type DehumidifierConfigEntry = ConfigEntry[DehumidifierController]

PLATFORMS = [
    Platform.HUMIDIFIER,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SENSOR,
]


async def async_setup_entry(hass: HomeAssistant, entry: DehumidifierConfigEntry) -> bool:
    if missing := DEFAULTS.keys() - entry.options.keys():  # nâng cấp từ bản cũ
        hass.config_entries.async_update_entry(
            entry,
            options={**{key: DEFAULTS[key] for key in missing}, **entry.options},
        )
    entry.runtime_data = controller = DehumidifierController(hass, entry)
    if not entry.options.get(CONF_POWER):
        # Vừa bỏ cảm biến công suất: xóa các entity chỉ có nghĩa khi đo được điện.
        registry = er.async_get(hass)
        for platform, key in (
            (Platform.BINARY_SENSOR, "tank_full"),
            (Platform.NUMBER, CONF_FULL_WATTS),
        ):
            if entity_id := registry.async_get_entity_id(
                platform, entry.domain, f"{entry.entry_id}_{key}"
            ):
                registry.async_remove(entity_id)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    controller.async_start()
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: DehumidifierConfigEntry
) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
