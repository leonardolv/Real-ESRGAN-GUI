"""Bounded smoke check of the actual Windows launcher, without model inference."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest


def _process_parents():
    """Windows venv redirector can spawn the actual interpreter as a child."""
    class Entry(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", wintypes.WPARAM),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32FirstW.argtypes = (wintypes.HANDLE, ctypes.POINTER(Entry))
    kernel32.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(Entry))
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    snapshot = kernel32.CreateToolhelp32Snapshot(2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError()
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(entry)
        parents = {}
        ok = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            parents[entry.th32ProcessID] = entry.th32ParentProcessID
            ok = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        return parents
    finally:
        kernel32.CloseHandle(snapshot)


def _belongs_to_launcher(pid, launcher_pid, parents):
    seen = set()
    while pid and pid not in seen:
        if pid == launcher_pid:
            return True
        seen.add(pid)
        pid = parents.get(pid)
    return False


@pytest.mark.skipif(sys.platform != "win32", reason="Native Win32 window probe")
def test_clean_windows_launch(tmp_path):
    root = Path(__file__).resolve().parents[1]
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    env.pop("PYTEST_CURRENT_TEST", None)
    # conftest sets these library variables for legacy Tk tests; the user
    # runs the launcher from a fresh PowerShell so do not inherit them.
    env.pop("TCL_LIBRARY", None)
    env.pop("TK_LIBRARY", None)
    # A real child process exercises run_gui.py, not a mocked app constructor.
    with (tmp_path / "launcher.log").open("w+", encoding="utf-8") as log:
        proc = subprocess.Popen(
            [sys.executable, str(root / "run_gui.py")],
            cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT,
        )
        user32 = ctypes.windll.user32
        user32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
        user32.FindWindowW.restype = wintypes.HWND
        user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        user32.IsWindowVisible.argtypes = (wintypes.HWND,)
        hwnd = None
        observed = set()
        try:
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline and proc.poll() is None:
                candidate = user32.FindWindowW(None, "Real-ESRGAN GUI")
                if candidate:
                    pid = wintypes.DWORD()
                    user32.GetWindowThreadProcessId(candidate, ctypes.byref(pid))
                    parents = _process_parents() if pid.value != proc.pid else {}
                    visible = bool(user32.IsWindowVisible(candidate))
                    observed.add((pid.value, parents.get(pid.value), visible))
                    if _belongs_to_launcher(pid.value, proc.pid, parents) and visible:
                        hwnd = candidate
                        break
                time.sleep(0.2)
            log.flush()
            log.seek(0)
            assert hwnd, f"GUI did not open; launcher PID {proc.pid}, observed {observed}: {log.read()}"
            assert user32.PostMessageW(hwnd, 0x0010, 0, 0), "Could not close the app"
            assert proc.wait(timeout=30) == 0
            log.seek(0)
            assert "Traceback (most recent call last)" not in log.read()
            assert (home / ".realesrgan-gui" / "config.json").is_file()
        finally:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                               capture_output=True, timeout=10, check=False)
                if proc.poll() is None:
                    proc.kill()
                proc.wait(timeout=10)


def test_clean_install_opens_synthetic_image(tmp_path):
    import hashlib
    from PIL import Image
    from gui.app import RealESRGANApp

    image = tmp_path / "synthetic.png"
    Image.new("RGB", (36, 24), color=(0, 80, 160)).save(image)
    before = hashlib.sha256(image.read_bytes()).digest()
    app = RealESRGANApp()
    app.withdraw()
    try:
        app.trigger_open_files([str(image)])
        app.update_idletasks()
        assert app.queue_count() == 1
        assert app.queue_item_filenames() == ["synthetic.png"]
        assert app.queue_widget.is_item_queued(0)
        assert hashlib.sha256(image.read_bytes()).digest() == before
    finally:
        app._on_close()
