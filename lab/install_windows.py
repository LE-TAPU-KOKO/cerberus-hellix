"""Verify and install a fresh private copy without overwriting any existing data."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def verify(src):
    for name, expected in json.loads((src / "checksums.json").read_text()).items():
        item = (src / name).resolve()
        if (
            not item.is_relative_to(src)
            or hashlib.sha256(item.read_bytes()).hexdigest() != expected
        ):
            raise SystemExit(f"Integrity check failed for {name}")


def install():
    src = Path(__file__).resolve().parent
    verify(src)
    if "--verify" in sys.argv:
        print("Integrity verified.")
        return
    parent = Path(os.environ["LOCALAPPDATA"]) / "Hellix"
    parent.mkdir(parents=True, exist_ok=True)
    dest = parent / "0.25"
    if dest.exists():
        raise SystemExit(f"Already installed. No files were changed. Open {dest}")
    with TemporaryDirectory(dir=parent) as temp:
        stage = Path(temp) / "app"
        for name in [*json.loads((src / "checksums.json").read_text()), "checksums.json"]:
            target = stage / name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src / name, target)
        verify(stage)
        subprocess.run(
            [
                str(stage / "python/python.exe"),
                "-B",
                "-c",
                "import hellix.api,onnxruntime,lightgbm,yara_x",
            ],
            cwd=stage,
            check=True,
        )
        stage.rename(dest)
    print("Installed in", dest)
    if "--quiet" not in sys.argv:
        os.startfile(str(dest))


if __name__ == "__main__":
    install()
