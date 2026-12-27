"""Save As regression using real GUI, worker and synthetic image; no model download."""
import os
from pathlib import Path
import shutil

import numpy as np
from PIL import Image
import pytest

from gui.app import RealESRGANApp
from gui.widgets.queue_panel import ItemStatus


class Doubler:
    def enhance(self, img, outscale):
        return np.kron(img, np.ones((2, 2, 1), dtype=img.dtype)), None


@pytest.fixture
def ready(tmp_path):
    app = RealESRGANApp()
    app.withdraw()
    try:
        app.upscale_ctrl._get_upsampler = lambda job: Doubler()
        app.settings_panel.set_output_folder(str(tmp_path / "out"))
        first, second = tmp_path / "red.png", tmp_path / "blue.png"
        Image.new("RGB", (8, 8), "red").save(first)
        Image.new("RGB", (8, 8), "blue").save(second)
        app.trigger_open_files([str(first), str(second)])
        app.queue_panel.select(0)
        assert app.trigger_upscale()
        app.upscale_ctrl._worker.join(timeout=20)
        assert not app.upscale_ctrl.is_busy
        app.upscale_ctrl.poll()
        item = app.queue_panel.get_selected()
        assert item.status is ItemStatus.COMPLETED
        yield app, first, second, Path(item.output_path)
    finally:
        app.destroy()


def test_save_copy_through_toolbar(ready, tmp_path, monkeypatch):
    app, first, second, result = ready
    before = first.read_bytes(), second.read_bytes(), result.read_bytes()
    target = tmp_path / "saved.png"
    target.write_bytes(b"old")
    dialog_args = {}
    def choose(**kw):
        dialog_args.update(kw)
        return str(target)
    monkeypatch.setattr("tkinter.filedialog.asksaveasfilename", choose)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    app.toolbar._save_btn.invoke()
    assert dialog_args["defaultextension"] == ".png"
    assert dialog_args["confirmoverwrite"] is True
    assert target.read_bytes() == result.read_bytes()
    with Image.open(target) as im:
        assert im.size == (16, 16)
        assert im.convert("RGB").getpixel((0, 0)) == (255, 0, 0)
    assert before == (first.read_bytes(), second.read_bytes(), result.read_bytes())


def test_refuses_queued_sources_result_alias_and_false_extension(ready, tmp_path):
    app, first, second, result = ready
    before = first.read_bytes(), second.read_bytes(), result.read_bytes()
    alias = tmp_path / "alias.png"
    os.link(second, alias)
    for target in (first, second, result, alias, tmp_path / "mislabel.jpg"):
        assert not app.trigger_save_output(str(target))
        assert app.status_message().startswith("Save As failed:")
    assert not (tmp_path / "mislabel.jpg").exists()
    assert alias.read_bytes() == second.read_bytes()
    assert before == (first.read_bytes(), second.read_bytes(), result.read_bytes())


@pytest.mark.parametrize("failure", ["copy", "replace"])
def test_failed_copy_preserves_previous_bytes(ready, tmp_path, monkeypatch, failure):
    app, first, second, result = ready
    target = tmp_path / "previous.png"
    target.write_bytes(b"existing")
    before = first.read_bytes(), second.read_bytes(), result.read_bytes()
    if failure == "copy":
        def fail(source, staged):
            Path(staged).write_bytes(b"partial")
            raise OSError("copy failed")
        monkeypatch.setattr(shutil, "copyfile", fail)
    else:
        def fail(source, dest):
            raise OSError("locked destination")
        monkeypatch.setattr(os, "replace", fail)
    assert not app.trigger_save_output(str(target))
    assert app.status_message().startswith("Save As failed:")
    assert target.read_bytes() == b"existing"
    assert not list(tmp_path.glob(".realesrgan-save-*"))
    assert before == (first.read_bytes(), second.read_bytes(), result.read_bytes())


def test_missing_result_recovery(ready, tmp_path):
    app, first, second, result = ready
    result.unlink()
    target = tmp_path / "copy.png"
    assert not app.trigger_save_output(str(target))
    assert "missing" in app.status_message()
    assert not target.exists()


def test_cleanup_failure_does_not_mask_failed_save(ready, tmp_path, monkeypatch):
    app, first, second, result = ready
    target = tmp_path / "previous.png"
    target.write_bytes(b"existing")
    real_unlink = Path.unlink
    def fail_copy(source, staged):
        Path(staged).write_bytes(b"partial")
        raise OSError("copy failed")
    def lock_temp(path, *args, **kwargs):
        if path.name.startswith(".realesrgan-save-"):
            raise OSError("temporary file locked")
        return real_unlink(path, *args, **kwargs)
    with monkeypatch.context() as m:
        m.setattr(shutil, "copyfile", fail_copy)
        m.setattr(Path, "unlink", lock_temp)
        assert not app.trigger_save_output(str(target))
    assert "copy failed" in app.status_message()
    assert "Temporary copy could not be removed" in app.status_message()
    assert target.read_bytes() == b"existing"
    staged = list(tmp_path.glob(".realesrgan-save-*"))
    assert len(staged) == 1
    staged[0].unlink()


def test_reset_does_not_save_previous_result(ready, tmp_path, monkeypatch):
    app, first, second, result = ready
    before = first.read_bytes(), second.read_bytes(), result.read_bytes()
    target = tmp_path / "existing.png"
    target.write_bytes(b"keep previous destination")
    # Exercise the same reset action used by the row's context menu.
    app.queue_panel.select(0)
    assert app.is_save_enabled() and app.preview.has_output()
    assert app.trigger_reset_queue_item_status(0)
    assert not app.is_save_enabled() and not app.preview.has_output()
    assert app.queue_panel.get_selected().status is ItemStatus.QUEUED
    # Keyboard shortcuts bypass the disabled toolbar: the action itself must refuse.
    attempts = []
    def choose(**kw):
        attempts.append(kw)
        return str(target)
    monkeypatch.setattr("tkinter.filedialog.asksaveasfilename", choose)
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    assert not app._save_output()
    assert "No completed result" in app.status_message()
    assert not attempts
    assert not app.trigger_save_output(str(target))
    assert target.read_bytes() == b"keep previous destination"
    assert before == (first.read_bytes(), second.read_bytes(), result.read_bytes())


@pytest.mark.skipif(os.name == "nt", reason="POSIX file permissions")
def test_saved_copy_keeps_result_permissions(ready, tmp_path):
    app, _, _, result = ready
    result.chmod(0o644)
    target = tmp_path / "shared.png"
    assert app.trigger_save_output(str(target))
    assert target.stat().st_mode & 0o777 == 0o644
