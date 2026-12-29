"""Form cài đặt."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector as sel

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
    DEFAULTS,
    DOMAIN,
    MAX_LEVEL,
    MAX_OFFSET,
    MIN_GAP,
    MIN_LEVEL,
)

ADVANCED = "advanced"


def _number(low: float, high: float, step: float, unit: str) -> sel.NumberSelector:
    return sel.NumberSelector(
        sel.NumberSelectorConfig(
            min=low,
            max=high,
            step=step,
            unit_of_measurement=unit,
            mode=sel.NumberSelectorMode.BOX,
        )
    )


def _entity(domain: str, device_class: str | None = None) -> sel.EntitySelector:
    config = sel.EntitySelectorConfig(domain=domain)
    if device_class:
        config["device_class"] = device_class
    return sel.EntitySelector(config)


def _schema(current: dict[str, Any], with_name: bool) -> vol.Schema:
    values = {**DEFAULTS, **current}

    def field(kind, key):
        if key in values:
            if kind is vol.Optional:  # xóa trống được, nên chỉ gợi ý
                return kind(key, description={"suggested_value": values[key]})
            return kind(key, default=values[key])
        return kind(key)

    fields: dict[Any, Any] = {}
    if with_name:
        fields[field(vol.Required, CONF_NAME)] = sel.TextSelector()
    fields |= {
        field(vol.Required, CONF_SWITCH): _entity("switch"),
        field(vol.Required, CONF_HUMIDITY): _entity("sensor", "humidity"),
        field(vol.Required, CONF_OFFSET): _number(
            -MAX_OFFSET, MAX_OFFSET, 0.5, "%"
        ),
        field(vol.Optional, CONF_TEMPERATURE): _entity("sensor", "temperature"),
        field(vol.Optional, CONF_POWER): _entity("sensor", "power"),
        field(vol.Required, CONF_ON_LEVEL): _number(
            MIN_LEVEL + MIN_GAP, MAX_LEVEL, 1, "%"
        ),
        field(vol.Required, CONF_OFF_LEVEL): _number(
            MIN_LEVEL, MAX_LEVEL - MIN_GAP, 1, "%"
        ),
        field(vol.Required, CONF_FULL_WATTS): _number(0.5, 200, 0.5, "W"),
        vol.Required(ADVANCED): section(
            vol.Schema(
                {
                    field(vol.Required, CONF_FULL_DELAY): _number(15, 600, 5, "s"),
                    field(vol.Required, CONF_MIN_CYCLE): _number(0, 60, 1, "min"),
                    field(vol.Required, CONF_SENSOR_TIMEOUT): _number(1, 48, 1, "h"),
                }
            ),
            {"collapsed": True},
        ),
    }
    return vol.Schema(fields)


def _parse(user_input: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    options = dict(user_input)
    options |= options.pop(ADVANCED)
    errors = {}
    if options[CONF_ON_LEVEL] - options[CONF_OFF_LEVEL] < MIN_GAP:
        errors[CONF_ON_LEVEL] = "levels"
    return options, errors


class DehumidifierConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        options: dict[str, Any] = {}
        errors: dict[str, str] = {}
        if user_input is not None:
            options, errors = _parse(user_input)
            if not errors:
                await self.async_set_unique_id(options[CONF_SWITCH])
                self._abort_if_unique_id_configured()
                name = options.pop(CONF_NAME)
                return self.async_create_entry(title=name, data={}, options=options)
        return self.async_show_form(
            step_id="user", data_schema=_schema(options, True), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> DehumidifierOptionsFlow:
        return DehumidifierOptionsFlow()


class DehumidifierOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        options = dict(self.config_entry.options)
        errors: dict[str, str] = {}
        if user_input is not None:
            options, errors = _parse(user_input)
            if not errors:
                return self.async_create_entry(data=options)
        return self.async_show_form(
            step_id="init", data_schema=_schema(options, False), errors=errors
        )
