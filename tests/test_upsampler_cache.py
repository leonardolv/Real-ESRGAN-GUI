"""The cached RealESRGANer must be rebuilt when its construction settings change."""

import sys
import types
from pathlib import Path

import pytest

pytest.importorskip("cv2")
try:  # the controller imports torch at module level; a stub is enough here
    import torch  # noqa: F401
except ImportError:
    _t = types.ModuleType("torch")
    _t.cuda = types.SimpleNamespace(is_available=lambda: False, empty_cache=lambda: None)
    sys.modules["torch"] = _t

from gui.controllers.model_manager import ModelManager
from gui.controllers.upscale_controller import UpscaleController, UpscaleJob


@pytest.fixture
def ctrl(tmp_path, monkeypatch):
    built = []

    class FakeUpsampler:
        def __init__(self, **kw):
            self.kw = kw
            built.append(kw)

    fake = types.ModuleType("realesrgan")
    fake.RealESRGANer = FakeUpsampler
    monkeypatch.setitem(sys.modules, "realesrgan", fake)

    mm = ModelManager(weights_dir=Path(tmp_path))
    monkeypatch.setattr(mm, "build_network", lambda name: object())
    for m in mm.list_all():
        m.downloaded = True
    c = UpscaleController(mm)
    c.built = built
    return c


def _job(**kw):
    return UpscaleJob(input_path="a.png", output_path=".", **kw)


def test_same_settings_reuse_upsampler(ctrl):
    a = ctrl._get_upsampler(_job())
    b = ctrl._get_upsampler(_job())
    assert a is b and len(ctrl.built) == 1


@pytest.mark.parametrize(
    "change",
    [{"tile": 256}, {"tile_pad": 32}, {"pre_pad": 4}, {"fp32": True}, {"gpu_id": 1}],
)
def test_changed_setting_rebuilds(ctrl, change):
    a = ctrl._get_upsampler(_job())
    b = ctrl._get_upsampler(_job(**change))
    assert a is not b and len(ctrl.built) == 2
    for k, v in change.items():
        expected = (not v) if k == "fp32" else v
        assert ctrl.built[1][{"fp32": "half"}.get(k, k)] == expected


def test_denoise_only_matters_for_dni_model(ctrl):
    a = ctrl._get_upsampler(_job(denoise_strength=0.2))
    assert ctrl._get_upsampler(_job(denoise_strength=0.9)) is a
    d1 = ctrl._get_upsampler(_job(model_name="realesr-general-x4v3", denoise_strength=0.2))
    d2 = ctrl._get_upsampler(_job(model_name="realesr-general-x4v3", denoise_strength=0.9))
    assert d1 is not d2
    assert d2.kw["dni_weight"] == [0.9, pytest.approx(0.1)]


def test_invalidate_clears_cache(ctrl):
    a = ctrl._get_upsampler(_job())
    ctrl.invalidate_model_cache()
    assert ctrl._get_upsampler(_job()) is not a
