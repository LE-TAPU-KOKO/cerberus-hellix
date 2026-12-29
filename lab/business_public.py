"""Check public recipient linkage without treating a name as proof of ownership."""

import csv
import json
import unicodedata
from collections import Counter, defaultdict

from lab.business_data import BASE, PINS, SOURCES
from lab.context_data import ROOT, digest


def normal(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def rows(site, part):
    key = site + "-" + part
    path = BASE / (key + ".csv")
    if digest(path) != json.loads(PINS.read_text())[key]["sha256"]:
        raise ValueError("Snapshot changed")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        data = csv.reader(stream)
        next(data)
        yield from data


def compare(prior, payments):
    refs = defaultdict(set)
    ids = defaultdict(set)
    for key, name in prior:
        if key.strip() and normal(name):
            refs[key.strip()].add(name)
            ids[normal(name)].add(key.strip())
    counts = Counter(
        dict.fromkeys(("missing", "ambiguous", "literal", "formatting", "different"), 0)
    )
    for key, name in payments:
        names = refs.get(key.strip(), set())
        canon = {normal(n) for n in names}
        if not names or not normal(name):
            state = "missing"
        elif len(canon) > 1:
            state = "ambiguous"
        elif name in names:
            state = "literal"
        elif normal(name) in canon:
            state = "formatting"
        else:
            state = "different"
        counts[state] += 1
    return {
        "pairs": counts.total(),
        "prior_keys": len(refs),
        "names_on_multiple_keys": sum(len(v) > 1 for v in ids.values()),
        **counts,
    }


if __name__ == "__main__":
    result = {s: compare(rows(s, "contracts"), rows(s, "payments")) for s in SOURCES}
    print(result)
    (ROOT / "docs/business-public.json").write_text(json.dumps(result, indent=2) + "\n")
