import cv2
import numpy as np
import pytest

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
        monkeypatch.setattr(cv2, "imwrite", lambda *_: failure == "empty")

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
