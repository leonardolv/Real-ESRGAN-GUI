"""Image utility helpers - thumbnail generation, format detection, clipboard."""

import os
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageOps

# Formats accepted by cv2.imread and the GUI file dialogs
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif"}
VIDEO_EXTENSIONS = {".mp4", ".mkv", ".avi", ".mov", ".flv", ".webm"}
ALL_EXTENSIONS = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS

THUMBNAIL_MAX_PX = 2048  # Longest edge cap for preview thumbnails


def is_image_file(path: str | Path) -> bool:
    """Return True if *path* has an image extension."""
    return Path(path).suffix.lower() in IMAGE_EXTENSIONS


def is_video_file(path: str | Path) -> bool:
    """Return True if *path* has a video extension."""
    return Path(path).suffix.lower() in VIDEO_EXTENSIONS


def is_supported_file(path: str | Path) -> bool:
    """Return True if *path* is a supported image or video."""
    return Path(path).suffix.lower() in ALL_EXTENSIONS


def read_image(path: str | Path) -> Optional[np.ndarray]:
    """``cv2.imread(path, cv2.IMREAD_UNCHANGED)`` for any path; None if unreadable.

    On Windows OpenCV cannot open names with accents or other scripts, so
    Python reads the file and OpenCV only decodes it.
    """
    try:
        data = np.fromfile(path, np.uint8)
    except OSError:
        return None
    return cv2.imdecode(data, cv2.IMREAD_UNCHANGED) if data.size else None


def write_image(path: str | Path, pixels: np.ndarray) -> None:
    """``cv2.imwrite`` for any path. Raises OSError or cv2.error on failure."""
    ok, data = cv2.imencode(Path(path).suffix, pixels)
    if not ok or data.size == 0:
        raise OSError("The image encoder did not produce any data.")
    Path(path).write_bytes(data.data)


_ORIENTATION_TAG = 0x0112


def upright(img: Image.Image) -> Image.Image:
    """Turn a photo the way its camera's rotation note says, like any viewer does."""
    try:
        return ImageOps.exif_transpose(img)
    except Exception:
        return img  # unreadable note: show the picture as stored


def _png_may_hold_note(path: str | Path) -> bool:
    """Whether a PNG has a block that can carry a rotation note.

    Only the block headers are read. Pillow decodes the whole picture before
    it answers "no note", which would freeze the window for large files.
    """
    with open(path, "rb") as f:
        f.seek(8)  # PNG signature
        while len(header := f.read(8)) == 8:
            length, kind = int.from_bytes(header[:4], "big"), header[4:]
            if kind == b"eXIf":
                return True
            keyword = f.read(min(length, 22)) if kind in (b"tEXt", b"zTXt", b"iTXt") else b""
            if keyword.startswith((b"Raw profile type exif", b"XML:com.adobe.xmp")):
                return True
            f.seek(length - len(keyword) + 4, 1)  # rest of the block and its checksum
    return False


def _exif_orientation(path: str | Path) -> int:
    """Return the EXIF orientation (1-8) of *path*; 1 when absent or unreadable."""
    try:
        with Image.open(path) as img:
            if img.format == "PNG" and not _png_may_hold_note(path):
                return 1
            value = img.getexif().get(_ORIENTATION_TAG, 1)
    except Exception:
        return 1
    return value if value in range(1, 9) else 1


def apply_exif_orientation(path: str | Path, pixels: np.ndarray) -> np.ndarray:
    """Turn *pixels*, read from *path* with ``cv2.IMREAD_UNCHANGED``, upright.

    That flag keeps 16-bit values and transparency but skips the rotation
    note, and results are saved without the note, so it is applied here.
    Pixels are only moved, never resampled. OpenCV already turns TIFF files.
    """
    if Path(path).suffix.lower() in (".tif", ".tiff"):
        return pixels
    orientation = _exif_orientation(path)
    if orientation in (5, 6, 7, 8):
        pixels = cv2.transpose(pixels)
    flip = {2: 1, 3: -1, 4: 0, 6: 1, 7: -1, 8: 0}.get(orientation)
    return pixels if flip is None else cv2.flip(pixels, flip)


def get_image_info(path: str | Path) -> dict:
    """Return basic metadata for an image file.

    Returns dict with keys: width, height, mode, format, size_bytes.
    """
    p = Path(path)
    info: dict = {"path": str(p), "size_bytes": p.stat().st_size}
    try:
        with Image.open(p) as img:
            info["width"], info["height"] = img.size
            if _exif_orientation(p) in (5, 6, 7, 8):
                info["width"], info["height"] = img.height, img.width
            info["mode"] = img.mode  # "RGB", "RGBA", "L", etc.
            info["format"] = img.format  # "JPEG", "PNG", …
    except Exception:
        info["width"] = 0
        info["height"] = 0
        info["mode"] = "unknown"
        info["format"] = "unknown"
    return info


_PREVIEW_BG = (30, 30, 30)  # Matches the dark preview canvas


def _to_preview_rgb(img: Image.Image) -> Image.Image:
    """Convert any PIL image to RGB for display.

    * Transparency (RGBA, LA, palette/greyscale ``transparency`` entries) is
      composited onto the dark preview background instead of showing the
      colour that is hidden under fully transparent pixels.
    * 16-bit / float greyscale is scaled to 8 bit; a plain ``convert("RGB")``
      clips every value above 255, so most of such an image turned white.
    """
    if img.mode in ("I;16", "I;16L", "I;16B", "I", "F"):
        arr = np.asarray(img, dtype=np.float64)
        peak = arr.max(initial=0)
        if img.mode == "F":
            top = 1.0 if peak <= 1.0 else 255.0
        else:
            top = 65535.0 if peak > 255 else 255.0
        arr = np.clip(arr / top * 255.0, 0, 255).astype("uint8")
        return Image.fromarray(arr, "L").convert("RGB")
    if img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info:
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, _PREVIEW_BG)
        bg.paste(rgba, mask=rgba.getchannel("A"))
        return bg
    return img.convert("RGB")


def generate_thumbnail(
    path: str | Path,
    max_size: int = THUMBNAIL_MAX_PX,
) -> Optional[Image.Image]:
    """Open an image and return a PIL.Image thumbnail (RGB).

    The longest edge is capped at *max_size* px while preserving aspect
    ratio.  Returns ``None`` if the file can't be read.  The file handle is
    released before returning (it used to stay open until garbage
    collection, which locks the file on Windows).
    """
    try:
        with Image.open(path) as img:
            img.draft("RGB", (max_size, max_size))  # fast JPEG downscale
            img.thumbnail((max_size, max_size), Image.LANCZOS)
            return _to_preview_rgb(upright(img))
    except Exception:
        return None


def format_file_size(size_bytes: int) -> str:
    """Human-readable file size string."""
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024  # type: ignore[assignment]
    return f"{size_bytes:.1f} TB"


def format_dimensions(width: int, height: int) -> str:
    """Format dimensions like '1920 × 1080'."""
    return f"{width} × {height}"
