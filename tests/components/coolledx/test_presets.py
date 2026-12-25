"""The send_preset service."""

from __future__ import annotations

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.coolledx.const import DOMAIN
from custom_components.coolledx.drivers.coolled.commands import cmd_mode
from custom_components.coolledx.presets import (
    PRESETS,
    blink_frames,
    scroll_payload,
)

from .conftest import BleakTransport


def _sent(transport: BleakTransport) -> bytes:
    return b"".join(data for _uuid, data, _response in transport.writes)


def test_blink_frames_are_color_then_black():
    frames = blink_frames((0, 0, 255), 96, 16)
    assert [f.size for f in frames] == [(96, 16), (96, 16)]
    assert frames[0].getpixel((5, 5)) == (0, 0, 255)
    assert frames[1].getpixel((5, 5)) == (0, 0, 0)


@pytest.mark.parametrize(("rows", "size", "y"), [(16, 10, 3), (12, 8, 2)])
def test_scroll_payload_fits_the_panel_height(rows, size, y):
    [element] = scroll_payload("SOS", rows, "red")
    assert (element["size"], element["y"], element["x"]) == (size, y, 0)


def test_every_preset_is_complete():
    for name, preset in PRESETS.items():
        assert preset.kind in ("blink", "scroll"), name
        assert preset.color if preset.kind == "blink" else preset.text, name


async def test_blink_preset_sends_an_animation(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, transport: BleakTransport
) -> None:
    device_id = hass.data[DOMAIN][loaded_entry.entry_id]["device_id"]
    transport.clear()
    await hass.services.async_call(
        DOMAIN,
        "send_preset",
        {"device_id": device_id, "preset": "blink_green", "speed_ms": 300},
        blocking=True,
    )
    assert transport.writes


@pytest.mark.parametrize(("mode", "value"), [(None, 2), ("down", 5)])
async def test_scroll_preset_writes_text_then_sets_the_mode(
    hass: HomeAssistant,
    loaded_entry: MockConfigEntry,
    transport: BleakTransport,
    mode,
    value,
) -> None:
    device_id = hass.data[DOMAIN][loaded_entry.entry_id]["device_id"]
    transport.clear()
    data = {"device_id": device_id, "preset": "scroll_sos"}
    if mode:
        data["mode"] = mode
    await hass.services.async_call(DOMAIN, "send_preset", data, blocking=True)
    assert _sent(transport).endswith(cmd_mode(value))


async def test_unknown_preset_is_rejected(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    device_id = hass.data[DOMAIN][loaded_entry.entry_id]["device_id"]
    with pytest.raises((vol.Invalid, HomeAssistantError)):
        await hass.services.async_call(
            DOMAIN,
            "send_preset",
            {"device_id": device_id, "preset": "fireworks"},
            blocking=True,
        )
