"""The Alpha Channel choice in Settings decides how transparency is enlarged.

The real window, worker thread, files and RealESRGANer are used. Only the
neural network is a stand-in: it repeats each pixel, so its result is known.
"""

import cv2
import numpy as np
import pytest
import torch

from gui.app import RealESRGANApp
from gui.widgets.queue_panel import ItemStatus
from realesrgan import RealESRGANer

SCALE = 2


class Repeat(torch.nn.Module):
    def forward(self, x):
        return x.repeat_interleave(SCALE, 2).repeat_interleave(SCALE, 3)


@pytest.fixture
def upsampler(tmp_path):
    weights = tmp_path / "repeat.pth"
    torch.save({"params": {}}, weights)
    return RealESRGANer(SCALE, str(weights), model=Repeat(), pre_pad=0)


def _window(upsampler, out):
    window = RealESRGANApp()
    window.withdraw()
    window.upscale_ctrl._get_upsampler = lambda job: upsampler
    window.settings_panel.set_output_folder(str(out))
    window.settings_panel._scale_var.set(str(SCALE))
    return window


def _choose(window, value):
    """Pick an entry of the real menu, as a click does."""
    window.settings_panel._alpha_dropdown._dropdown_callback(value)


def _transparent_picture(path, dtype):
    """Hard edges in the transparency make the two methods, and any overflow, visible."""
    top = np.iinfo(dtype).max
    rng = np.random.default_rng(3)
    pixels = rng.integers(0, top, (10, 14, 4), dtype=dtype, endpoint=True)
    pixels[..., 3] = 0
    pixels[2:8, 3:11, 3] = top
    pixels[4:6, 5:7, 3] = top // 3
    assert cv2.imwrite(str(path), pixels)
    return pixels


def _bicubic(alpha):
    """Reference from PyTorch, which has its own bicubic code."""
    top = np.iinfo(alpha.dtype).max
    plane = torch.from_numpy(alpha.astype(np.float64) / top)[None, None]
    large = torch.nn.functional.interpolate(plane, scale_factor=SCALE, mode="bicubic", align_corners=False)
    return large.clamp(0, 1)[0, 0].numpy() * top


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16])
@pytest.mark.parametrize("run", ["one", "all"])
def test_the_choice_reaches_the_result(upsampler, tmp_path, dtype, run):
    source = tmp_path / "logo.png"
    pixels = _transparent_picture(source, dtype)
    results = {}
    for choice in ("realesrgan", "bicubic"):
        window = _window(upsampler, tmp_path / choice)
        try:
            _choose(window, choice)
            window.trigger_open_files([str(source)])
            button = window._upscale_btn if run == "one" else window.queue_panel._process_all_btn
            button.invoke()
            window.upscale_ctrl._worker.join(timeout=60)
            window.upscale_ctrl.poll()
            item = window.queue_panel.get_items()[0]
            assert item.status is ItemStatus.COMPLETED
            results[choice] = cv2.imread(item.output_path, cv2.IMREAD_UNCHANGED)
        finally:
            window.destroy()

    by_model, by_resize = results["realesrgan"], results["bicubic"]
    assert by_model.dtype == by_resize.dtype == dtype
    np.testing.assert_array_equal(by_model[..., :3], by_resize[..., :3])   # colors do not depend on it
    repeated = np.kron(pixels[..., 3], np.ones((SCALE, SCALE), dtype))
    np.testing.assert_allclose(by_model[..., 3].astype(int), repeated.astype(int), atol=np.iinfo(dtype).max // 255)
    np.testing.assert_allclose(by_resize[..., 3], _bicubic(pixels[..., 3]), atol=np.iinfo(dtype).max / 255)


def test_the_choice_is_remembered(upsampler, tmp_path):
    window = _window(upsampler, tmp_path)
    _choose(window, "bicubic")
    window.destroy()

    window = RealESRGANApp()
    try:
        window.withdraw()
        assert window.alpha_upsampler() == "bicubic"
        assert window.settings_panel.get_settings()["alpha_upsampler"] == "bicubic"
        window.settings_panel.load_settings({"alpha_upsampler": "unknown"})   # a damaged settings file
        assert window.alpha_upsampler() == "bicubic"
    finally:
        window.destroy()
