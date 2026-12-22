"""Results of files that share a name must not replace each other.

The real window, worker thread and image files are used; only the neural
network is replaced.
"""

import numpy as np
import pytest
from PIL import Image

from gui.app import RealESRGANApp
from gui.controllers.upscale_controller import UpscaleController, UpscaleJob
from gui.widgets.queue_panel import ItemStatus


class Doubler:
    def enhance(self, img, outscale):
        return np.kron(img, np.ones((2, 2, 1), dtype=img.dtype)), None


@pytest.fixture
def app(tmp_path):
    window = RealESRGANApp()
    window.withdraw()
    window.upscale_ctrl._get_upsampler = lambda job: Doubler()
    window.settings_panel.set_output_folder(str(tmp_path / "out"))
    window.set_suffix("upscaled")
    yield window
    window.destroy()


def _photo(path, colour):
    path.parent.mkdir(exist_ok=True)
    Image.new("RGB", (8, 8), colour).save(path)
    return str(path)


def _run(app, action):
    action()
    app.upscale_ctrl._worker.join(timeout=20)
    assert not app.upscale_ctrl.is_busy
    app.upscale_ctrl.poll()


def _colour(path):
    with Image.open(path) as img:
        assert img.size == (16, 16)
        return img.convert("RGB").getpixel((0, 0))


def test_process_all_keeps_both_results(app, tmp_path):
    red = _photo(tmp_path / "day1" / "IMG_01.png", (255, 0, 0))
    blue = _photo(tmp_path / "day2" / "IMG_01.png", (0, 0, 255))
    app.trigger_open_files([red, blue])
    _run(app, app.queue_panel._process_all_btn.invoke)

    first, second = app.queue_panel.get_items()
    assert first.status is second.status is ItemStatus.COMPLETED
    assert first.output_path != second.output_path
    assert _colour(first.output_path) == (255, 0, 0)
    assert _colour(second.output_path) == (0, 0, 255)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["IMG_01_upscaled.png", "IMG_01_upscaled_2.png"]


def test_one_at_a_time_and_repeating_a_file(app, tmp_path):
    red = _photo(tmp_path / "day1" / "IMG_01.png", (255, 0, 0))
    blue = _photo(tmp_path / "day2" / "IMG_01.png", (0, 0, 255))
    app.trigger_open_files([red, blue])
    for row in (0, 1, 1, 0):  # each file twice
        app.queue_panel.select(row)
        _run(app, app.trigger_upscale)
    first, second = app.queue_panel.get_items()
    assert _colour(first.output_path) == (255, 0, 0)
    assert _colour(second.output_path) == (0, 0, 255)
    assert len(list((tmp_path / "out").iterdir())) == 2, "repeating a file replaces its own result"


@pytest.mark.parametrize("first, second, ext, names", [
    ("a/x.jpg", "a/x.png", "png", ["x_up.png", "x_up_2.png"]),
    ("a/x.jpg", "a/x.png", "auto", ["x_up.jpg", "x_up.png"]),
    ("a/X.png", "b/x.png", "auto", ["X_up.png", "x_up_2.png"]),
    ("a/clip.mp4", "b/clip.mkv", "mp4", ["clip_up.mp4", "clip_up_2.mp4"]),
])
def test_names(tmp_path, first, second, ext, names):
    controller = UpscaleController(model_manager=None)
    paths = [
        controller._resolve_output_path(
            UpscaleJob(input_path=str(tmp_path / p), output_path=str(tmp_path), output_ext=ext, suffix="up"),
            is_video=p.endswith(("mp4", "mkv")))
        for p in (first, second)
    ]
    assert paths == [str(tmp_path / n) for n in names]
