"""Bundled still images, animations and emojis for 16x96 CoolLED color panels.

The data in data/coolled_16x96.json.gz comes from the CoolLED1248 app and
is built by scripts/build_motifs.py; see docs/motifs.md for the catalog. Each
motif is sent byte for byte, already in the plane-grouped layout the panel
reads.
"""

from __future__ import annotations

import base64
import gzip
import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from PIL import Image

from .ble import async_send
from .const import COLOR_TYPE_SINGLE, DOMAIN
from .drivers.coolled.text import image_file_to_png_bytes
from .drivers.coolled.writer import send_animation_data

MOTIF_FILE = Path(__file__).parent / "data" / "coolled_16x96.json.gz"
COLUMNS, ROWS = 96, 16
PLANE = COLUMNS * 2


@dataclass(frozen=True)
class Motif:
    """One bundled motif."""

    id: str
    name: str
    frames: int
    speed_ms: int
    data: bytes


@cache
def load_motifs() -> dict[str, Motif]:
    """Read the bundled motifs (blocking; call from an executor)."""
    raw = json.loads(gzip.decompress(MOTIF_FILE.read_bytes()))
    return {
        item["id"]: Motif(
            id=item["id"],
            name=item["name"],
            frames=int(item["frames"]),
            speed_ms=int(item["speed_ms"]),
            data=base64.b64decode(item["data"]),
        )
        for item in raw
    }


def first_frame(motif: Motif) -> Image.Image:
    """The motif's first frame as an RGB image (for the preview)."""
    planes = [
        motif.data[(p * motif.frames) * PLANE : (p * motif.frames + 1) * PLANE]
        for p in range(3)
    ]
    image = Image.new("RGB", (COLUMNS, ROWS))
    pixels = image.load()
    for col in range(COLUMNS):
        for row in range(ROWS):
            byte, bit = 2 * col + (row >= 8), 7 - (row % 8)
            pixels[col, row] = tuple(
                255 * ((plane[byte] >> bit) & 1) for plane in planes
            )
    return image


async def async_send_motif(
    hass: HomeAssistant, entry_id: str, data: dict[str, Any]
) -> None:
    """Send the motif named in `data["motif"]` to one sign."""
    motifs = await hass.async_add_executor_job(load_motifs)
    motif = motifs.get(str(data.get("motif", "")))
    if motif is None:
        raise HomeAssistantError(f"Unknown motif: {data.get('motif')!r}")

    runtime = hass.data[DOMAIN][entry_id]
    device = runtime["data"].device
    if device is None:
        raise HomeAssistantError("Device metadata is not ready yet")
    if getattr(device, "driver_id", "coolled") != "coolled" or (
        device.columns,
        device.rows,
    ) != (COLUMNS, ROWS):
        raise HomeAssistantError(
            "Motifs are made for 16x96 CoolLED panels; this sign is "
            f"{device.rows}x{device.columns}"
        )
    if device.color_type == COLOR_TYPE_SINGLE:
        raise HomeAssistantError("Motifs need a color panel")

    preview = await hass.async_add_executor_job(
        lambda: image_file_to_png_bytes(first_frame(motif))
    )
    runtime["preview_coordinator"].async_set_updated_data(preview)
    if data.get("dry_run"):
        return

    speed_ms = int(data.get("speed_ms") or motif.speed_ms)
    await async_send(
        hass,
        entry_id,
        lambda args: send_animation_data(*args, motif.data, motif.frames, speed_ms),
        operation="send_motif",
    )
