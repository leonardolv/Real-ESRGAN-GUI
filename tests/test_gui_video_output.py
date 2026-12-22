import sys
import shutil
import subprocess

import ffmpeg
import pytest

from gui.controllers.upscale_controller import MsgType, UpscaleController, UpscaleJob

pytestmark = pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="FFmpeg and ffprobe are required for video export integration tests",
)


@pytest.fixture
def sample(tmp_path):
    source = tmp_path / "source.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=16x16:r=4:d=1",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source)],
        check=True, timeout=30,
    )
    return source


@pytest.mark.parametrize("case", ["success", "cancel", "encoder-failure", "source-collision"])
def test_video_output(sample, case, monkeypatch):
    destination = sample.with_name("source_out.mp4")
    destination.write_bytes(b"previous output")
    original = sample.read_bytes()
    controller = UpscaleController(None)

    class Upsampler:
        def enhance(self, image, outscale):
            if case == "cancel":
                controller.cancel()
            return image, None

    monkeypatch.setattr(controller, "_get_upsampler", lambda job: Upsampler())
    if case == "encoder-failure":
        real_output = ffmpeg.output

        def invalid_encoder(*args, **kwargs):
            if kwargs.get("vcodec") == "libx264":
                kwargs["vcodec"] = "not-a-real-encoder"
            return real_output(*args, **kwargs)

        monkeypatch.setattr(ffmpeg, "output", invalid_encoder)

    suffix = "" if case == "source-collision" else "out"
    controller._run_video_job(UpscaleJob(str(sample), str(sample.parent), outscale=1, suffix=suffix))
    msgs = controller.poll()
    assert sample.read_bytes() == original
    assert set(sample.parent.iterdir()) == {sample, destination}
    if case == "success":
        assert any(msg.type is MsgType.COMPLETE for msg in msgs)
        data = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(destination), "-f", "rawvideo",
             "-pix_fmt", "rgb24", "-"],
            check=True, capture_output=True, timeout=30,
        ).stdout
        assert len(data) == 4 * 16 * 16 * 3
        assert data[0] > 200 and data[1] < 30 and data[2] < 30
    else:
        assert not any(msg.type is MsgType.COMPLETE for msg in msgs)
        assert destination.read_bytes() == b"previous output"
        if case in {"encoder-failure", "source-collision"}:
            assert any(msg.type is MsgType.ERROR for msg in msgs)


@pytest.mark.skipif(sys.platform != "win32", reason="requires a Windows file lock")
def test_windows_locked_existing_target(sample, monkeypatch):
    import ctypes
    from ctypes import wintypes

    target = sample.with_name("source_out.mp4")
    target.write_bytes(b"previous output")
    original = sample.read_bytes()
    ctrl = UpscaleController(None)

    class Upsampler:
        def enhance(self, image, outscale):
            return image, None

    monkeypatch.setattr(ctrl, "_get_upsampler", lambda job: Upsampler())
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                 wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                 wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateFileW(str(target), 0x80000000, 1, None, 3, 0x80, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        ctrl._run_video_job(UpscaleJob(str(sample), str(sample.parent), outscale=1))
    finally:
        kernel.CloseHandle(handle)

    msgs = ctrl.poll()
    assert any(m.type is MsgType.ERROR and "Could not export video" in m.data for m in msgs), msgs
    assert not any(m.type is MsgType.COMPLETE for m in msgs)
    assert target.read_bytes() == b"previous output"
    assert sample.read_bytes() == original
    assert set(sample.parent.iterdir()) == {sample, target}
