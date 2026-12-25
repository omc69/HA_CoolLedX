"""Brightness byte mapping for CoolLED panels."""

import pytest

from custom_components.coolledx.drivers.coolled.commands import (
    cmd_brightness,
    wire_brightness,
)


@pytest.mark.parametrize(
    ("level", "expected"),
    [(0, 0), (1, 1), (128, 128), (245, 245), (246, 246), (255, 255), (300, 255)],
)
def test_16_row_panels_take_the_raw_value(level, expected):
    """CoolLEDX 16-row panels: no offset (the app's 1696 path sends 0-255)."""
    assert wire_brightness(level, 16) == expected


@pytest.mark.parametrize(
    ("level", "expected"),
    [(0, 10), (100, 110), (245, 255), (246, 255), (255, 255), (-5, 10)],
)
def test_12_row_panels_keep_the_offset_but_never_wrap(level, expected):
    """1248 panels: +10 as in the app, clamped so high values stay bright."""
    assert wire_brightness(level, 12) == expected


def test_cmd_brightness_payload_is_clamped():
    assert cmd_brightness(300) == cmd_brightness(255)
    assert cmd_brightness(-1) == cmd_brightness(0)
