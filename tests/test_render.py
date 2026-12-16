"""Unit tests for the 264x176 1-bpp E-Ink framebuffer renderer and vector icons."""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

from PIL import Image, ImageDraw

# Load const.py, icons.py, and render.py directly without requiring homeassistant installed
_COMP_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "displio_rebirth"
_pkg = types.ModuleType("custom_components.displio_rebirth")
_pkg.__path__ = [str(_COMP_DIR)]
sys.modules.setdefault("custom_components", types.ModuleType("custom_components"))
sys.modules["custom_components.displio_rebirth"] = _pkg


def _load_submodule(name: str):
    spec = importlib.util.spec_from_file_location(
        f"custom_components.displio_rebirth.{name}", _COMP_DIR / f"{name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"custom_components.displio_rebirth.{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


_load_submodule("const")
icons = _load_submodule("icons")
render = _load_submodule("render")


def test_white_image_is_all_zeros() -> None:
    """White background must encode to 0x00 bytes (0 = white on Displio EPD)."""
    img = Image.new("L", (264, 176), 255)
    fb = render.image_to_epd_bytes(img, dither=False)
    assert len(fb) == 5808
    assert fb == bytes([0x00] * 5808)


def test_black_image_is_all_ones() -> None:
    """Black ink must encode to 0xFF bytes (1 = black on Displio EPD)."""
    img = Image.new("L", (264, 176), 0)
    fb = render.image_to_epd_bytes(img, dither=False)
    assert len(fb) == 5808
    assert fb == bytes([0xFF] * 5808)


def test_msb_first_top_left_pixel() -> None:
    """Top-left black pixel (0, 0) must set bit 7 (0x80) of byte 0."""
    img = Image.new("L", (264, 176), 255)
    img.putpixel((0, 0), 0)
    fb = render.image_to_epd_bytes(img, dither=False)
    assert fb[0] == 0x80
    assert fb[1:] == bytes([0x00] * 5807)


def test_render_text_card_produces_non_empty_ink() -> None:
    """Classic text card with icon must produce exactly 5,808 bytes with visible black pixels."""
    fb = render.render_text_card(
        title="Living Room",
        body="22.4 °C",
        footer="Humidity 48%",
        icon="thermometer",
    )
    assert len(fb) == 5808
    ink_bits = sum((b).bit_count() for b in fb)
    assert 200 < ink_bits < (264 * 176) // 2


def test_render_text_card_invert() -> None:
    """Inverted card should have a predominantly black background."""
    fb = render.render_text_card(title="ALERT", body="Door open", invert=True)
    assert len(fb) == 5808
    ink_bits = sum((b).bit_count() for b in fb)
    assert ink_bits > (264 * 176) // 2


def test_render_split_card_all_four_orientations() -> None:
    """Split hero card renders cleanly in all 4 physical orientations."""
    outputs = {}
    for orient in ("landscape_right", "landscape_left", "portrait_up", "portrait_down"):
        fb = render.render_text_card(
            title="PARIS",
            subtitle="Cloudy",
            body="21.5°C",
            icon="mdi:weather-partly-cloudy",
            layout="split",
            orientation=orient,
            details=[
                {"icon": "droplet", "text": "48%"},
                {"icon": "wind", "text": "12 km/h"},
            ],
        )
        assert len(fb) == 5808
        ink_bits = sum((b).bit_count() for b in fb)
        assert 5000 < ink_bits < 38000
        outputs[orient] = fb
    # All 4 physical rotations must produce distinct framebuffers
    assert len(set(outputs.values())) == 4


def test_render_list_card_portrait() -> None:
    """List/agenda card renders cleanly in portrait orientation."""
    fb = render.render_text_card(
        title="Friday 13",
        subtitle="August",
        body="Dinner at mom's\nCall John\nPick up keys",
        icon="calendar",
        layout="list",
        orientation="portrait",
    )
    assert len(fb) == 5808
    ink_bits = sum((b).bit_count() for b in fb)
    assert 500 < ink_bits < (264 * 176) // 2


def test_render_grid_card_2x2() -> None:
    """2x2 dashboard grid renders 4 tiles with crisp dividers."""
    fb = render.render_grid_card(
        tiles=[
            {"title": "TEMP", "icon": "thermometer", "value": "21.5°C", "subtitle": "48% RH"},
            {"title": "WEATHER", "icon": "sun", "value": "22°C", "subtitle": "Sunny"},
            {"title": "MAIL", "icon": "mail", "value": "3", "subtitle": "Unread"},
            {"title": "ALERT", "icon": "bell", "value": "OK", "invert": True},
        ],
        orientation="landscape",
    )
    assert len(fb) == 5808
    ink_bits = sum((b).bit_count() for b in fb)
    assert 5000 < ink_bits < 35000


def test_all_vector_icons_draw_cleanly() -> None:
    """Every documented vector icon and mdi alias draws pixels without error."""
    sample = [
        "sun", "cloud", "partly_cloudy", "rain", "snow", "storm", "wind", "moon",
        "fog", "thermometer", "droplet", "mail", "calendar", "clock", "home",
        "light", "bolt", "power", "battery", "wifi", "lock", "unlock", "door",
        "window", "bell", "warning", "check", "cross", "list", "trash",
        "arrow_up", "arrow_down", "mdi:weather-sunny", "mdi:email",
    ]
    for name in sample:
        img = Image.new("L", (48, 48), 255)
        draw = ImageDraw.Draw(img)
        assert icons.draw_icon(draw, name, 4, 4, 40, fg=0, bg=255) is True
        assert any(px == 0 for px in img.getdata()), f"Icon {name} drew no pixels"


def test_bundled_bold_font_is_used() -> None:
    font = render._load_font(15)
    assert font.getname() == ("DejaVu Sans", "Bold")


def test_draw_text_thickens_strokes_and_keeps_gaps() -> None:
    font = render._load_font(15)

    def ink_count(fill: int, bg: int, thick: bool) -> int:
        img = Image.new("L", (80, 30), bg)
        draw = ImageDraw.Draw(img)
        if thick:
            render._draw_text(draw, (4, 4), "eis", fill=fill, font=font)
        else:
            draw.text((4, 4), "eis", fill=fill, font=font)
        return sum(1 for px in img.getdata() if (px >= 128) == (fill >= 128))

    # Dark on light gets heavier, light on dark heavier still.
    dark_gain = ink_count(0, 255, True) - ink_count(0, 255, False)
    light_gain = ink_count(255, 0, True) - ink_count(255, 0, False)
    assert 0 < dark_gain < light_gain

    # The dot of an "i" stays separated from its stem.
    img = Image.new("L", (30, 30), 255)
    render._draw_text(ImageDraw.Draw(img), (4, 4), "i", fill=0, font=font)
    box = img.point(lambda v: 255 - v).getbbox()
    rows = [
        any(img.getpixel((x, y)) < 128 for x in range(box[0], box[2]))
        for y in range(box[1], box[3])
    ]
    assert False in rows
