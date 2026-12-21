"""ModelManager: multi-file (DNI) models need every weight file."""
import sys
import types

from gui.controllers.model_manager import ModelManager


def test_dni_model_not_downloaded_without_wdn_companion(tmp_path):
    (tmp_path / "realesr-general-x4v3.pth").write_bytes(b"x")
    mm = ModelManager(tmp_path)
    assert not mm.get("realesr-general-x4v3").downloaded
    assert len(mm.missing_files("realesr-general-x4v3")) == 1
    (tmp_path / "realesr-general-wdn-x4v3.pth").write_bytes(b"x")
    mm.refresh()
    assert mm.get("realesr-general-x4v3").downloaded


def test_single_file_model_unchanged(tmp_path):
    (tmp_path / "RealESRGAN_x4plus.pth").write_bytes(b"x")
    mm = ModelManager(tmp_path)
    assert mm.get("RealESRGAN_x4plus").downloaded
    assert mm.missing_files("nope") == []


def test_download_fetches_only_missing_files(tmp_path, monkeypatch):
    (tmp_path / "realesr-general-x4v3.pth").write_bytes(b"x")
    calls = []

    def fake(url, model_dir, progress=True, file_name=None):
        calls.append(url)
        out = tmp_path / url.rsplit("/", 1)[-1]
        out.write_bytes(b"x")
        return str(out)

    for n in ("basicsr", "basicsr.utils", "basicsr.utils.download_util"):
        monkeypatch.setitem(sys.modules, n, types.ModuleType(n))
    sys.modules["basicsr.utils.download_util"].load_file_from_url = fake
    mm = ModelManager(tmp_path)
    mm.download_model("realesr-general-x4v3")
    assert len(calls) == 1 and "wdn" in calls[0]
    assert mm.get("realesr-general-x4v3").downloaded
