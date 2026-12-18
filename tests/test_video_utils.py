"""Tests for gui.utils.video_utils metadata parsing and video progress."""

import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from gui.utils import video_utils
from gui.utils.video_utils import get_video_info, video_frame_progress


def _fake_ffprobe(monkeypatch, payload):
    """Make get_video_info read *payload* as ffprobe's JSON output."""
    monkeypatch.setattr(video_utils.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(
        video_utils.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=0, stdout=json.dumps(payload)),
    )


def _stream(**extra):
    base = {"codec_type": "video", "width": 640, "height": 360, "avg_frame_rate": "25/1"}
    base.update(extra)
    return base


class TestFrameCount:
    def test_mp4_style_nb_frames_is_used(self, monkeypatch):
        _fake_ffprobe(monkeypatch, {"streams": [_stream(nb_frames="250")], "format": {"duration": "10.0"}})
        assert get_video_info("x.mp4")["nb_frames"] == 250

    def test_missing_nb_frames_is_estimated_from_duration(self, monkeypatch):
        # Matroska/WebM: no nb_frames on the stream at all.
        _fake_ffprobe(monkeypatch, {"streams": [_stream()], "format": {"duration": "10.0"}})
        info = get_video_info("x.mkv")
        assert info["nb_frames"] == 250
        assert info["width"] == 640 and info["fps"] == 25.0

    def test_na_values_do_not_discard_the_metadata(self, monkeypatch):
        # Used to raise ValueError inside the try and return {}, which made
        # the video job fail with "Cannot read video metadata".
        _fake_ffprobe(
            monkeypatch,
            {"streams": [_stream(nb_frames="N/A", duration="N/A")], "format": {"duration": "N/A"}},
        )
        info = get_video_info("x.webm")
        assert info["width"] == 640
        assert info["nb_frames"] == 0
        assert info["duration_s"] == 0

    def test_matroska_tags_are_used(self, monkeypatch):
        tags = {"DURATION": "00:00:04.000000000", "NUMBER_OF_FRAMES-eng": "97"}
        _fake_ffprobe(monkeypatch, {"streams": [_stream(tags=tags)], "format": {}})
        info = get_video_info("x.mkv")
        assert info["nb_frames"] == 97
        assert info["duration_s"] == 4.0

    def test_duration_tag_drives_the_estimate(self, monkeypatch):
        tags = {"DURATION-eng": "00:01:00.000"}
        _fake_ffprobe(monkeypatch, {"streams": [_stream(tags=tags)], "format": {}})
        assert get_video_info("x.mkv")["nb_frames"] == 1500

    def test_r_frame_rate_used_when_avg_is_zero(self, monkeypatch):
        stream = _stream(avg_frame_rate="0/0", r_frame_rate="30000/1001")
        _fake_ffprobe(monkeypatch, {"streams": [stream], "format": {"duration": "1.001"}})
        info = get_video_info("x.mkv")
        assert info["fps"] == pytest.approx(29.97, abs=0.001)
        assert info["nb_frames"] == 30


class TestVideoFrameProgress:
    def test_normal_progress(self):
        msg = video_frame_progress(50, 100)
        assert msg["percent"] == pytest.approx(50.0)
        assert msg["status"] == "Frame 50/100"

    def test_underestimated_total_never_passes_95_or_shows_n_over_smaller(self):
        msg = video_frame_progress(120, 100)
        assert msg["percent"] == 95.0
        assert msg["status"] == "Frame 120/120"

    def test_unknown_total(self):
        msg = video_frame_progress(7, 0)
        assert msg["percent"] == 5
        assert msg["status"] == "Frame 7"


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not installed")
@pytest.mark.parametrize("ext", ["mp4", "mkv", "webm"])
def test_real_container_reports_frame_count(tmp_path, ext):
    path = tmp_path / f"clip.{ext}"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi",
         "-i", "testsrc=size=64x48:rate=24", "-t", "2", str(path)],
        check=True, timeout=60,
    )
    info = get_video_info(str(path))
    assert info["width"] == 64 and info["height"] == 48
    assert info["nb_frames"] == 48
