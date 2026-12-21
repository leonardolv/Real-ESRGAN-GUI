"""Persistent user configuration management.

Saves and restores GUI settings (window geometry, last-used model, output
preferences) to a JSON file in the user's home directory so everything
survives across sessions.
"""

import copy
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict

# Default config dir: ~/.realesrgan-gui/
CONFIG_DIR = Path.home() / ".realesrgan-gui"
CONFIG_FILE = CONFIG_DIR / "config.json"

_DEFAULTS: Dict[str, Any] = {
    # Window geometry
    "window_width": 1400,
    "window_height": 850,
    "window_x": None,
    "window_y": None,
    "window_maximized": False,

    # Model & processing
    "last_model": "RealESRGAN_x4plus",
    "last_scale": 4.0,
    "last_tile": 0,
    "tile_pad": 10,
    "pre_pad": 0,
    "face_enhance": False,
    "fp32": False,
    "denoise_strength": 0.5,
    "alpha_upsampler": "realesrgan",

    # Output
    "output_format": "auto",
    "output_suffix": "out",
    "output_folder": "results",

    # UI preferences
    "theme": "system",  # "system", "dark", "light"

    # File history
    "last_input_folder": "",
    "recent_files": [],
}

MAX_RECENT_FILES = 20


class Config:
    """Thread-safe, auto-persisting configuration store."""

    def __init__(self, path: Path | None = None):
        self._path = path or CONFIG_FILE
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = _fresh_defaults()
        self._load()

    # ------------------------------------------------------------------ #
    #  Public API                                                         #
    # ------------------------------------------------------------------ #

    def get(self, key: str, fallback: Any = None) -> Any:
        """Retrieve a config value, with optional fallback."""
        with self._lock:
            return self._data.get(key, fallback if fallback is not None else _DEFAULTS.get(key))

    def set(self, key: str, value: Any) -> None:
        """Set a config value and persist to disk."""
        with self._lock:
            self._data[key] = value
            self._save()

    def update(self, mapping: Dict[str, Any]) -> None:
        """Bulk-update multiple keys and persist once."""
        with self._lock:
            self._data.update(mapping)
            self._save()

    def reset(self) -> None:
        """Reset all settings to defaults."""
        with self._lock:
            self._data = _fresh_defaults()
            self._save()

    def add_recent_file(self, filepath: str) -> None:
        """Add a file to the recent-files list (most-recent first)."""
        with self._lock:
            # Build a new list - never mutate the stored one in place, it may
            # be shared with a caller's snapshot.
            recents = [f for f in self._data.get("recent_files", []) if f != filepath]
            recents.insert(0, filepath)
            self._data["recent_files"] = recents[:MAX_RECENT_FILES]
            self._save()

    @property
    def data(self) -> Dict[str, Any]:
        """Return an independent (deep) copy of all config data."""
        with self._lock:
            return copy.deepcopy(self._data)

    # ------------------------------------------------------------------ #
    #  Persistence                                                        #
    # ------------------------------------------------------------------ #

    def _load(self) -> None:
        """Load config from disk, merging with defaults for missing keys."""
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as f:
                    stored = json.load(f)
            except (json.JSONDecodeError, OSError, UnicodeDecodeError):
                # Corrupted file - fall back to defaults
                stored = {}
            # Merge: defaults first, then valid stored values overwrite
            self._data = _fresh_defaults()
            if isinstance(stored, dict):
                for key, value in stored.items():
                    if _is_valid_value(key, value):
                        self._data[key] = value
        # Ensure config dir exists for future saves
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def _save(self) -> None:
        """Persist current config to disk."""
        # Write to a temporary file in the same folder and swap it in, so a
        # crash or a failed write never leaves a truncated config behind.
        tmp_name = None
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(
                prefix=self._path.name + ".", suffix=".tmp", dir=self._path.parent
            )
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_name, self._path)
            tmp_name = None
        except (OSError, TypeError, ValueError):
            pass  # Silently fail - not critical
        finally:
            if tmp_name is not None:
                try:
                    os.remove(tmp_name)
                except OSError:
                    pass


def _fresh_defaults() -> Dict[str, Any]:
    """Return a deep copy of the defaults so mutable values are never shared."""
    return copy.deepcopy(_DEFAULTS)


def _is_valid_value(key: str, value: Any) -> bool:
    """Return True if *value* has a type compatible with the default for *key*.

    Unknown keys and keys whose default is ``None`` accept any value.  An
    ``int`` is accepted where a ``float`` is expected; ``bool`` is never
    accepted as a number (``bool`` is a subclass of ``int`` in Python).
    """
    if key not in _DEFAULTS or _DEFAULTS[key] is None:
        return True
    default = _DEFAULTS[key]
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, (int, float)):
        if isinstance(value, bool):
            return False
        if isinstance(default, float):
            return isinstance(value, (int, float))
        return isinstance(value, int)
    if isinstance(default, list):
        return isinstance(value, list) and all(isinstance(v, str) for v in value)
    return isinstance(value, type(default))
