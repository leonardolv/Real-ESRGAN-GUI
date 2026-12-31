import cv2
import numpy as np
import pytest
from PIL import Image

from gui.controllers.upscale_controller import MsgType, UpscaleController, UpscaleJob


@pytest.fixture
def job_setup(tmp_path, monkeypatch):
    source = tmp_path / "input.png"
    img = np.full((2, 3, 3), 123, dtype=np.uint8)
    assert cv2.imwrite(str(source), img)
    controller = UpscaleController(None)

    class Upsampler:
        def enhance(self, image, outscale):
            return image, None

    monkeypatch.setattr(controller, "_get_upsampler", lambda job: Upsampler())
    return controller, source


@pytest.mark.parametrize("failure", ["false", "empty", "locked"])
def test_failed_image_export_preserves_previous_output(job_setup, monkeypatch, failure):
    controller, source = job_setup
    previous = source.with_name("input_out.png")
    previous.write_bytes(b"last good output")

    def fail_replace(source_path, dest_path):
        raise PermissionError("locked output")

    if failure == "locked":
        monkeypatch.setattr("gui.controllers.upscale_controller.os.replace", fail_replace)
    else:
        monkeypatch.setattr(cv2, "imencode", lambda *_: (failure == "empty", np.empty(0, np.uint8)))

    controller._run_image_job(UpscaleJob(str(source), str(source.parent)))
    messages = controller.poll()
    assert any(msg.type is MsgType.ERROR and str(previous) in msg.data for msg in messages)
    assert not any(msg.type is MsgType.COMPLETE for msg in messages)
    assert previous.read_bytes() == b"last good output"
    assert set(source.parent.iterdir()) == {source, previous}


def test_image_export_refuses_to_replace_input(job_setup):
    controller, source = job_setup
    original = source.read_bytes()
    controller._run_image_job(UpscaleJob(str(source), str(source.parent), suffix=""))
    assert any(msg.type is MsgType.ERROR for msg in controller.poll())
    assert source.read_bytes() == original


def test_successful_image_export_is_readable(job_setup):
    controller, source = job_setup
    destination = source.with_name("input_out.png")
    destination.write_bytes(b"old")
    controller._run_image_job(UpscaleJob(str(source), str(source.parent)))
    assert any(msg.type is MsgType.COMPLETE for msg in controller.poll())
    np.testing.assert_array_equal(cv2.imread(str(destination)), cv2.imread(str(source)))


def _write_any_path(path, pixels):
    """Write a test picture without the OpenCV file functions under test."""
    ok, data = cv2.imencode(path.suffix, pixels)
    assert ok
    path.write_bytes(data.tobytes())


@pytest.mark.parametrize("name", [
    "Pictures/photo.png",
    "Imágenes/photo.png",
    "Pictures/corazón_ñ.png",
    "写真/写真.jpg",
    "Imágenes/Ελλάδα.webp",
    "Imágenes/cañón.tif",
])
def test_photo_with_accents_in_its_path_is_processed(tmp_path, name):
    """Open and process it in the real window. Only the neural network is replaced."""
    from gui.app import RealESRGANApp
    from gui.widgets.queue_panel import ItemStatus

    class Doubler:
        def enhance(self, img, outscale):
            return img.repeat(2, 0).repeat(2, 1), None

    source = tmp_path / name
    source.parent.mkdir()
    _write_any_path(source, np.full((8, 12, 3), 123, np.uint8))
    original = source.read_bytes()
    app = RealESRGANApp()
    try:
        app.withdraw()
        app.upscale_ctrl._get_upsampler = lambda job: Doubler()
        app.settings_panel.set_output_folder(str(source.parent))
        app.trigger_open_files([str(source)])
        app.queue_panel._process_all_btn.invoke()
        app.upscale_ctrl._worker.join(timeout=60)
        app.upscale_ctrl.poll()
        item = app.queue_panel.get_items()[0]
        assert item.status is ItemStatus.COMPLETED, item.error
        with Image.open(item.output_path) as result:
            assert result.size == (24, 16)
        # Only the original and one correctly named result, no leftovers.
        assert set(source.parent.iterdir()) == {source, source.with_stem(source.stem + "_out")}
        assert source.read_bytes() == original
    finally:
        app.destroy()
