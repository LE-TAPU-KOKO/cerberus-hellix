"""Public research archives, cached outside source control. Only aggregate findings are exported."""

import json
from urllib.request import Request, urlopen

from lab.context_data import ROOT, digest

URLS = {
    "otc.csv.gz": "https://snap.stanford.edu/data/soc-sign-bitcoinotc.csv.gz",
    "alpha.csv.gz": "https://snap.stanford.edu/data/soc-sign-bitcoinalpha.csv.gz",
    "wiki.txt.gz": "https://snap.stanford.edu/data/wiki-RfA.txt.gz",
    "yelp.zip": "https://raw.githubusercontent.com/YingtongDou/CARE-GNN/master/data/YelpChi.zip",
    "amazon.zip": "https://raw.githubusercontent.com/YingtongDou/CARE-GNN/master/data/Amazon.zip",
}
BASE = ROOT / ".hellix/coordination"
PINS = ROOT / "docs/coordination-sources.json"


def verified(name):
    path = BASE / name
    pin = json.loads(PINS.read_text())[name]
    if pin != {"url": URLS[name], "bytes": path.stat().st_size, "sha256": digest(path)}:
        raise ValueError("Research snapshot changed")
    return path


def prepare():
    BASE.mkdir(exist_ok=True, parents=True)
    info = {}
    for name, url in URLS.items():
        path = BASE / name
        if not path.exists():
            with urlopen(
                Request(url, headers={"User-Agent": "CerberusResearch/0.13"}), timeout=180
            ) as src:
                data = src.read(55000001)
            if not 0 < len(data) <= 55000000:
                raise ValueError("Unexpected size")
            if PINS.exists():
                import hashlib

                if hashlib.sha256(data).hexdigest() != json.loads(PINS.read_text())[name]["sha256"]:
                    raise ValueError("Changed source")
            path.write_bytes(data)
        if PINS.exists():
            verified(name)
        info[name] = {"url": url, "bytes": path.stat().st_size, "sha256": digest(path)}
    if not PINS.exists():
        PINS.write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    prepare()
