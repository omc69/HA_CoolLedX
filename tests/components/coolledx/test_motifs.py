"""Bundled motifs and the send_motif service."""

from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.coolledx.const import DOMAIN
from custom_components.coolledx.motifs import PLANE, first_frame, load_motifs

from .conftest import BleakTransport


def test_all_motifs_load_with_consistent_sizes():
    motifs = load_motifs()
    assert len(motifs) == 360
    kinds = {key[0] for key in motifs}
    assert kinds == {"s", "d", "e"}
    for motif in motifs.values():
        assert motif.frames >= 1, motif.id
        assert len(motif.data) == motif.frames * 3 * PLANE, motif.id
        assert motif.name, motif.id


def test_first_frame_decodes_the_eyeballs():
    image = first_frame(load_motifs()["d120"])
    assert image.size == (96, 16)
    colors = set(image.getdata())
    assert (255, 255, 255) in colors and (255, 0, 0) in colors


def test_emoji_is_centered():
    image = first_frame(load_motifs()["e055"])  # heart
    lit = [
        x for x in range(96) for y in range(16) if image.getpixel((x, y)) != (0, 0, 0)
    ]
    assert min(lit) >= 40 and max(lit) <= 55


def _as_16x96(hass, entry):
    device = hass.data[DOMAIN][entry.entry_id]["data"].device
    device.columns, device.rows, device.color_type = 96, 16, 1
    return hass.data[DOMAIN][entry.entry_id]["device_id"]


async def test_send_motif_sends_the_animation(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, transport: BleakTransport
) -> None:
    device_id = _as_16x96(hass, loaded_entry)
    transport.clear()
    await hass.services.async_call(
        DOMAIN, "send_motif", {"device_id": device_id, "motif": "s058"}, blocking=True
    )
    assert len(b"".join(data for _u, data, _r in transport.writes)) > 576


async def test_dry_run_sends_nothing(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, transport: BleakTransport
) -> None:
    device_id = _as_16x96(hass, loaded_entry)
    transport.clear()
    await hass.services.async_call(
        DOMAIN,
        "send_motif",
        {"device_id": device_id, "motif": "d120", "dry_run": True},
        blocking=True,
    )
    assert not transport.writes


async def test_other_panel_sizes_are_refused(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    device_id = hass.data[DOMAIN][loaded_entry.entry_id]["device_id"]
    with pytest.raises(HomeAssistantError, match="16x96"):
        await hass.services.async_call(
            DOMAIN,
            "send_motif",
            {"device_id": device_id, "motif": "s058"},
            blocking=True,
        )


async def test_unknown_motif_is_refused(
    hass: HomeAssistant, loaded_entry: MockConfigEntry
) -> None:
    device_id = _as_16x96(hass, loaded_entry)
    with pytest.raises(HomeAssistantError, match="Unknown motif"):
        await hass.services.async_call(
            DOMAIN,
            "send_motif",
            {"device_id": device_id, "motif": "x999"},
            blocking=True,
        )


async def test_motif_select_sends_the_chosen_motif(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, transport: BleakTransport
) -> None:
    _as_16x96(hass, loaded_entry)
    entity_id = "select.coolledx_ccddeeff_motif"
    state = hass.states.get(entity_id)
    assert state is not None
    assert "d120 Eyeballs" in state.attributes["options"]
    assert len(state.attributes["options"]) == 360
    transport.clear()
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": entity_id, "option": "d120 Eyeballs"},
        blocking=True,
    )
    assert hass.states.get(entity_id).state == "d120 Eyeballs"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert transport.writes
