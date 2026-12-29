"""Public research archives, cached outside source control. Only aggregate findings are exported."""

import json
from urllib.request import Request, urlopen

from lab.context_data import ROOT, digest

URLS = {
    "moz.csv": "https://huggingface.co/datasets/MOZNLP/MOZ-Smishing/resolve/1092f9d9a545b29ae6be030ee9713b615fc2d987/test.csv",
    "ukraine.zip": "https://zenodo.org/api/records/22850237/files/prozorro-20260919T214200Z-1-001.zip/content",
    "korea.csv": "https://raw.githubusercontent.com/gwiman/BAR-based-Hybrid-Deep-Learning-Framework-for-Bid-Rigging-Detection/main/data_bid_level.csv",
    "brazil.xlsx": "https://ndownloader.figshare.com/files/61185661",
    "offers.zip": "https://www.kaggle.com/api/v1/datasets/download/shivamb/real-or-fake-fake-jobposting-prediction?datasetVersionNumber=1",
    "sms.zip": "https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip",
}
BASE = ROOT / ".hellix/legitimacy"
PINS = ROOT / "docs/legitimacy-sources.json"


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
                Request(url, headers={"User-Agent": "CerberusResearch/0.12"}), timeout=65
            ) as src:
                data = src.read(26000001)
            if not 0 < len(data) <= 26000000:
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
