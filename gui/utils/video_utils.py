"""Video utility helpers - FFmpeg detection and video metadata."""

import shutil
import subprocess
from typing import Optional


def find_ffmpeg() -> Optional[str]:
    """Return the path to the ffmpeg binary, or None if not found."""
    path = shutil.which("ffmpeg")
    return path


def is_ffmpeg_available() -> bool:
    """Return True if ffmpeg is on PATH and executable."""
    return find_ffmpeg() is not None


def _to_float(value) -> float:
    """Parse an ffprobe number; "N/A", None and garbage become 0.0."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return 0.0
    if result != result or result in (float("inf"), float("-inf")):
        return 0.0
    return result


def _to_int(value) -> int:
    """Parse an ffprobe integer; "N/A", None and garbage become 0."""
    return int(_to_float(value))


def _parse_rate(rate) -> float:
    """Parse a frame rate such as "30000/1001" or "25"; 0.0 if unusable."""
    if not isinstance(rate, str) or not rate:
        return 0.0
    if "/" in rate:
        num, _, den = rate.partition("/")
        den_f = _to_float(den)
        return _to_float(num) / den_f if den_f > 0 else 0.0
    return _to_float(rate)


def _parse_timestamp(value) -> float:
    """Parse "HH:MM:SS.fff" (Matroska DURATION tag) into seconds."""
    if not isinstance(value, str) or not value:
        return 0.0
    total = 0.0
    try:
        for part in value.strip().split(":"):
            total = total * 60 + float(part)
    except ValueError:
        return 0.0
    return total if total > 0 else 0.0


def _tag(tags: dict, prefix: str):
    """Return the first tag whose upper-cased key starts with *prefix*.

    Matroska writes per-track statistics tags with a language suffix,
    e.g. "NUMBER_OF_FRAMES-eng".
    """
    for key, value in tags.items():
        if str(key).upper().startswith(prefix):
            return value
    return None


def _is_turned_sideways(stream: dict) -> bool:
    """Whether players, and FFmpeg when it decodes, turn this video by 90 or 270 degrees."""
    rotation = _tag(stream.get("tags") or {}, "ROTATE")  # FFmpeg before 5
    for side_data in stream.get("side_data_list") or []:
        if "rotation" in side_data:
            rotation = side_data["rotation"]
    # FFmpeg keeps the frame size for any other angle.
    return abs(_to_float(rotation) % 180 - 90) < 1


def get_video_info(video_path: str) -> dict:
    """Return basic metadata for a video file using ffprobe.

    Returns dict with keys: width, height, fps, duration_s, nb_frames, has_audio.
    Width and height are those of the decoded, upright frame: phones store
    portrait clips sideways and FFmpeg turns them while decoding.
    Returns empty dict on failure.
    """
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return {}

    try:
        result = subprocess.run(
            [
                ffprobe,
                "-v", "quiet",
                "-print_format", "json",
                "-show_streams",
                "-show_format",
                video_path,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        if result.returncode != 0:
            return {}

        import json
        data = json.loads(result.stdout)
        streams = data.get("streams", [])
        video_stream = next(
            (s for s in streams if s.get("codec_type") == "video"), None
        )
        if not video_stream:
            return {}

        fps = _parse_rate(video_stream.get("avg_frame_rate"))
        if fps <= 0:
            fps = _parse_rate(video_stream.get("r_frame_rate"))

        fmt = data.get("format", {}) or {}
        tags = video_stream.get("tags", {}) or {}
        duration_s = _to_float(fmt.get("duration"))
        if duration_s <= 0:
            duration_s = _to_float(video_stream.get("duration"))
        if duration_s <= 0:
            duration_s = _parse_timestamp(_tag(tags, "DURATION"))

        # MP4/MOV carry nb_frames on the stream. Matroska/WebM do not (and
        # ffprobe may report "N/A"), so fall back to the muxer's frame-count
        # tag, then to duration * fps.
        nb_frames = _to_int(video_stream.get("nb_frames"))
        if nb_frames <= 0:
            nb_frames = _to_int(_tag(tags, "NUMBER_OF_FRAMES"))
        if nb_frames <= 0 and duration_s > 0 and fps > 0:
            nb_frames = int(round(duration_s * fps))

        width = _to_int(video_stream.get("width"))
        height = _to_int(video_stream.get("height"))
        if _is_turned_sideways(video_stream):
            width, height = height, width

        return {
            "width": width,
            "height": height,
            "fps": round(fps, 3),
            "duration_s": round(duration_s, 2),
            "nb_frames": nb_frames,
            "has_audio": any(s.get("codec_type") == "audio" for s in streams),
        }
    except Exception:
        return {}


def format_duration(seconds: float) -> str:
    """Format seconds into M:SS or H:MM:SS."""
    seconds = int(seconds)
    if seconds < 3600:
        return f"{seconds // 60}:{seconds % 60:02d}"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h}:{m:02d}:{s:02d}"


def video_frame_progress(frame_idx: int, nb_frames: int) -> dict:
    """Progress message for a video job after *frame_idx* frames.

    Frames map onto 5-95 % (model loading and muxing take the ends).  The
    frame count is an estimate for some containers, so the percentage is
    capped at 95 and the total is never shown smaller than the frames
    already done.  With no estimate at all only the frame number is shown.
    """
    if nb_frames <= 0:
        return {"percent": 5, "status": f"Frame {frame_idx}"}
    pct = min(95.0, 5 + (frame_idx / nb_frames) * 90)
    total = max(nb_frames, frame_idx)
    return {"percent": pct, "status": f"Frame {frame_idx}/{total}"}
