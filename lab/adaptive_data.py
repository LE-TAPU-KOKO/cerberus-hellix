"""Cache pinned public reconciliation inputs locally. Do not publish row data."""

import json
from urllib.request import Request, urlopen

from lab.context_data import ROOT, digest

BASE = ROOT / ".hellix/adaptive-data"
PINS = ROOT / "docs/adaptive-sources.json"
GH = "https://raw.githubusercontent.com/"
UCI = "https://archive.ics.uci.edu/static/public/"
BIRDS = GH + "welinder/cubam/fe5ba700f1adbb489c69af311558d64370d73d36/demo/bluebirds/"
SPAM = (
    GH
    + "ipeirotis/Get-Another-Label/9fe6c56a7a157dba1a12018f696bad56806125b7/data/HITspam-UsingCrowdflower/"
)
URLS = {
    "holdout.zip": UCI + "379/website+phishing.zip",
    "web.zip": UCI + "327/phishing+websites.zip",
    "phi.zip": UCI + "967/phiusiil+phishing+url+dataset.zip",
    "birds.yaml": BIRDS + "labels.yaml",
    "truth.yaml": BIRDS + "gt.yaml",
    "workers.txt": SPAM + "labels.txt",
    "gold.txt": SPAM + "gold.txt",
}


def verified(name):
    p = BASE / name
    entry = json.loads(PINS.read_text())[name]
    if entry != {"url": URLS[name], "bytes": p.stat().st_size, "sha256": digest(p)}:
        raise ValueError("Changed public snapshot")
    return p


def prepare():
    BASE.mkdir(parents=True, exist_ok=True)
    pins = {}
    for name, url in URLS.items():
        dest = BASE / name
        if not dest.exists():
            temp = dest.with_suffix(".part")
            with (
                urlopen(
                    Request(url, headers={"User-Agent": "CerberusResearch/0.17"}), timeout=120
                ) as src,
                temp.open("wb") as f,
            ):
                while chunk := src.read(1024 * 1024):
                    if f.tell() + len(chunk) > 25_000_000:
                        raise ValueError("Unexpected input size")
                    f.write(chunk)
                if (
                    src.headers.get("Content-Length")
                    and int(src.headers["Content-Length"]) != f.tell()
                ):
                    raise ValueError("Incomplete input")
            if PINS.exists() and digest(temp) != json.loads(PINS.read_text())[name]["sha256"]:
                raise ValueError("Snapshot changed")
            temp.replace(dest)
        if PINS.exists():
            verified(name)
        pins[name] = {"url": url, "bytes": dest.stat().st_size, "sha256": digest(dest)}
        print(name, dest.stat().st_size, flush=True)
    if not PINS.exists():
        PINS.write_text(json.dumps(pins, indent=2) + "\n")


if __name__ == "__main__":
    prepare()
