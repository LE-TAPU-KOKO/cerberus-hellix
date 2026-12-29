"""Assemble the private presentation kit without collecting local workstation history."""

import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
REVIEW = ROOT / "review"
APP = "Hellix-0.25/"
FINAL = REVIEW / "Final"
EXTRAS = {
    name: FINAL / name
    for name in (
        "START HERE.txt",
        "Hellix-IDS.mp4",
        "Hellix-ML.mp4",
        "Hellix-Review-I-ML.pdf",
        "Hellix-IDS.pptx",
        "Start-Here.pdf",
        "Practise.html",
        "Viva-Guide.pdf",
        "Printed-Report-Notes.pdf",
        "Verification.txt",
    )
}
EXTRAS["Extras/Hellix-IDS.en.srt"] = FINAL / "Hellix-IDS.en.srt"
EXTRAS["Extras/Hellix-ML.en.srt"] = FINAL / "Hellix-ML.en.srt"
EXTRAS["Extras/Printed-Report.pdf"] = REVIEW / "Hellix-Review-I-Reference.pdf"


def build():
    DIST.mkdir(exist_ok=True)
    installer = DIST / "Hellix-0.25-Windows.zip"
    kit = DIST / "Hellix-Review-Kit.zip"
    shutil.copyfile(ROOT / ".hellix/Hellix-0.25.zip", installer)
    with ZipFile(installer) as source:
        manifest = json.loads(source.read(APP + "checksums.json"))
        entries = [item.filename for item in source.infolist() if not item.is_dir()]
        expected = {APP + name for name in manifest} | {APP + "checksums.json"}
        if len(entries) != len(expected) or set(entries) != expected:
            raise ValueError("Unexpected installer contents")
        for name, digest in manifest.items():
            if hashlib.sha256(source.read(APP + name)).hexdigest() != digest:
                raise ValueError(f"Changed file {name}")
    shutil.copyfile(installer, kit)
    with ZipFile(kit, "a") as z:
        for name, path in EXTRAS.items():
            mode = ZIP_STORED if path.suffix in {".mp4", ".mp3"} else ZIP_DEFLATED
            z.write(path, name, compress_type=mode)
    with ZipFile(kit) as z:
        if z.testzip() is not None:
            raise ValueError("Damaged review kit")
        for name, path in EXTRAS.items():
            if z.read(name) != path.read_bytes():
                raise ValueError(f"Changed review material {name}")
    with (DIST / "SHA256.txt").open("w", encoding="ascii") as out:
        for path in (kit, installer):
            with path.open("rb") as file:
                digest = hashlib.file_digest(file, "sha256").hexdigest()
            print(digest, path.name, sep="  ", file=out)
            print(path, path.stat().st_size, digest)


if __name__ == "__main__":
    build()
