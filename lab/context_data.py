"""Pinned external sources for the 0.6 study. Download data only, never extract archives."""

import csv
import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".hellix/context"
PINS = ROOT / "docs/context-sources.json"
KAGGLE = "https://www.kaggle.com/api/v1/datasets/download/"
SOURCES = {
    "iam.csv": "https://zenodo.org/api/records/22871318/files/events.csv/content",
    "login.zip": KAGGLE + "karanamshrivasta/login-fraud-detection-dataset?datasetVersionNumber=1",
    "database.zip": KAGGLE + "ak170577/db-login-anomaly?datasetVersionNumber=1",
    "commerce.zip": KAGGLE + "vbinh002/fraud-ecommerce?datasetVersionNumber=1",
}


def digest(path, algo="sha256"):
    with path.open("rb") as f:
        return hashlib.file_digest(f, algo).hexdigest()


def prepare():
    CACHE.mkdir(exist_ok=True, parents=True)
    pins = json.loads(PINS.read_text()) if PINS.exists() else {}
    actual = {}
    for name, url in reversed(SOURCES.items()):
        target = CACHE / name
        if not target.exists():
            tmp = target.with_suffix(".partial")
            with urllib.request.urlopen(url, timeout=100) as r, tmp.open("wb") as f:
                while block := r.read(1024**2):
                    f.write(block)
                    if f.tell() > (240 if name == "iam.csv" else 16) * 1024**2:
                        raise ValueError("Download exceeds bound")
            if name == "iam.csv" and digest(tmp, "md5") != "c06ba9fedb7442c2d7bf755c0f0b501a":
                raise ValueError("IAM source changed")
            if pins and digest(tmp) != pins[name]["sha256"]:
                raise ValueError("Source changed")
            tmp.replace(target)
        actual[name] = {"url": url, "sha256": digest(target), "bytes": target.stat().st_size}
        if pins and actual[name] != pins[name]:
            raise ValueError("Wrong input " + name)
        print(name, target.stat().st_size, flush=True)
    if not pins:
        PINS.write_text(json.dumps(actual, indent=2) + "\n", encoding="utf8")


def records(site):
    name = "iam.csv" if site == "iam" else site + ".zip"
    path = CACHE / name
    if digest(path) != json.loads(PINS.read_text())[name]["sha256"]:
        raise ValueError("Input mismatch")
    if site == "iam":
        with path.open(encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f)
        return
    with zipfile.ZipFile(path) as z:
        (member,) = [
            i
            for i in z.infolist()
            if i.filename.lower().endswith(".csv") and "ipaddress" not in i.filename.lower()
        ]
        if member.file_size > 40_000_000:
            raise ValueError("Member too large")
        with z.open(member) as h, io.TextIOWrapper(h, encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(
                line for line in f if not line.startswith("#") and line.strip(", \r\n")
            )


if __name__ == "__main__":
    prepare()
