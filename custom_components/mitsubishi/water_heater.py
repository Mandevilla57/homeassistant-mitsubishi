"""Water heater platform for the Mitsubishi air-to-water (Ecodan) integration.

Exposes the domestic hot-water (DHW) tank of an Ecodan heat pump. Only created
when the connected unit reports itself as air-to-water (``controller.is_atw``);
the air-to-air path adds no water heater entity.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.water_heater import (
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ATW_MAX_DHW_TEMP,
    ATW_MIN_DHW_TEMP,
    DHW_OPERATION_BOOST,
    DHW_OPERATION_ECO,
    DHW_OPERATION_NORMAL,
    DOMAIN,
)
from .coordinator import MitsubishiDataUpdateCoordinator
from .entity import MitsubishiAtwEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Mitsubishi water heater (Ecodan DHW tank) if this is an ATW unit."""
    coordinator = hass.data[DOMAIN][config_entry.entry_id]

    if not getattr(coordinator.controller, "is_atw", False):
        return

    async_add_entities([MitsubishiDhwWaterHeater(coordinator, config_entry)])


class MitsubishiDhwWaterHeater(MitsubishiAtwEntity, WaterHeaterEntity):
    """Domestic hot-water tank for a Mitsubishi Ecodan heat pump."""

    _attr_name = "Hot Water"
    _attr_icon = "mdi:water-boiler"
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = ATW_MIN_DHW_TEMP
    _attr_max_temp = ATW_MAX_DHW_TEMP
    _attr_target_temperature_step = 1.0
    _attr_operation_list = [
        DHW_OPERATION_NORMAL,
        DHW_OPERATION_ECO,
        DHW_OPERATION_BOOST,
    ]
    _attr_supported_features = (
        WaterHeaterEntityFeature.TARGET_TEMPERATURE
        | WaterHeaterEntityFeature.OPERATION_MODE
    )

    def __init__(
        self,
        coordinator: MitsubishiDataUpdateCoordinator,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the DHW water heater entity."""
        super().__init__(coordinator, config_entry, "dhw")

    @property
    def _status(self):
        """Return the current EcodanStatus, or None when unavailable."""
        return getattr(self.coordinator.controller, "atw_status", None)

    @property
    def current_temperature(self) -> float | None:
        """Return the measured DHW tank temperature."""
        status = self._status
        if status is None:
            return None
        return status.dhw_tank_temperature

    @property
    def target_temperature(self) -> float | None:
        """Return the DHW tank setpoint."""
        status = self._status
        if status is None:
            return None
        return status.dhw_setpoint

    @property
    def current_operation(self) -> str | None:
        """Return the current DHW operation mode.

        Maps the unit's eco flag onto eco/normal. Boost is a momentary action
        rather than a reported state, so it is only ever selected, not read back.
        """
        status = self._status
        if status is None:
            return None
        if getattr(status, "forced_dhw", None):
            return DHW_OPERATION_BOOST
        return DHW_OPERATION_ECO if status.dhw_eco else DHW_OPERATION_NORMAL

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set a new DHW tank setpoint."""
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return

        await self._execute_command_with_refresh(
            f"set DHW setpoint to {temperature}°C",
            self.coordinator.controller.set_dhw_setpoint,
            float(temperature),
        )

    async def async_set_operation_mode(self, operation_mode: str) -> None:
        """Set the DHW operation mode (normal/eco) or trigger a boost."""
        if operation_mode == DHW_OPERATION_BOOST:
            await self._execute_command_with_refresh(
                "start DHW boost",
                self.coordinator.controller.set_dhw_boost,
                True,
            )
            return

        if operation_mode in (DHW_OPERATION_ECO, DHW_OPERATION_NORMAL):
            # Selecting a non-boost mode also clears any active boost.
            await self._execute_command_with_refresh(
                f"stop DHW boost (set {operation_mode})",
                self.coordinator.controller.set_dhw_boost,
                False,
            )
            return

        _LOGGER.warning(
            "[%s] Unknown DHW operation mode: %s", self._config_entry.title, operation_mode
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self.async_write_ha_state()
