"""Phones store portrait shots sideways plus a rotation note.

The result has to look like the original does in any viewer. The real window,
worker thread, FFmpeg and files are used; only the neural network is replaced.
"""

import shutil
import subprocess

import cv2
import numpy as np
import pytest
from PIL import Image, ImageOps

from gui.app import RealESRGANApp
from gui.utils.image_utils import apply_exif_orientation, generate_thumbnail, get_image_info
from gui.utils.video_utils import get_video_info
from gui.widgets.queue_panel import ItemStatus

ORIENTATION_TAG = 0x0112


class Doubler:
    def enhance(self, img, outscale):
        ones = np.ones((2, 2) + (1,) * (img.ndim - 2), dtype=img.dtype)
        return np.kron(img, ones), None


@pytest.fixture
def app(tmp_path):
    window = RealESRGANApp()
    window.withdraw()
    window.upscale_ctrl._get_upsampler = lambda job: Doubler()
    window.settings_panel.set_output_folder(str(tmp_path / "out"))
    window.settings_panel.set_suffix("upscaled")
    yield window
    window.destroy()


def _pixels():
    """A 48 x 32 picture whose four corners differ, so every turn or flip shows."""
    pixels = np.full((32, 48, 3), 90, np.uint8)
    pixels[:16, :24] = (250, 0, 0)
    pixels[:16, 24:] = (0, 250, 0)
    pixels[16:, :24] = (0, 0, 250)
    return pixels


def _photo(path, orientation):
    exif = Image.Exif()
    exif[ORIENTATION_TAG] = orientation
    options = {"quality": 100, "subsampling": 0} if path.suffix == ".jpg" else {}
    if path.suffix == ".webp":
        options = {"lossless": True}
    Image.fromarray(_pixels()).save(path, exif=exif, **options)
    return str(path)


def _process_all(app):
    app.queue_panel._process_all_btn.invoke()
    app.upscale_ctrl._worker.join(timeout=60)
    assert not app.upscale_ctrl.is_busy
    app.upscale_ctrl.poll()


def _as_viewed(path):
    """What Pillow, as an independent reader, shows for the file."""
    with Image.open(path) as img:
        return np.asarray(ImageOps.exif_transpose(img).convert("RGB")).astype(int)


@pytest.mark.parametrize("suffix, orientation", [
    *((".jpg", orientation) for orientation in range(1, 9)),
    (".png", 1), (".png", 6), (".webp", 1), (".webp", 8),
])
def test_photo_result_looks_like_the_original(app, tmp_path, suffix, orientation):
    source = _photo(tmp_path / f"photo{suffix}", orientation)
    original = (tmp_path / f"photo{suffix}").read_bytes()
    app.trigger_open_files([source])
    _process_all(app)

    item = app.queue_panel.get_items()[0]
    assert item.status is ItemStatus.COMPLETED
    expected = np.kron(_as_viewed(source), np.ones((2, 2, 1), int))
    result = _as_viewed(item.output_path)
    assert result.shape == expected.shape
    assert np.abs(result - expected).mean() < 6  # JPEG and WebP are lossy
    # The before picture, the size in the list and the hover picture agree.
    assert app.preview._input_image.size == (
        expected.shape[1] // 2, expected.shape[0] // 2)
    assert (item.width, item.height) == app.preview._input_image.size
    assert generate_thumbnail(source).size == app.preview._input_image.size
    assert (tmp_path / f"photo{suffix}").read_bytes() == original


def test_turning_keeps_sixteen_bit_values_and_transparency(tmp_path):
    rng = np.random.default_rng(1)
    pixels = rng.integers(0, 65536, (5, 7, 4), dtype=np.uint16)
    plain = tmp_path / "plain.png"
    assert cv2.imwrite(str(plain), pixels)
    np.testing.assert_array_equal(apply_exif_orientation(str(plain), pixels), pixels)

    exif = Image.Exif()
    exif[ORIENTATION_TAG] = 6
    tagged = tmp_path / "tagged.png"
    Image.new("RGB", (7, 5)).save(tagged, exif=exif)
    turned = apply_exif_orientation(str(tagged), pixels)
    assert turned.dtype == np.uint16
    np.testing.assert_array_equal(turned, np.rot90(pixels, -1))


def test_adding_a_png_without_a_note_does_not_decode_it(tmp_path, monkeypatch):
    from PIL import PngImagePlugin

    plain, tagged = tmp_path / "plain.png", _photo(tmp_path / "tagged.png", 6)
    text = PngImagePlugin.PngInfo()
    text.add_text("Comment", "an ordinary note")
    Image.fromarray(_pixels()).save(plain, pnginfo=text)
    # Some programs write the rotation note after the picture data.
    data = open(tagged, "rb").read()
    start = data.index(b"eXIf") - 4
    end = start + 12 + int.from_bytes(data[start:start + 4], "big")
    late = tmp_path / "late.png"
    late.write_bytes(data[:start] + data[end:-12] + data[start:end] + data[-12:])
    for path in (tagged, late):
        info = get_image_info(path)
        assert (info["width"], info["height"]) == (32, 48)

    def decoded(self):
        raise AssertionError("the whole picture was read")

    monkeypatch.setattr(PngImagePlugin.PngImageFile, "load", decoded)
    info = get_image_info(plain)
    assert (info["width"], info["height"], info["format"]) == (48, 32, "PNG")


def test_unreadable_rotation_note_is_ignored(tmp_path):
    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"not a picture")
    pixels = np.zeros((2, 3, 3), np.uint8)
    assert apply_exif_orientation(str(broken), pixels) is pixels
    assert get_image_info(broken)["width"] == 0


def _ffmpeg(*arguments):
    return subprocess.run(["ffmpeg", "-y", "-v", "error", *arguments],
                          check=True, capture_output=True, timeout=60).stdout


def _first_frame(path, width, height):
    data = _ffmpeg("-i", str(path), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-")
    return np.frombuffer(data, np.uint8).reshape(height, width, 3).astype(int)


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
                    reason="FFmpeg and ffprobe are required")
@pytest.mark.parametrize("rotation", [0, 60, 90, 180, 270])
def test_video_result_looks_like_the_original(app, tmp_path, rotation):
    still, flat, source = tmp_path / "s.png", tmp_path / "flat.mp4", tmp_path / "clip.mp4"
    Image.fromarray(_pixels()).save(still)
    _ffmpeg("-loop", "1", "-r", "5", "-i", str(still), "-frames:v", "4", "-c:v", "libx264",
            "-crf", "4", "-pix_fmt", "yuv420p", str(flat))
    try:
        _ffmpeg("-display_rotation", str(rotation), "-i", str(flat), "-c", "copy", str(source))
    except subprocess.CalledProcessError:
        pytest.skip("this FFmpeg cannot write a rotation note")
    width, height = (32, 48) if rotation in (90, 270) else (48, 32)
    info = get_video_info(str(source))
    assert (info["width"], info["height"]) == (width, height)

    app.trigger_open_files([str(source)])
    app.settings_panel.select_scale(2.0)
    _process_all(app)
    item = app.queue_panel.get_items()[0]
    assert item.status is ItemStatus.COMPLETED, item.error
    expected = np.kron(_first_frame(source, width, height), np.ones((2, 2, 1), int))
    result = _first_frame(item.output_path, width * 2, height * 2)
    assert np.abs(result - expected).mean() < 8


def test_older_ffprobe_rotate_tag_is_understood(monkeypatch):
    import json
    from types import SimpleNamespace

    from gui.utils import video_utils

    monkeypatch.setattr(video_utils.shutil, "which", lambda name: name)
    for extra, size in (
        ({"tags": {"rotate": "90"}}, (360, 640)),
        ({"tags": {"rotate": "180"}}, (640, 360)),
        ({"side_data_list": [{"rotation": -90}]}, (360, 640)),
        ({"side_data_list": [{"rotation": "N/A"}]}, (640, 360)),
        ({}, (640, 360)),
    ):
        stream = {"codec_type": "video", "width": 640, "height": 360, "avg_frame_rate": "25/1", **extra}
        payload = json.dumps({"streams": [stream]})
        monkeypatch.setattr(video_utils.subprocess, "run",
                            lambda *a, _p=payload, **k: SimpleNamespace(returncode=0, stdout=_p))
        info = get_video_info("x.mp4")
        assert (info["width"], info["height"]) == size
