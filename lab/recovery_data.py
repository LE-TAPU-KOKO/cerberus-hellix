"""Cache pinned public reconciliation inputs locally. Do not publish row data."""

import json
from urllib.request import Request, urlopen

from lab.context_data import ROOT, digest

BASE = ROOT / ".hellix/recovery-data"
PINS = ROOT / "docs/recovery-sources.json"
HF = "https://huggingface.co/datasets/moteml/match-payment-bench/resolve/cb5dd5b28bef0dd93d2651b36f9651042798582c/"
CITIES = ("baton-rouge", "urbana")
URLS = {"oth22.zip": "https://www.fec.gov/files/bulk-downloads/2022/oth22.zip"}
for city in CITIES:
    for name in ("payments", "payments_bank", "open_invoices", "answer_key"):
        URLS[f"{city}-{name}.csv"] = HF + city + "/" + name + ".csv"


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
                    Request(url, headers={"User-Agent": "CerberusResearch/0.16"}), timeout=120
                ) as src,
                temp.open("wb") as f,
            ):
                while chunk := src.read(1024 * 1024):
                    if f.tell() + len(chunk) > 200_000_000:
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
