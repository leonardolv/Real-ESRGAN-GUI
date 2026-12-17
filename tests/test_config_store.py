"""Tests for gui.utils.config.Config persistence robustness."""

import json
from pathlib import Path

from gui.utils import config as config_mod
from gui.utils.config import Config


def test_recent_files_do_not_leak_into_module_defaults(tmp_path):
    cfg = Config(path=tmp_path / "a.json")
    cfg.add_recent_file("/x/one.png")
    # The module-level defaults must stay untouched.
    assert config_mod._DEFAULTS["recent_files"] == []
    # A fresh store on a different file starts with no recent files.
    other = Config(path=tmp_path / "b.json")
    assert other.get("recent_files") == []


def test_reset_clears_recent_files(tmp_path):
    cfg = Config(path=tmp_path / "c.json")
    cfg.add_recent_file("/x/one.png")
    cfg.add_recent_file("/x/two.png")
    cfg.reset()
    assert cfg.get("recent_files") == []
    reloaded = Config(path=tmp_path / "c.json")
    assert reloaded.get("recent_files") == []


def test_data_returns_independent_copy(tmp_path):
    cfg = Config(path=tmp_path / "d.json")
    snapshot = cfg.data
    snapshot["recent_files"].append("/x/sneaky.png")
    assert cfg.get("recent_files") == []


def test_non_object_json_falls_back_to_defaults(tmp_path):
    path = tmp_path / "e.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")
    cfg = Config(path=path)  # must not raise
    assert cfg.get("last_model") == "RealESRGAN_x4plus"


def test_wrong_typed_values_are_replaced_by_defaults(tmp_path):
    path = tmp_path / "f.json"
    path.write_text(json.dumps({
        "last_scale": "four",
        "last_tile": None,
        "face_enhance": "yes",
        "recent_files": "not-a-list",
        "last_model": "RealESRNet_x4plus",
        "denoise_strength": 1,
        "window_x": 120,
    }), encoding="utf-8")
    cfg = Config(path=path)
    assert cfg.get("last_scale") == 4.0
    assert cfg.get("last_tile") == 0
    assert cfg.get("face_enhance") is False
    assert cfg.get("recent_files") == []
    # Valid values are kept; an int where a float is expected is fine,
    # and a key whose default is None accepts any value.
    assert cfg.get("last_model") == "RealESRNet_x4plus"
    assert cfg.get("denoise_strength") == 1
    assert cfg.get("window_x") == 120


def test_save_is_atomic_and_leaves_no_temp_files(tmp_path):
    path = tmp_path / "g.json"
    cfg = Config(path=path)
    cfg.set("last_model", "RealESRNet_x4plus")
    assert json.loads(path.read_text(encoding="utf-8"))["last_model"] == "RealESRNet_x4plus"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["g.json"]


def test_failed_save_keeps_previous_file(tmp_path, monkeypatch):
    path = tmp_path / "h.json"
    cfg = Config(path=path)
    cfg.set("last_model", "RealESRNet_x4plus")

    def boom(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(config_mod.json, "dump", boom)
    cfg.set("last_model", "Something_else")  # must not raise
    monkeypatch.undo()

    assert json.loads(path.read_text(encoding="utf-8"))["last_model"] == "RealESRNet_x4plus"
    assert sorted(p.name for p in Path(tmp_path).iterdir()) == ["h.json"]
