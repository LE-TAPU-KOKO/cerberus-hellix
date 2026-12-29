"""Bounded downloads of public research archives. Never execute dataset contents."""

import hashlib
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".hellix/inductive"
PINS = ROOT / "docs/inductive-sources.json"
MB = 2**20
SITES = {
    "enterprise.zip": "https://www.kaggle.com/api/v1/datasets/download/codewithdaniel1/synthetic-enterprise-auth-logs?datasetVersionNumber=2",
    "linux.zip": "https://www.kaggle.com/api/v1/datasets/download/lnorbaci/linux-auth-log-anomalies?datasetVersionNumber=4",
    "ssh.tgz": "https://zenodo.org/api/records/8196385/files/SSH.tar.gz/content",
    "wikipedia.prefix": "https://snap.stanford.edu/jodie/wikipedia.csv",
    "reddit.prefix": "https://snap.stanford.edu/jodie/reddit.csv",
}


def download_part(name, start):
    end = start + MB - 1
    path = BASE / f"{name}-{start}"
    if path.exists() and path.stat().st_size == MB:
        return path
    for attempt in range(4):
        try:
            req = urllib.request.Request(SITES[name], headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=50) as response:
                if not response.getheader("Content-Range", "").startswith(f"bytes {start}-{end}/"):
                    raise ValueError("Unrecognized range")
                content = response.read(MB + 1)
            if len(content) != MB:
                raise ValueError("Short read")
            path.write_bytes(content)
            return path
        except (OSError, ValueError):
            if attempt == 3:
                raise
            time.sleep(2 + attempt)


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def prepare():
    BASE.mkdir(parents=True, exist_ok=True)
    pinned = json.loads(PINS.read_text()) if PINS.exists() else {}
    result = {}
    for name, url in SITES.items():
        path = BASE / name
        if not path.exists():
            tmp = path.with_suffix(".partial")
            if name.endswith(".prefix"):
                with ThreadPoolExecutor(max_workers=6) as pool, tmp.open("wb") as out:
                    for part in pool.map(
                        lambda pos, site=name: download_part(site, pos), range(0, 128 * MB, MB)
                    ):
                        out.write(part.read_bytes())
            else:
                with urllib.request.urlopen(url, timeout=100) as r, tmp.open("wb") as out:
                    while data := r.read(MB):
                        if out.tell() > 80 * MB:
                            raise ValueError("Unexpected file size")
                        out.write(data)
            if pinned and checksum(tmp) != pinned[name]["sha256"]:
                raise ValueError("Changed source " + name)
            tmp.replace(path)
        result[name] = {"sha256": checksum(path), "size": path.stat().st_size, "url": url}
        if pinned and result[name] != pinned[name]:
            raise ValueError("Data mismatch " + name)
        print(name, result[name]["size"], flush=True)
    if not pinned:
        PINS.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    prepare()
