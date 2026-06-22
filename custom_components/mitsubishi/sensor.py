"""Sensor platform for Mitsubishi Air Conditioner integration."""

from __future__ import annotations

import logging
import typing
from enum import StrEnum
from typing import Any

import pymitsubishi
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolumeFlowRate,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import MitsubishiDataUpdateCoordinator
from .entity import MitsubishiAtwEntity, MitsubishiEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Mitsubishi sensors."""
    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    _LOGGER.debug(
        "[%s] Setting up Mitsubishi sensors with coordinator data available: %s",
        config_entry.title,
        coordinator.data is not None,
    )

    sensors: list[SensorEntity] = []

    # Air-to-water (Ecodan) units expose an entirely different sensor set.
    if getattr(coordinator.controller, "is_atw", False):
        async_add_entities(_build_atw_sensors(coordinator, config_entry))
        return

    sensors.append(
        MitsubishiSensor(
            coordinator,
            config_entry,
            "Inside Temperature 1 fine",
            "inside_temperature_1_fine",
            lambda d: float(d.sensors.inside_temperature_1_fine),
            SensorDeviceClass.TEMPERATURE,
            UnitOfTemperature.CELSIUS,
        )
    )
    sensors.append(
        MitsubishiSensor(
            coordinator,
            config_entry,
            "Inside Temperature 1 coarse",
            "inside_temperature_1_coarse",
            lambda d: float(d.sensors.inside_temperature_1_coarse),
            SensorDeviceClass.TEMPERATURE,
            UnitOfTemperature.CELSIUS,
        )
    )
    sensors.append(
        MitsubishiSensor(
            coordinator,
            config_entry,
            "Inside Temperature 2",
            "inside_temperature_2",
            lambda d: float(d.sensors.inside_temperature_2),
            SensorDeviceClass.TEMPERATURE,
            UnitOfTemperature.CELSIUS,
            entity_category=EntityCategory.DIAGNOSTIC,
        )
    )
    sensors.append(
        MitsubishiSensor(
            coordinator,
            config_entry,
            "Outside Temperature",
            "outside_temp",
            lambda d: float(d.sensors.outside_temperature),
            SensorDeviceClass.TEMPERATURE,
            UnitOfTemperature.CELSIUS,
        )
    )
    sensors.append(
        MitsubishiSensor(
            coordinator,
            config_entry,
            "Power",
            "power",
            lambda d: float(d.energy.power_watt),
            SensorDeviceClass.POWER,
            UnitOfPower.WATT,
            sensor_state_class=SensorStateClass.MEASUREMENT,
        )
    )
    sensors.append(
        MitsubishiSensor(
            coordinator,
            config_entry,
            "Energy",
            "energy",
            lambda d: float(d.energy.energy_hecto_watt_hour) * 0.1,
            SensorDeviceClass.ENERGY,
            UnitOfEnergy.KILO_WATT_HOUR,
            sensor_state_class=SensorStateClass.TOTAL_INCREASING,
        )
    )
    sensors.append(
        MitsubishiSensor(
            coordinator,
            config_entry,
            "Runtime",
            "runtime_minutes",
            lambda d: float(d.sensors.runtime_minutes),
            SensorDeviceClass.DURATION,
            UnitOfTime.MINUTES,
            entity_category=EntityCategory.DIAGNOSTIC,
        )
    )
    sensors.append(
        MitsubishiSensor(
            coordinator,
            config_entry,
            "Power mode",
            "power_mode",
            lambda d: float(d.auto_state.power_mode),
            entity_category=EntityCategory.DIAGNOSTIC,
            sensor_state_class=SensorStateClass.MEASUREMENT,
        )
    )

    sensors.append(MitsubishiErrorSensor(coordinator, config_entry))

    async_add_entities(sensors)


class MitsubishiSensor(MitsubishiEntity, SensorEntity):
    def __init__(
        self,
        coordinator: MitsubishiDataUpdateCoordinator,
        config_entry: ConfigEntry,
        sensor_name: str,
        key: str,
        getter: typing.Callable[[pymitsubishi.ParsedDeviceState], float | None],
        device_class: SensorDeviceClass | None = None,
        native_unit_of_measurement: StrEnum | str | None = None,
        entity_category: EntityCategory | None = None,
        sensor_state_class: SensorStateClass | None = None,
    ) -> None:
        self._attr_name = sensor_name
        self._getter = getter
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = native_unit_of_measurement
        self._attr_entity_category = entity_category
        self._attr_state_class = sensor_state_class
        super().__init__(coordinator, config_entry, key)

    @property
    def native_value(self) -> float | None:
        try:
            return self._getter(self.coordinator.data)
        except (TypeError, KeyError, AttributeError):
            return None


def _atw_getter(attr: str) -> typing.Callable[[Any], float | None]:
    """Build a getter that reads ``attr`` off an EcodanStatus, coercing to float."""

    def _get(status: Any) -> float | None:
        value = getattr(status, attr, None)
        return None if value is None else float(value)

    return _get


def _build_atw_sensors(
    coordinator: MitsubishiDataUpdateCoordinator,
    config_entry: ConfigEntry,
) -> list[SensorEntity]:
    """Create the air-to-water (Ecodan) sensor set."""

    # (name, key, status-attribute, device_class, unit, state_class, entity_category)
    temp = SensorDeviceClass.TEMPERATURE
    energy = SensorDeviceClass.ENERGY
    measurement = SensorStateClass.MEASUREMENT
    total_increasing = SensorStateClass.TOTAL_INCREASING
    diagnostic = EntityCategory.DIAGNOSTIC

    definitions: list[tuple] = [
        ("Flow Temperature", "flow_temperature", "flow_temperature", temp,
         UnitOfTemperature.CELSIUS, measurement, None),
        ("Return Temperature", "return_temperature", "return_temperature", temp,
         UnitOfTemperature.CELSIUS, measurement, None),
        ("Delta T", "delta_t", "delta_t", temp,
         UnitOfTemperature.CELSIUS, measurement, diagnostic),
        ("Outdoor Temperature", "outdoor_temperature", "outdoor_temperature", temp,
         UnitOfTemperature.CELSIUS, measurement, None),
        ("Compressor Frequency", "compressor_frequency", "compressor_frequency", SensorDeviceClass.FREQUENCY,
         UnitOfFrequency.HERTZ, measurement, diagnostic),
        ("Primary Flow Rate", "primary_flow_rate_lmin", "primary_flow_rate_lmin", None,
         UnitOfVolumeFlowRate.LITERS_PER_MINUTE, measurement, diagnostic),
        ("Run Hours", "run_hours", "run_hours", SensorDeviceClass.DURATION,
         UnitOfTime.HOURS, total_increasing, diagnostic),
        ("Consumed Energy (Heating)", "consumed_heating_kwh", "consumed_heating_kwh", energy,
         UnitOfEnergy.KILO_WATT_HOUR, total_increasing, None),
        ("Consumed Energy (Cooling)", "consumed_cooling_kwh", "consumed_cooling_kwh", energy,
         UnitOfEnergy.KILO_WATT_HOUR, total_increasing, None),
        ("Consumed Energy (DHW)", "consumed_dhw_kwh", "consumed_dhw_kwh", energy,
         UnitOfEnergy.KILO_WATT_HOUR, total_increasing, None),
        ("Delivered Energy (Heating)", "delivered_heating_kwh", "delivered_heating_kwh", energy,
         UnitOfEnergy.KILO_WATT_HOUR, total_increasing, None),
        ("Delivered Energy (Cooling)", "delivered_cooling_kwh", "delivered_cooling_kwh", energy,
         UnitOfEnergy.KILO_WATT_HOUR, total_increasing, None),
        ("Delivered Energy (DHW)", "delivered_dhw_kwh", "delivered_dhw_kwh", energy,
         UnitOfEnergy.KILO_WATT_HOUR, total_increasing, None),
        ("COP Today", "cop_today", "cop_today", None,
         None, measurement, None),
    ]

    sensors: list[SensorEntity] = [
        MitsubishiAtwSensor(
            coordinator,
            config_entry,
            name,
            key,
            _atw_getter(attr),
            device_class,
            unit,
            entity_category=entity_category,
            sensor_state_class=state_class,
        )
        for (name, key, attr, device_class, unit, state_class, entity_category) in definitions
    ]
    return sensors


class MitsubishiAtwSensor(MitsubishiAtwEntity, SensorEntity):
    """A sensor reading a single field of the Ecodan (air-to-water) status."""

    def __init__(
        self,
        coordinator: MitsubishiDataUpdateCoordinator,
        config_entry: ConfigEntry,
        sensor_name: str,
        key: str,
        getter: typing.Callable[[Any], float | None],
        device_class: SensorDeviceClass | None = None,
        native_unit_of_measurement: StrEnum | str | None = None,
        entity_category: EntityCategory | None = None,
        sensor_state_class: SensorStateClass | None = None,
    ) -> None:
        self._attr_name = sensor_name
        self._getter = getter
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = native_unit_of_measurement
        self._attr_entity_category = entity_category
        self._attr_state_class = sensor_state_class
        super().__init__(coordinator, config_entry, key)

    @property
    def native_value(self) -> float | None:
        status = getattr(self.coordinator.controller, "atw_status", None)
        if status is None:
            return None
        try:
            return self._getter(status)
        except (TypeError, KeyError, AttributeError):
            return None


class MitsubishiErrorSensor(MitsubishiEntity, SensorEntity):
    """Error status sensor for Mitsubishi AC."""

    _attr_name = "Error Status"
    _attr_icon = "mdi:alert"

    def __init__(
        self,
        coordinator: MitsubishiDataUpdateCoordinator,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the error status sensor."""
        super().__init__(coordinator, config_entry, "error_status")

    @property
    def native_value(self) -> str | None:
        """Return the error code or 'OK' if no error."""
        try:
            return self.coordinator.data.errors.error_code
        except (TypeError, KeyError, AttributeError):
            return None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return entity specific state attributes."""
        try:
            return {"abnormal_state": self.coordinator.data.errors.is_abnormal_state}
        except (TypeError, KeyError, AttributeError):
            return None
