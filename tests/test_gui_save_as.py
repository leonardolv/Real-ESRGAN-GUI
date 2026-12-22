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
