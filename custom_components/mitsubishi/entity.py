"""Base entity class for Mitsubishi Air Conditioner integration."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import MitsubishiDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


class MitsubishiEntity(CoordinatorEntity[MitsubishiDataUpdateCoordinator]):
    """Base class for Mitsubishi entities."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MitsubishiDataUpdateCoordinator,
        config_entry: ConfigEntry,
        key: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._config_entry = config_entry
        self._key = key

        if coordinator.data:
            device_mac = coordinator.data.mac
            device_serial = coordinator.data.serial
        else:
            device_mac = config_entry.data["host"]
            device_serial = None

        # Set device info
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_mac)},
            manufacturer="Mitsubishi Electric",
            name=f"Mitsubishi AC {device_mac[-8:]}"
            if device_mac
            else f"Mitsubishi AC ({config_entry.data['host']})",
            hw_version=device_mac,
            serial_number=device_serial,
            configuration_url=f"http://{config_entry.data['host']}",
        )

        # Set unique ID
        self._attr_unique_id = f"{device_mac}_{key}"

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self.coordinator.last_update_success and self.coordinator.data is not None

    async def _execute_command_with_refresh(
        self, command_name: str, command_func, *args, **kwargs
    ) -> bool:
        """Execute a device command and refresh coordinator data on success.

        This method implements the correct timing for all pymitsubishi commands:
        1. Send command to device
        2. Wait for device to process
        3. Fetch fresh status from device
        4. Update Home Assistant state

        Args:
            command_name: Human-readable name of the command for logging
            command_func: The controller method to execute
            *args, **kwargs: Arguments to pass to the command function

        Returns:
            bool: True if command was successful, False otherwise
        """
        try:
            _LOGGER.debug(f"[{self._config_entry.title}] Executing command: {command_name}")

            # Execute the command
            success = await self.hass.async_add_executor_job(lambda: command_func(*args, **kwargs))

            if success:
                _LOGGER.debug(
                    f"[{self._config_entry.title}] Command '{command_name}' sent successfully"
                )

                # Based on timing tests, the device needs ~1.5-2 seconds to process
                # commands and reflect changes in its status. The command response
                # contains the OLD state, not the new state.

                # Wait for the device to process the command
                _LOGGER.debug(
                    f"[{self._config_entry.title}] Waiting for device to process {command_name}..."
                )
                await asyncio.sleep(self.coordinator.controller.wait_time_after_command)

                # Now fetch fresh data from the device
                await self.coordinator.async_request_refresh()
                _LOGGER.debug(
                    f"[{self._config_entry.title}] Coordinator refreshed after {command_name}"
                )

                return True
            else:
                _LOGGER.warning(f"[{self._config_entry.title}] Failed to execute {command_name}")
                return False

        except Exception as e:
            _LOGGER.error(f"[{self._config_entry.title}] Error executing {command_name}: {e}")
            return False


class MitsubishiAtwEntity(CoordinatorEntity[MitsubishiDataUpdateCoordinator]):
    """Base class for Mitsubishi air-to-water (Ecodan) entities.

    Mirrors :class:`MitsubishiEntity` (same identifier / unique_id structure and
    the same command-with-refresh helper) but presents the device as a heat pump
    rather than an air conditioner. Kept separate so the air-to-air path is left
    completely untouched.
    """

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MitsubishiDataUpdateCoordinator,
        config_entry: ConfigEntry,
        key: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._config_entry = config_entry
        self._key = key

        atw_status = getattr(coordinator.controller, "atw_status", None)
        device_mac = getattr(atw_status, "mac", None) or None
        device_serial = getattr(atw_status, "serial", None) or None

        # Fall back to the air-con parsed state / host, matching MitsubishiEntity.
        if not device_mac and coordinator.data is not None:
            device_mac = getattr(coordinator.data, "mac", None)
            if device_serial is None:
                device_serial = getattr(coordinator.data, "serial", None)
        if not device_mac:
            device_mac = config_entry.data["host"]

        # Set device info
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_mac)},
            manufacturer="Mitsubishi Electric",
            name=f"Mitsubishi Ecodan {device_mac[-8:]}"
            if device_mac
            else f"Mitsubishi Ecodan ({config_entry.data['host']})",
            hw_version=device_mac,
            serial_number=device_serial,
            configuration_url=f"http://{config_entry.data['host']}",
        )

        # Set unique ID
        self._attr_unique_id = f"{device_mac}_{key}"

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return (
            self.coordinator.last_update_success
            and getattr(self.coordinator.controller, "atw_status", None) is not None
        )

    async def _execute_command_with_refresh(
        self, command_name: str, command_func, *args, **kwargs
    ) -> bool:
        """Execute a device command and refresh coordinator data on success.

        Identical timing/behaviour to :meth:`MitsubishiEntity._execute_command_with_refresh`.
        """
        try:
            _LOGGER.debug(f"[{self._config_entry.title}] Executing command: {command_name}")

            success = await self.hass.async_add_executor_job(lambda: command_func(*args, **kwargs))

            if success:
                _LOGGER.debug(
                    f"[{self._config_entry.title}] Command '{command_name}' sent successfully"
                )
                _LOGGER.debug(
                    f"[{self._config_entry.title}] Waiting for device to process {command_name}..."
                )
                await asyncio.sleep(self.coordinator.controller.wait_time_after_command)

                await self.coordinator.async_request_refresh()
                _LOGGER.debug(
                    f"[{self._config_entry.title}] Coordinator refreshed after {command_name}"
                )
                return True

            _LOGGER.warning(f"[{self._config_entry.title}] Failed to execute {command_name}")
            return False

        except Exception as e:
            _LOGGER.error(f"[{self._config_entry.title}] Error executing {command_name}: {e}")
            return False
