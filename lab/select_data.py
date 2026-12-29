"""Public archives for 0.7. Read CSV only. Publish aggregate metrics and hashes."""

import json
import urllib.request

from lab.context_data import ROOT, digest

BASE = ROOT / ".hellix/select"
PINS = ROOT / "docs/select-sources.json"
URLS = {
    "finn.csv": "https://raw.githubusercontent.com/school-of-software/finngen-synthetic-login-dataset/4370de4ca6afe998b84c2945c08c7b2ee175dcf1/synthetic_login_activity_dataset.csv",
    "brady.csv": "https://raw.githubusercontent.com/BenBrady1/Behavioral_Anomaly_detection/93126dd1a72afd6f1541624a38bfaf8b60c3dd9d/Data/login_events.csv",
    "master.csv": "https://raw.githubusercontent.com/premashtekar/Identity-Theft-Spoofing-Risk-Analysis-Project---L1/7f78f55622ec3bf9d8dca8e675106764f7232dc0/master_login_data.csv",
    "anom.csv": "https://raw.githubusercontent.com/kabirmore-ship-it/AnomX/e56f3c249a2b01538c448dfec2af6e114a7ab59e/data/raw/events.csv",
    "guide.zip": "https://www.kaggle.com/api/v1/datasets/download/Microsoft/microsoft-security-incident-prediction?datasetVersionNumber=2",
}


def checked(name):
    p = BASE / name
    if digest(p) != json.loads(PINS.read_text())[name]["sha256"]:
        raise ValueError("Source mismatch " + name)
    return p


def download():
    BASE.mkdir(parents=True, exist_ok=True)
    pins = json.loads(PINS.read_text()) if PINS.exists() else {}
    result = {}
    for name, url in URLS.items():
        path = BASE / name
        if not path.exists():
            tmp = path.with_suffix(".partial")
            with urllib.request.urlopen(url, timeout=150) as response, tmp.open("wb") as out:
                while chunk := response.read(1024**2):
                    out.write(chunk)
                    if out.tell() > (540_000_000 if name.endswith(".zip") else 12_000_000):
                        raise ValueError("Unexpected download size")
            if pins and digest(tmp) != pins[name]["sha256"]:
                raise ValueError("Unexpected source " + name)
            tmp.replace(path)
        result[name] = {"url": url, "bytes": path.stat().st_size, "sha256": digest(path)}
        if pins and pins[name] != result[name]:
            raise ValueError("Data changed " + name)
        print(name, path.stat().st_size, flush=True)
    if not pins:
        PINS.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    download()
