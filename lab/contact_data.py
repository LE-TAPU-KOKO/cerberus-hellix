"""Pinned public proxy datasets. Read only data files, never execute repository code."""

import csv
import io
import json
import urllib.request
import zipfile

from lab.context_data import KAGGLE, ROOT, digest

BASE = ROOT / ".hellix/contact"
PINS = ROOT / "docs/contact-sources.json"
REPOS = {
    "directory": "shravyatgowda/user-behavior-anomaly-detection-fraud-project/2a12bcc25c3b429d67d305210d11c4568540c096/data/",
    "investigator": "naspter333/ato_investigator/db0a2edf29037ee0172564c2d1f1f6fbef6663ae/dist/data/events.csv",
    "manager": "Vikaskum77/AI-Risk-Manager/dece6e5c01864bf9c06fdf74feae6027b9d6e837/ml/data/raw/raw_events.csv",
}
KAGGLE_DATA = [
    ["ehr", "kashishmudliar/healthcare-ehr-access-logs-insider-threat-dataset", 1],
    ["baf", "sgpjesus/bank-account-fraud-dataset-neurips-2022/Base.csv", 2],
    ["pay", "rohit8527kmr7518/digital-payment-fraud-detection-benchmark", 3],
]
GITHUB = "https://raw.githubusercontent.com/"
URLS = {
    name + ".zip": KAGGLE + slug + "?datasetVersionNumber=" + str(v)
    for name, slug, v in KAGGLE_DATA
}
URLS.update(
    {
        name + ".csv": GITHUB + REPOS["directory"] + name + ".csv"
        for name in ("users", "devices", "labels_ground_truth", "login_events")
    }
)
URLS.update({k + ".csv": GITHUB + v for k, v in REPOS.items() if k != "directory"})


def prepare():
    BASE.mkdir(parents=True, exist_ok=True)
    pins = json.loads(PINS.read_text()) if PINS.exists() else {}
    actual = {}
    for k, url in URLS.items():
        path = BASE / k
        if not path.exists():
            tmp = path.with_suffix(".partial")
            with urllib.request.urlopen(url, timeout=120) as stream, tmp.open("wb") as f:
                while chunk := stream.read(1024**2):
                    f.write(chunk)
                    if f.tell() > (125_000_000 if k.endswith(".zip") else 4_000_000):
                        raise ValueError("Unexpected input size")
            if pins and digest(tmp) != pins[k]["sha256"]:
                raise ValueError("Changed source")
            tmp.replace(path)
        actual[k] = {"url": url, "sha256": digest(path), "bytes": path.stat().st_size}
        if pins and actual[k] != pins[k]:
            raise ValueError("Changed source")
    if not pins:
        PINS.write_text(json.dumps(actual, indent=2) + "\n")


def rows(name, member=None):
    file = BASE / (name + (".zip" if member else ".csv"))
    if digest(file) != json.loads(PINS.read_text())[file.name]["sha256"]:
        raise ValueError("Changed source")
    if member:
        with zipfile.ZipFile(file) as z:
            if z.getinfo(member).file_size > 300_000_000:
                raise ValueError("Unexpected input size")
            with z.open(member) as data:
                yield from csv.DictReader(io.TextIOWrapper(data, encoding="utf-8-sig"))
    else:
        with file.open(encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f)


if __name__ == "__main__":
    prepare()
