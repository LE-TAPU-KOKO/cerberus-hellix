"""Build the private review archive from a fresh locked runtime. Windows x64 only."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from importlib.metadata import distributions
from pathlib import Path
from urllib.request import urlopen

root = Path(__file__).resolve().parents[1]
work = root / ".hellix"
home = work / "Hellix-0.25"
runtime = home / "python"
pkg = runtime / "packages"
embed = work / "embed.zip"


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def copy(src, dst):
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "_virtualenv.*", "*.pth", "*.log"),
    )


def build():
    if sys.platform != "win32" or home.exists():
        raise SystemExit("Build under Windows with a fresh .hellix/Hellix-0.25 output folder.")
    if not embed.exists():
        with urlopen(
            "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip", timeout=60
        ) as f:
            embed.write_bytes(f.read())
    if digest(embed) != "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3":
        raise ValueError("Unexpected embedded runtime.")
    subprocess.run(
        [
            "uv",
            "sync",
            "--locked",
            "--no-dev",
            "--no-install-project",
            "--python",
            "3.12",
            "--link-mode",
            "copy",
        ],
        cwd=root,
        env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(work / "ship-env")},
        check=True,
    )
    subprocess.run(["npm.cmd", "--prefix", "studio", "run", "build"], check=True, cwd=root)
    with zipfile.ZipFile(embed) as z:
        z.extractall(runtime)
    (runtime / "python312._pth").write_text("python312.zip\n.\npackages\n..\nimport site\n")
    copy(work / "ship-env/Lib/site-packages", pkg)
    for folder in ("bench", "hellix", "studio/dist"):
        copy(root / folder, home / folder)
    for group in ("path-v1", "shape-v2", "behavior-v1", "inductive-v1"):
        folder = work / "models" / group
        dest = home / ".hellix/models" / group
        dest.mkdir(parents=True)
        for name in {
            "path-v1": ["manifest.json", "text.onnx", "trees.txt"],
            "shape-v2": ["manifest.json", "shape.txt"],
            "behavior-v1": ["card.json", "weights.npz"],
            "inductive-v1": ["card.json", "graph.npz", "history.npz", "retention.npz"],
        }[group]:
            shutil.copyfile(folder / name, dest / name)
    shutil.copyfile(root / "LICENSE", home / "LICENSE")
    shutil.copyfile(root / "lab/install_windows.py", home / "setup.py")
    for name, launch in [
        ("Protect", "-m hellix.launch"),
        ("Range", "-m hellix.launch --range"),
        ("Install", "setup.py"),
    ]:
        (home / (name + ".cmd")).write_text(
            '@echo off\nsetlocal\ncd /d "%~dp0"\n"python\\python.exe" -B '
            + launch
            + "\nif errorlevel 1 pause\n"
        )
    (home / "READ ME.txt").write_text(
        """HELLIX 0.25   |   PRIVATE PROJECT REVIEW
Extract the entire folder first. Double-click Range.cmd to practise offline or Protect.cmd for live monitoring.
Keep the console open. Stop capture before closing. Use one copy of Hellix at a time.
Install.cmd optionally verifies and copies a fresh installation to %LOCALAPPDATA%\\Hellix\\0.25.
Run Range.cmd from the folder it opens. No administrator access or network download is required.
If Windows lacks the Microsoft Visual C++ x64 runtime, install it from Microsoft before use.
Npcap is optional and separate. TCP sampling and simulations work without the driver.
History is local and unencrypted. Back up the installed folder with the server stopped. Restore to a new
folder. To uninstall, close the console, preserve any history you need and remove only your installed folder.
No services, registry changes or global shortcuts are installed. Keep any previous version for rollback.
Provided for personal demonstration. Check third-party terms and model rights before redistribution.
""",
        encoding="utf8",
    )
    deps = [
        {
            "name": d.name,
            "version": d.version,
            "license": d.metadata.get("License-Expression")
            or d.metadata.get("License")
            or "see distribution",
        }
        for d in distributions(path=[str(pkg)])
    ]
    lock = json.loads((root / "studio/package-lock.json").read_text())
    npm = [
        {"name": k, "version": v.get("version"), "license": v.get("license")}
        for k, v in lock["packages"].items()
        if k and not v.get("dev")
    ]
    (home / "components.json").write_text(
        json.dumps(
            {
                "python": "3.12.10 x64",
                "embedded_sha256": digest(embed),
                "packages": deps,
                "web": npm,
                "models": "See .hellix/models for local advisory model cards. No training corpora or workstation database included.",
            },
            indent=2,
        )
    )
    for name in [
        "three",
        "react",
        "react-dom",
        "lucide-react",
        "@fontsource-variable/manrope",
        "@fontsource/ibm-plex-mono",
        "scheduler",
    ]:
        for f in (root / "studio/node_modules" / name).glob("LICENSE*"):
            if f.is_file():
                shutil.copyfile(f, home / (name.replace("/", "-") + "-LICENSE.txt"))
    files = {f.relative_to(home).as_posix(): digest(f) for f in home.rglob("*") if f.is_file()}
    if any(
        k.endswith((".sqlite3", ".db", ".env", ".key", ".pem")) and not k.endswith("cacert.pem")
        for k in files
    ):
        raise ValueError("Unexpected local files in payload")
    (home / "checksums.json").write_text(json.dumps(files, indent=2))
    shutil.make_archive(str(work / home.name), "zip", work, home.name)
    print(home, digest(work / (home.name + ".zip")))


if __name__ == "__main__":
    build()
