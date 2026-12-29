"""Exploratory APP scam rate persistence. Groups and units follow the PSR's 2023 volume tables."""

import json
import re
from html import unescape
from statistics import mean, median
from urllib.request import Request, urlopen

from lab.context_data import ROOT

URL = "https://www.psr.org.uk/information-for-consumers/app-fraud-performance-data/app-fraud-performance-data-2023-tables/"


def rates(rows):
    paired = [(x, y) for x, y in rows if x is not None]
    reference = median(x for x, _ in paired)
    return {
        "reported": len(rows),
        "paired": len(paired),
        "new": len(rows) - len(paired),
        "prior_median": reference,
        "carry_error": mean(abs(x - y) for x, y in paired),
        "median_error": mean(abs(reference - y) for _, y in paired),
    }


def read():
    with urlopen(Request(URL, headers={"User-Agent": "CerberusResearch/0.11"}), timeout=40) as f:
        page = f.read(2000000).decode()
    tables = re.findall("<table.*?</table>", page, re.DOTALL)
    results = {}
    for key, table in zip(("Non-directed", "Directed"), tables[-2:], strict=True):
        rows = [
            " ".join(unescape(re.sub("<[^>]+>", " ", r)).split())
            for r in re.findall("<tr.*?</tr>", table, re.DOTALL)
        ]
        if rows[:2] != [
            key + " Loss per million transactions",
            "Receiving Payment Service Provider 2022 2023",
        ]:
            raise ValueError("Check report version and units")
        values = []
        for row in rows[2:]:
            _, a, b = row.replace(",", "").rsplit(" ", 2)
            values.append((None if a == "-" else int(a), int(b)))
        results[key] = {"pairs": values, **rates(values)}
    return {"url": URL, "groups": results}


if __name__ == "__main__":
    data = read()
    print(data["groups"])
    path = ROOT / "docs/business-psr.json"
    raw = json.dumps(data, indent=2) + "\n"
    if path.exists() and path.read_text() != raw:
        raise ValueError("Published rates changed")
    path.write_text(raw)
