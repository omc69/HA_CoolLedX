"""Ready-made sign contents for the ``send_preset`` service.

Blink presets send a two-frame animation (color, then black) sized to the
panel. Scroll presets render a text with ``write`` and then set the display
mode (``left`` unless the caller picks another one).
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from PIL import Image

from .ble import async_send
from .const import DOMAIN, MODES_1248
from .drivers import send_animation, send_command
from .drivers.coolled.text import image_file_to_png_bytes
from .renderer import render_image
from .services import async_deliver_image

DEFAULT_BLINK_MS = 500
DEFAULT_SCROLL_MODE = "left"
DEFAULT_SCROLL_COLOR = "red"


@dataclass(frozen=True)
class Preset:
    """One preset: a blink color or a scroll text."""

    kind: str  # "blink" or "scroll"
    color: tuple[int, int, int] | None = None
    text: str | None = None


PRESETS: dict[str, Preset] = {
    "blink_red": Preset("blink", color=(255, 0, 0)),
    "blink_green": Preset("blink", color=(0, 255, 0)),
    "blink_blue": Preset("blink", color=(0, 0, 255)),
    "blink_yellow": Preset("blink", color=(255, 255, 0)),
    "blink_magenta": Preset("blink", color=(255, 0, 255)),
    "blink_cyan": Preset("blink", color=(0, 255, 255)),
    "blink_white": Preset("blink", color=(255, 255, 255)),
    "scroll_alarm": Preset("scroll", text="ALARM   !   ALARM   !"),
    "scroll_sos": Preset("scroll", text="SOS   !   SOS   !"),
}

PRESET_NAMES = tuple(PRESETS)
MODE_NAMES = tuple(MODES_1248.values())


def blink_frames(
    color: tuple[int, int, int], columns: int, rows: int
) -> list[Image.Image]:
    """Two frames for a blink: the panel in `color`, then black."""
    return [
        Image.new("RGB", (columns, rows), color),
        Image.new("RGB", (columns, rows), (0, 0, 0)),
    ]


def scroll_payload(text: str, rows: int, color: str) -> list[dict[str, Any]]:
    """A `write` payload for a scroll text, sized to the panel height."""
    size = 10 if rows >= 16 else 8
    return [
        {
            "type": "text",
            "value": text,
            "x": 0,
            "y": max(0, (rows - size) // 2),
            "size": size,
            "color": color,
        }
    ]


def _save_gif(frames: list[Image.Image], speed_ms: int) -> str:
    handle, path = tempfile.mkstemp(prefix="coolledx_preset_", suffix=".gif")
    os.close(handle)
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=speed_ms,
        loop=0,
        optimize=False,
    )
    return path


async def async_send_preset(
    hass: HomeAssistant, entry_id: str, data: dict[str, Any]
) -> None:
    """Send the preset named in `data["preset"]` to one sign."""
    name = data.get("preset")
    preset = PRESETS.get(name)
    if preset is None:
        raise HomeAssistantError(f"Unknown preset: {name!r}")

    runtime = hass.data[DOMAIN][entry_id]
    device = runtime["data"].device
    if device is None or not device.columns or not device.rows:
        raise HomeAssistantError("Device metadata is not ready yet")

    if preset.kind == "blink":
        speed_ms = int(data.get("speed_ms", DEFAULT_BLINK_MS))
        frames = blink_frames(preset.color, device.columns, device.rows)
        path = await hass.async_add_executor_job(_save_gif, frames, speed_ms)
        try:
            await async_send(
                hass,
                entry_id,
                lambda args: send_animation(*args, path, speed_ms=speed_ms),
                operation="send_preset",
            )
        finally:
            await hass.async_add_executor_job(os.remove, path)
        return

    mode_name = data.get("mode", DEFAULT_SCROLL_MODE)
    mode = next((k for k, v in MODES_1248.items() if v == mode_name), None)
    if mode is None:
        raise HomeAssistantError(f"Unknown mode: {mode_name!r}")

    service = SimpleNamespace(
        data={
            "background": "black",
            "payload": scroll_payload(
                preset.text, device.rows, data.get("color", DEFAULT_SCROLL_COLOR)
            ),
        }
    )
    image = await hass.async_add_executor_job(
        render_image, entry_id, device, service, hass
    )
    png_bytes = await hass.async_add_executor_job(image_file_to_png_bytes, image)
    runtime["preview_coordinator"].async_set_updated_data(png_bytes)
    await async_deliver_image(
        hass, entry_id, image, png_bytes, threshold=128, invert=False, dry_run=False
    )
    # `write` sends no display mode; the scroll needs one.
    await async_send(
        hass,
        entry_id,
        lambda args: send_command(*args, "mode", mode),
        operation="send_preset",
    )
