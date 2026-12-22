"""Editing the queue while a run is going on must not mix up the results.

The real controller, worker thread and image files are used; only the neural
network is replaced, by an upsampler that waits until the test lets it finish.
"""

import threading
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from gui.app import RealESRGANApp
from gui.widgets.queue_panel import ItemStatus

COLOURS = {"red.png": (255, 0, 0), "green.png": (0, 255, 0), "blue.png": (0, 0, 255)}


class HeldUpsampler:
    """Doubles the image, but only after ``release()`` for each file."""

    def __init__(self):
        self.started = threading.Semaphore(0)
        self._go = threading.Semaphore(0)
        self.fail_next = False

    def release(self):
        self._go.release()

    def enhance(self, img, outscale):
        self.started.release()
        assert self._go.acquire(timeout=10)
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("synthetic failure")
        return np.kron(img, np.ones((2, 2, 1), dtype=img.dtype)), None


@pytest.fixture
def run(tmp_path):
    for name, colour in COLOURS.items():
        Image.new("RGB", (8, 8), colour).save(tmp_path / name)
    app = RealESRGANApp()
    app.withdraw()
    held = HeldUpsampler()
    app.upscale_ctrl._get_upsampler = lambda job: held
    app.settings_panel.set_output_folder(str(tmp_path / "out"))
    app.trigger_open_files([str(tmp_path / n) for n in COLOURS])

    def finish_current():
        """Let the running file finish and deliver everything it reported."""
        worker = app.upscale_ctrl._worker
        held.release()
        while worker.is_alive() and not held.started.acquire(timeout=0.05):
            pass
        app.upscale_ctrl.poll()

    def start(action):
        action()
        assert held.started.acquire(timeout=10)
        app.upscale_ctrl.poll()

    yield SimpleNamespace(app=app, held=held, start=start, tmp=tmp_path,
                          finish_current=finish_current)
    app.upscale_ctrl.cancel()
    for _ in COLOURS:
        held.release()
    if app.upscale_ctrl._worker:
        app.upscale_ctrl._worker.join(timeout=10)
    app.destroy()


def item(app, name):
    return next(i for i in app.queue_panel.get_items() if i.filename == name)


def saved_colour(app, path):
    assert app.trigger_save_output(str(path))
    with Image.open(path) as img:
        return img.convert("RGB").getpixel((0, 0))


def test_removing_a_file_keeps_each_result_with_its_own_file(run):
    app = run.app
    run.start(app.queue_panel._process_all_btn.invoke)

    app.queue_panel.remove(0)          # red, the file being processed
    run.finish_current()               # red done
    assert item(app, "green.png").status is not ItemStatus.COMPLETED
    run.finish_current()               # green done
    run.finish_current()               # blue done

    for name in ("green.png", "blue.png"):
        app.queue_panel.select(app.queue_panel.item_filenames().index(name))
        assert saved_colour(app, run.tmp / f"copy_{name}") == COLOURS[name]
    # The removed file was still upscaled and written.
    assert (run.tmp / "out" / "red_out.png").is_file()


def test_moving_a_file_keeps_its_result(run):
    app = run.app
    run.start(app._upscale_btn.invoke)  # red, the selected file

    app.queue_panel.move_down(0)
    run.finish_current()

    assert item(app, "red.png").status is ItemStatus.COMPLETED
    assert item(app, "green.png").status is ItemStatus.QUEUED
    assert app.is_save_enabled()
    assert saved_colour(app, run.tmp / "copy.png") == COLOURS["red.png"]


def test_a_failure_is_shown_on_the_file_that_failed(run):
    app = run.app
    run.start(app._upscale_btn.invoke)

    app.queue_panel.move_down(0)
    run.held.fail_next = True
    run.finish_current()

    assert item(app, "red.png").status is ItemStatus.ERROR
    assert item(app, "green.png").status is ItemStatus.QUEUED


def test_clearing_then_adding_another_file_does_not_mark_it_done(run):
    app = run.app
    run.start(app._upscale_btn.invoke)

    app.queue_panel._clear_all_btn.invoke()
    app.trigger_open_files([str(run.tmp / "blue.png")])
    run.finish_current()

    blue = item(app, "blue.png")
    assert blue.status is ItemStatus.QUEUED
    assert blue.output_path is None
    assert not app.preview_has_output()
    assert not app.is_save_enabled()


def test_save_as_stays_off_when_another_file_is_selected(run):
    app = run.app
    run.start(app._upscale_btn.invoke)

    app.queue_panel.select(1)
    run.finish_current()

    assert item(app, "red.png").status is ItemStatus.COMPLETED
    assert not app.is_save_enabled()
    app.queue_panel.select(0)
    assert app.is_save_enabled()
