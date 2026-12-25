import os

from homeassistant.components.recorder.history import get_significant_states
from homeassistant.exceptions import HomeAssistantError
from imagespec import RenderContext, RenderError, render

from .drivers.coolled.colors import get_palette

DEFAULT_FONT = "Galmuri14.ttf"
# `write` uses the bundled NotoSans-Regular.ttf (Latin, Cyrillic and more).
WRITE_FONT = "NotoSans-Regular.ttf"


def map_weather_icon(icon: str) -> str:
    if icon.startswith("weather-"):
        weather_mapping = {
            "clear-night": "night",
            "partlycloudy": "partly-cloudy",
            "exceptional": "sunny-off",
        }
        clean_icon = icon.removeprefix("weather-")
        mapped = weather_mapping.get(clean_icon, clean_icon)
        return f"weather-{mapped}"
    else:
        return icon


def _make_context(hass, *, default_font, palette):
    def font_resolver(name):
        base_name = os.path.basename(name)

        # 1. Check local components fonts/ directory
        local_font_dir = os.path.join(os.path.dirname(__file__), "fonts")
        local_path = os.path.join(local_font_dir, base_name)
        if os.path.exists(local_path):
            return local_path

        # Also check inside fonts/galmuri/
        galmuri_path = os.path.join(local_font_dir, "galmuri", base_name)
        if os.path.exists(galmuri_path):
            return galmuri_path

        # 2. Check Home Assistant www/fonts
        www_fonts_dir = hass.config.path("www/fonts")
        www_path = os.path.join(www_fonts_dir, base_name)
        if os.path.exists(www_path):
            return www_path

        return None

    def history_provider(entity_ids, start, end):
        return get_significant_states(
            hass,
            start_time=start,
            entity_ids=list(entity_ids),
            significant_changes_only=False,
            minimal_response=True,
            no_attributes=False,
        )

    return RenderContext(
        font_resolver=font_resolver,
        history_provider=history_provider,
        default_font=default_font,
        palette=palette,
    )


def render_palette(color_type):
    """The sign's palette as RGBA tuples (duplicates dropped, order kept)."""
    palette = []
    for val in get_palette(color_type).values():
        if val not in palette:
            palette.append(val)
    return palette


def preprocess_payload(payload, height=None):
    """Prepare payload elements in place (the payload is a list of elements).

    Maps weather icon values and, when the matrix height is known, centers text
    vertically if no y position is given.
    """
    if not isinstance(payload, list):
        return
    for element in payload:
        if not isinstance(element, dict):
            continue
        if element.get("type") == "icon" and "value" in element:
            element["value"] = map_weather_icon(str(element["value"]))
        if (
            height is not None
            and element.get("type") == "text"
            and "y" not in element
            and "y_start" not in element
        ):
            # Use font size to estimate text height, center in matrix
            size = element.get("size", 14)
            element["y"] = max(0, (height - size) // 2)


def render_image(entity_id, device, service, hass):
    color_type = device.color_type

    # Deduplicate palette colors while preserving order
    palette = render_palette(color_type)

    bg_name = service.data.get("background", "black")
    payload = service.data.get("payload", "")

    preprocess_payload(payload, device.height)

    try:
        return render(
            payload=payload,
            width=device.width,
            height=device.height,
            rotate=int(service.data.get("rotate", 0)),
            rotate_mode="canvas",  # fixed resolution LED sign panel
            background=bg_name,
            context=_make_context(hass, default_font=WRITE_FONT, palette=palette),
        )
    except RenderError as err:
        raise HomeAssistantError(str(err)) from err
