"""Verify the locally installed GUI fork's dependency and license metadata."""
from importlib.metadata import metadata, requires
from pathlib import Path

from packaging.requirements import Requirement

root = Path(__file__).resolve().parents[1]
requirements = []
for raw in (root / "requirements.txt").read_text(encoding="utf-8").splitlines():
    line = raw.strip()
    if line and not line.startswith(("#", "--extra-index-url ")):
        requirements.append(Requirement(line))
installed = [Requirement(item) for item in requires("realesrgan")]
assert set(installed) == set(requirements), (installed, requirements)
info = metadata("realesrgan")
assert "License :: OSI Approved :: BSD License" in info.get_all("Classifier")
assert info["Home-page"] == "https://github.com/leonardolv/Real-ESRGAN-GUI"
assert "Upstream, https://github.com/xinntao/Real-ESRGAN" in info.get_all("Project-URL")
print(f"Verified {len(installed)} actual installed dependency declarations and fork attribution")
