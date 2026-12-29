"""Pinned public business records. Never import them into the trust registry."""

import csv
import io
import json
import urllib.request
import zipfile
from xml.parsers import expat

from lab.context_data import KAGGLE, ROOT, digest

BASE = ROOT / ".hellix/intent"
PINS = ROOT / "docs/intent-sources.json"
SITES = {
    "employee": ("lucamassaron/amazon-employee-access-challenge", 1),
    "loanxes": ("jithendra07/bpi-challenge", 1),
    "procure": ("aaminaalzeri/bpi-challenge-2019", 1),
    "orders": ("olistbr/brazilian-ecommerce", 2),
}


def prepare():
    BASE.mkdir(exist_ok=True, parents=True)
    pins = json.loads(PINS.read_text()) if PINS.exists() else {}
    actual = {}
    for name, (slug, v) in SITES.items():
        path = BASE / (name + ".zip")
        url = KAGGLE + slug + "?datasetVersionNumber=" + str(v)
        if not path.exists():
            tmp = path.with_suffix(".partial")
            with urllib.request.urlopen(url, timeout=120) as src, tmp.open("wb") as dst:
                while b := src.read(1024**2):
                    dst.write(b)
                    if dst.tell() > 60_000_000:
                        raise ValueError("Unexpected input size")
            if pins and digest(tmp) != pins[name]["sha256"]:
                raise ValueError("Input changed")
            tmp.replace(path)
        actual[name] = {"url": url, "bytes": path.stat().st_size, "sha256": digest(path)}
        if pins and pins[name] != actual[name]:
            raise ValueError("Input changed")
    if not pins:
        PINS.write_text(json.dumps(actual, indent=2) + "\n")


def archive(name):
    path = BASE / (name + ".zip")
    if digest(path) != json.loads(PINS.read_text())[name]["sha256"]:
        raise ValueError("Input changed")
    return zipfile.ZipFile(path)


def table(z, k):
    if z.getinfo(k).file_size > 30_000_000:
        raise ValueError("Unexpected CSV")
    with z.open(k) as stream:
        yield from csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))


def traces(name):
    """Bounded streaming XML. Skip header attribute dictionaries and customer identifiers."""
    file = {"loanxes": "BPI Challenge 2017.xes", "procure": "BPI_Challenge_2019.xes"}[name]
    keys = {
        "concept:name",
        "time:timestamp",
        "RequestedAmount",
        "OfferedAmount",
        "OfferID",
        "EventID",
        "Item Category",
        "Company",
        "Cumulative net worth (EUR)",
    }
    out = []
    trace = None
    events = []
    current = None

    def start(tag, attrs):
        nonlocal trace, events, current
        if tag == "trace":
            trace = {}
            events = []
            current = trace
        elif tag == "event":
            current = {}
            events.append(current)
        elif current is not None and attrs.get("key") in keys:
            current[attrs["key"]] = attrs["value"]

    def end(tag):
        nonlocal current
        if tag == "event":
            current = trace
        if tag == "trace":
            out.append((trace, events))
            current = None

    def reject(*_):
        raise ValueError("XML declarations with DTDs are not supported")

    parser = expat.ParserCreate()
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.StartDoctypeDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    with archive(name) as z, z.open(file) as src:
        if z.getinfo(file).file_size > 780_000_000:
            raise ValueError("Unexpected archive size")
        while chunk := src.read(524288):
            parser.Parse(chunk, False)
            yield from out
            out.clear()
        parser.Parse(b"", True)
        yield from out


if __name__ == "__main__":
    prepare()
