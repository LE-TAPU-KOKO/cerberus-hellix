"""Public research archives, cached outside source control. Only aggregate findings are exported."""

import json
from urllib.request import Request, urlopen

from lab.context_data import ROOT, digest

URLS = {
    "coalitions.zip": "https://data.mendeley.com/public-api/zip/x8jwmbcpgn/download/1",
    "relevance.zip": "https://tlk.s3.yandex.net/dataset/crowd-kit/relevance-2.zip",
}
BASE = ROOT / ".hellix/lineage"
PINS = ROOT / "docs/lineage-sources.json"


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
                Request(url, headers={"User-Agent": "CerberusResearch/0.14"}), timeout=180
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
