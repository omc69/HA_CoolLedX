"""Support for BLE LED sign scroll mode select entity."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from propcache.api import cached_property

from .ble import async_send
from .const import (
    DOMAIN,
    MODES_1248,
)
from .device import build_device_info, driver_supports, get_entry_driver
from .drivers import send_command
from .motifs import async_send_motif, load_motifs

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[SelectEntity] = []
    if driver_supports(hass, entry.entry_id, "supports_mode"):
        entities.append(BleLedSignModeSelect(hass, entry))
    driver = get_entry_driver(hass, entry.entry_id)
    if driver is not None and driver.display_modes:
        entities.append(BleLedSignDisplayModeSelect(hass, entry))
    if driver is not None and getattr(driver, "driver_id", "") == "coolled":
        motifs = await hass.async_add_executor_job(load_motifs)
        entities.append(CoolLedMotifSelect(hass, entry, motifs))
    async_add_entities(entities)


class CoolLedMotifSelect(RestoreEntity, SelectEntity):
    """Pick a bundled motif; choosing one sends it to the sign."""

    _attr_has_entity_name = True
    _attr_translation_key = "motif"
    _attr_icon = "mdi:image-multiple"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, motifs) -> None:
        address = hass.data[DOMAIN][entry.entry_id]["address"]
        self._hass = hass
        self._entry_id = entry.entry_id
        self._address = address
        self._identifier = address.replace(":", "")[-8:].upper()
        self._attr_unique_id = f"coolledx_{self._identifier}_motif"
        self._ids = {f"{m.id} {m.name}": m.id for m in motifs.values()}
        self._attr_options = list(self._ids)
        self._attr_current_option = None
        self._task: asyncio.Task | None = None

    @property
    def device_info(self) -> DeviceInfo:
        return build_device_info(self._address)

    async def async_select_option(self, option: str) -> None:
        """Start the upload in the background; it can take about a minute.

        Progress and errors show up in the Last operation sensor. A new
        choice cancels an upload that is still running.
        """
        if option not in self._ids:
            raise HomeAssistantError(f"Unknown motif: {option}")
        if self._task is not None and not self._task.done():
            self._task.cancel()
        self._attr_current_option = option
        self.async_write_ha_state()
        self._task = self.hass.async_create_background_task(
            self._upload(self._ids[option]), f"coolledx motif {self._ids[option]}"
        )

    async def _upload(self, motif_id: str) -> None:
        try:
            await async_send_motif(self._hass, self._entry_id, {"motif": motif_id})
        except asyncio.CancelledError:
            raise
        except Exception as err:  # noqa: BLE001 - reported, not raised
            _LOGGER.warning("Sending motif %s failed: %s", motif_id, err)

    async def async_will_remove_from_hass(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
        await super().async_will_remove_from_hass()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is not None and last_state.state in self._ids:
            self._attr_current_option = last_state.state


class BleLedSignModeSelect(RestoreEntity, SelectEntity):
    """Scroll mode selector."""

    _attr_has_entity_name = True
    _attr_translation_key = "mode"
    _attr_options = list(MODES_1248.values())

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        address = hass.data[DOMAIN][entry.entry_id]["address"]
        self._hass = hass
        self._entry_id = entry.entry_id
        self._address = address
        self._identifier = address.replace(":", "")[-8:].upper()
        self._attr_unique_id = f"coolledx_{self._identifier}_mode"
        self._attr_current_option = MODES_1248[1]

    @property
    def device_info(self) -> DeviceInfo:
        return build_device_info(self._address)

    @cached_property
    def available(self) -> bool:
        return True

    async def async_select_option(self, option: str) -> None:
        if option not in self._attr_options:
            raise HomeAssistantError(f"Unknown mode: {option}")

        mode = next(key for key, value in MODES_1248.items() if value == option)
        await async_send(
            self._hass,
            self._entry_id,
            lambda args: send_command(
                *args,
                "mode",
                mode,
            ),
        )
        self._attr_current_option = option
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is None:
            return
        if last_state.state in self._attr_options:
            self._attr_current_option = last_state.state


class BleLedSignDisplayModeSelect(RestoreEntity, SelectEntity):
    """Built-in display mode selector (clock, stopwatch, scoreboard, …)."""

    _attr_has_entity_name = True
    _attr_translation_key = "display_mode"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        address = hass.data[DOMAIN][entry.entry_id]["address"]
        self._hass = hass
        self._entry_id = entry.entry_id
        self._address = address
        self._identifier = address.replace(":", "")[-8:].upper()
        self._attr_unique_id = f"coolledx_{self._identifier}_display_mode"
        driver = get_entry_driver(hass, entry.entry_id)
        self._modes = dict(driver.display_modes) if driver else {}
        self._attr_options = list(self._modes)
        self._attr_current_option = (
            self._attr_options[0] if self._attr_options else None
        )

    @property
    def device_info(self) -> DeviceInfo:
        return build_device_info(self._address)

    @cached_property
    def available(self) -> bool:
        return True

    async def async_select_option(self, option: str) -> None:
        if option not in self._modes:
            raise HomeAssistantError(f"Unknown display mode: {option}")

        command, value = self._modes[option]
        await async_send(
            self._hass,
            self._entry_id,
            lambda args: send_command(
                *args,
                command,
                value,
            ),
        )
        self._attr_current_option = option
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last_state := await self.async_get_last_state()) is None:
            return
        if last_state.state in self._attr_options:
            self._attr_current_option = last_state.state
