"""Fresh login publications. Read only archived CSV, without executing third-party code."""

import argparse
import csv
import gzip
import io
import json
import urllib.request

from lab.context_data import ROOT, digest

BASE = ROOT / ".hellix/domain"
PINS = ROOT / "docs/domain-sources.json"
SOURCES = {
    "risk": "Drakeion2532/identity-risk-engine/386c6ee4bff694f0b25177fc184949a422c5bf00/data/identity_events.csv.gz",
    "ato": "Addin2nd/ato-risk-scoring/19ff27a064856f263129ef39b0bb655d6dd9d5b5/data/login_events.csv.gz",
    "intrux": "IshikaBanga26/IntruX/d35fcc3931935af91bf268c02ac6af0e2cba088a/data/login_events.csv",
}


def fetch():
    BASE.mkdir(exist_ok=True, parents=True)
    pins = json.loads(PINS.read_text()) if PINS.exists() else {}
    result = {}
    for source, path in SOURCES.items():
        url = "https://raw.githubusercontent.com/" + path
        file = BASE / source
        if not file.exists():
            with urllib.request.urlopen(url, timeout=80) as stream:
                data = stream.read(12_000_001)
                if len(data) > 12_000_000:
                    raise ValueError("Unexpected archive size")
            file.write_bytes(data)
        result[source] = {"url": url, "bytes": file.stat().st_size, "sha256": digest(file)}
        if pins and result[source] != pins[source]:
            raise ValueError("Source mismatch")
        print(source, file.stat().st_size)
    if not pins:
        PINS.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


def raw(source):
    file = BASE / source
    if digest(file) != json.loads(PINS.read_text())[source]["sha256"]:
        raise ValueError("Source mismatch")
    op = gzip.open if SOURCES[source].endswith(".gz") else open
    with op(file, "rb") as stream:
        data = stream.read(125_000_001)
    if len(data) > 125_000_000:
        raise ValueError("Too much uncompressed data")
    yield from csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))


def development():
    """Retrieve only the four pre-existing archives needed before fitting.
    The fifth source, sessions, is fetched and checked by cold_context.data.
    """
    import hashlib

    from lab import inductive_data, select_data

    for module, names in [
        (inductive_data, ("enterprise.zip",)),
        (select_data, ("anom.csv", "finn.csv", "brady.csv")),
    ]:
        pins = json.loads(module.PINS.read_text())
        module.BASE.mkdir(exist_ok=True, parents=True)
        for name in names:
            path = module.BASE / name
            if not path.exists():
                with urllib.request.urlopen(pins[name]["url"], timeout=90) as f:
                    data = f.read(12_000_001)
                if hashlib.sha256(data).hexdigest() != pins[name]["sha256"]:
                    raise ValueError("Development archive mismatch")
                path.write_bytes(data)
            if digest(path) != pins[name]["sha256"]:
                raise ValueError("Development archive mismatch")
            print(name, path.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--development", action="store_true")
    args = parser.parse_args()
    development() if args.development else fetch()
