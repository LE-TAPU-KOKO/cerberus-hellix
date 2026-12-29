"""Pin paired public procurement and payment snapshots. Only aggregate results leave the cache."""

import csv
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from urllib.request import urlopen

from lab.context_data import ROOT, digest

BASE = ROOT / ".hellix/business"
PINS = ROOT / "docs/business-sources.json"
SOURCES = {
    "chicago": (
        "data.cityofchicago.org",
        ("rsxa-ify5", "purchase_order_contract_number", "approval_date", "vendor_name"),
        ("s4vu-giwb", "contract_number", "check_date", "vendor_name"),
    ),
    "baton": (
        "data.brla.gov",
        ("2ung-w7t4", "source_document", "input_date", "vendor_name_1"),
        ("7qhq-wwsg", "source_document", "check_date", "vendor_name"),
    ),
    "cook": (
        "datacatalog.cookcountyil.gov",
        ("qh8j-6k63", "vendor_number", "start_date", "vendor_name"),
        ("4h27-5s9x", "vendor_number", "check_date", "vendor_name"),
    ),
}


def fetch(name):
    site, kind = name.split("-")
    host, contracts, payments = SOURCES[site]
    before = kind == "contracts"
    code, key, date, vendor = contracts if before else payments
    start, end = ("2018", "2024") if before else ("2024", "2025")
    cond = f"{date} >= '{start}-01-01' and {date} < '{end}-01-01'"
    if site == "chicago" and not before:
        cond = "check_date = '2024'"
    fields = f"{key},{vendor}"
    query = {
        "$select": fields,
        "$where": f"{cond} and {key} is not null and {vendor} is not null",
        "$group": fields,
        "$order": fields,
        "$limit": 200000,
    }
    url = f"https://{host}/resource/{code}.csv?" + urlencode(query)
    file = BASE / (name + ".csv")
    if not file.exists():
        for i in range(3):
            try:
                with urlopen(url, timeout=70) as src:
                    data = src.read(20_000_001)
                break
            except OSError:
                if i == 2:
                    raise
                time.sleep(2)
        if not 0 < len(data) <= 20_000_000:
            raise ValueError("Unexpected size")
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig")))
        if next(reader) != [key, vendor] or not 0 < sum(1 for _ in reader) < 200000:
            raise ValueError("Unexpected table shape")
        file.write_bytes(data)
    info = {"url": url, "bytes": file.stat().st_size, "sha256": digest(file)}
    if PINS.exists() and json.loads(PINS.read_text())[name] != info:
        raise ValueError(
            "Snapshot changed. Preserve the previous cache and run a new study separately."
        )
    return name, info


if __name__ == "__main__":
    BASE.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(3) as pool:
        pins = dict(
            pool.map(
                fetch, [site + "-" + part for site in SOURCES for part in ("contracts", "payments")]
            )
        )
    if not PINS.exists():
        PINS.write_text(json.dumps(pins, indent=2) + "\n")
    print({name: r["bytes"] for name, r in pins.items()})
