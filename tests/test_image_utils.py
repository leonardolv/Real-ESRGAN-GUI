"""Tests for gui.utils.image_utils.generate_thumbnail (no Tk required)."""

import numpy as np
from PIL import Image

from gui.utils.image_utils import generate_thumbnail


def test_16bit_greyscale_is_scaled_not_clipped(tmp_path):
    arr = np.full((20, 20), 20000, np.uint16)  # ~30 % grey
    p = tmp_path / "g16.png"
    Image.fromarray(arr).save(p)
    px = np.array(generate_thumbnail(p))[0, 0]
    assert 70 <= px[0] <= 90  # was 255 (white) before


def test_fully_transparent_la_uses_preview_background(tmp_path):
    p = tmp_path / "la.png"
    Image.new("LA", (10, 10), (255, 0)).save(p)
    assert tuple(np.array(generate_thumbnail(p))[0, 0]) == (30, 30, 30)


def test_palette_transparency_uses_preview_background(tmp_path):
    im = Image.new("P", (10, 10), 0)
    im.putpalette([255, 0, 0] * 256)
    p = tmp_path / "p.png"
    im.save(p, transparency=0)
    assert tuple(np.array(generate_thumbnail(p))[0, 0]) == (30, 30, 30)


def test_opaque_rgb_unchanged_and_capped(tmp_path):
    p = tmp_path / "rgb.png"
    Image.new("RGB", (400, 200), (10, 200, 30)).save(p)
    t = generate_thumbnail(p, max_size=100)
    assert t.mode == "RGB" and t.size == (100, 50)
    assert tuple(np.array(t)[0, 0]) == (10, 200, 30)


def test_unreadable_returns_none(tmp_path):
    p = tmp_path / "bad.png"
    p.write_bytes(b"nope")
    assert generate_thumbnail(p) is None
