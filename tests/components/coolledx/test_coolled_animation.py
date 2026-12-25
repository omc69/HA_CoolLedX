"""Animation byte order for CoolLED color panels."""

from PIL import Image

from custom_components.coolledx.drivers.coolled.text import (
    image_to_draw_bytes,
    images_to_animation_bytes,
)

COLUMNS, ROWS = 96, 16
PLANE = COLUMNS * 2  # 8+8 layout: two bytes per column


def _solid(color):
    return Image.new("RGB", (COLUMNS, ROWS), color)


def test_color_animation_is_grouped_by_plane():
    """Red planes of all frames first, then green, then blue (app order)."""
    frames = [_solid((255, 0, 0)), _solid((0, 255, 0)), _solid((0, 0, 255))]
    data = images_to_animation_bytes(frames, COLUMNS, ROWS, color_type=1)

    assert len(data) == 3 * 3 * PLANE
    planes = [data[i * PLANE : (i + 1) * PLANE] for i in range(9)]
    lit = [any(plane) for plane in planes]
    # R: f0 on, f1 off, f2 off | G: f0 off, f1 on, f2 off | B: f0 off, f1 off, f2 on
    assert lit == [True, False, False, False, True, False, False, False, True]


def test_single_frame_matches_draw_bytes():
    frame = _solid((255, 255, 0))
    assert images_to_animation_bytes(
        [frame], COLUMNS, ROWS, color_type=1
    ) == image_to_draw_bytes(frame, COLUMNS, ROWS, color_type=1)


def test_single_color_animation_keeps_frame_order():
    frames = [_solid((255, 255, 255)), _solid((0, 0, 0))]
    data = images_to_animation_bytes(frames, COLUMNS, ROWS, color_type=0)
    assert len(data) == 2 * PLANE
    assert any(data[:PLANE]) and not any(data[PLANE:])
