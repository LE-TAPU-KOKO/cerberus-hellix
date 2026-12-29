"""Public invoice attribution and aggregate reconciliation of independent committee filings."""

import csv
import hashlib
import json
import re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from functools import lru_cache
from itertools import combinations
from math import comb
from zipfile import ZipFile

from lab.recovery_data import CITIES, ROOT, verified

CAP = 100_000


def cents(text):
    value = Decimal(text) * 100
    if value != int(value):
        raise ValueError("Fractional cent")
    return int(value)


def rows(city, table):
    with verified(city + "-" + table + ".csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def unique_set(pool, total, limit):
    """Payee and invoice IDs are identifiers for output, never ranking features."""
    if sum(comb(len(pool), n) for n in range(1, limit + 1)) > CAP:
        return None
    answer = None
    for n in range(1, limit + 1):
        for group in combinations(pool, n):
            if sum(v[0] for v in group) != total:
                continue
            if answer is not None:
                return None
            answer = (group[0][1], tuple(sorted(v[2] for v in group)))
    return answer


def predict(bank, register, invoices, removed=None):
    vendor = defaultdict(list)
    by_amount = defaultdict(list)
    for i in invoices:
        v = (cents(i["amount"]), i["vendor"], i["invoice_id"], i["invoice_date"])
        vendor[v[1]].append(v)
        by_amount[v[0]].append(v)
    output = {}
    for row in bank:
        key = row["payment_id"]
        amount = -cents(row["amount"])

        def eligible(pool, day, key=key):
            return [v for v in pool if v[3] <= day and (not removed or removed[key] != v[1:3])]

        blind = unique_set(eligible(by_amount[amount], row["date"]), amount, 1)
        payment = register[key]
        if amount != cents(payment["amount"]):
            raise ValueError("Register amount differs")
        pool = eligible(vendor[payment["payee"]], payment["date"])
        single = unique_set(pool, amount, 1)
        bundle = unique_set(pool, amount, 5)
        output[key] = {
            "amount": blind,
            "single": single,
            "always": bundle,
            "gated": blind or bundle,
        }
    return output


def municipal(city):
    register = {r["payment_id"]: r for r in rows(city, "payments")}
    bank = rows(city, "payments_bank")
    invoices = rows(city, "open_invoices")
    predicted = predict(bank, register, invoices)
    first = set()
    vendors = set()
    for key, r in sorted(register.items(), key=lambda x: (x[1]["date"], x[0])):
        if r["payee"] not in vendors:
            first.add(key)
            vendors.add(r["payee"])
    labels = {
        r["payment_id"]: (r["vendor"], tuple(sorted(r["invoice_ids"].split(";"))))
        for r in rows(city, "answer_key")
    }
    if (
        labels.keys() != register.keys()
        or predicted.keys() != labels.keys()
        or len(labels) != len(bank)
    ):
        raise ValueError("Window mismatch")
    degraded = predict(bank, register, invoices, {k: (v[0], v[1][0]) for k, v in labels.items()})
    result = {}
    for name, pred, selected in (
        ("all", predicted, register),
        ("first", predicted, first),
        ("loss", degraded, register),
    ):
        result[name] = {}
        for method in ("amount", "single", "always", "gated"):
            right = sum(pred[k][method] == labels[k] for k in selected)
            decided = sum(pred[k][method] is not None for k in selected)
            reads = (
                0
                if method == "amount"
                else sum(pred[k]["amount"] is None for k in selected)
                if method == "gated"
                else len(selected)
            )
            result[name][method] = {
                "n": len(selected),
                "reads": reads,
                "correct": right,
                "wrong": decided - right,
                "deferred": len(selected) - decided,
            }
    return result


@lru_cache(2048)
def day(s):
    return date(int(s[4:]), int(s[:2]), int(s[2:4])).toordinal()


def reports():
    outgoing = defaultdict(list)
    incoming = defaultdict(list)
    cid = re.compile(rb"C[0-9]{8}")
    with ZipFile(verified("oth22.zip")) as z:
        if z.getinfo("itoth.txt").file_size > 1_100_000_000:
            raise ValueError("Unexpected archive size")
        with z.open("itoth.txt") as f:
            for row in f:
                r = row.rstrip(b"\r\n").split(b"|")
                if len(r) != 21 or r[5] not in (b"24K", b"18K") or r[18].strip() or r[0] == r[15]:
                    continue
                if (
                    not (cid.fullmatch(r[0]) and cid.fullmatch(r[15]))
                    or len(r[13]) != 8
                    or r[13][4:] not in (b"2021", b"2022")
                ):
                    continue
                try:
                    when = day(r[13])
                    amount = int(r[14])
                except ValueError:
                    continue
                if amount <= 0:
                    continue
                if r[5] == b"24K":
                    outgoing[(r[0], r[15], amount)].append((when, r[20]))
                else:
                    incoming[(r[15], r[0], amount)].append((when, r[20]))
    return outgoing, incoming


def nearby(times, t):
    return range(bisect_left(times, t - 14), bisect_right(times, t + 14))


def reconcile(outgoing, incoming):
    result = Counter()
    pairs = []
    for key in outgoing.keys() | incoming.keys():
        a = sorted(outgoing.get(key, ()))
        b = sorted(incoming.get(key, ()))
        days_a = [v[0] for v in a]
        days_b = [v[0] for v in b]
        result["outgoing"] += len(a)
        result["incoming"] += len(b)
        result["no_outgoing"] += sum(not nearby(days_a, t) for t in days_b)
        for t, uid in a:
            pool = nearby(days_b, t)
            if not pool:
                result["no_incoming"] += 1
            elif len(pool) == 1 and len(nearby(days_a, days_b[pool.start])) == 1:
                pairs.append((uid, b[pool.start][1]))
            else:
                result["ambiguous"] += 1
    return result, pairs


def filings():
    out, inc = reports()
    stats, pairs = reconcile(out, inc)
    gold = {b: a for a, b in pairs}
    if len(gold) != len(pairs) or len(set(gold.values())) != len(gold):
        raise ValueError("Repeated matched filing")
    omitted = set(sorted(gold.values(), key=lambda k: hashlib.sha256(k).digest())[::5])
    delivered = {k: [v for v in group if v[1] not in omitted] for k, group in out.items()}
    visible, _ = reconcile(delivered, inc)
    # Query the retained original by the incoming key/date alone. No withheld ID is a search input.
    recovered = {}
    for k, group in inc.items():
        present = sorted(t for t, _ in delivered.get(k, ()))
        original = sorted(out.get(k, ()))
        dates = [t for t, _ in original]
        reverse = sorted(t for t, _ in group)
        for t, uid in group:
            if nearby(present, t):
                continue
            candidates = nearby(dates, t)
            if len(candidates) == 1 and len(nearby(reverse, dates[candidates.start])) == 1:
                recovered[uid] = original[candidates.start][1]
    return {
        **stats,
        "matched": len(pairs),
        "withheld": len(omitted),
        "leads": visible["no_outgoing"],
        "recovered": len(recovered),
        "wrong": sum(a != gold.get(b) or a not in omitted for b, a in recovered.items()),
    }


if __name__ == "__main__":
    results = {city: municipal(city) for city in CITIES}
    results["filings"] = filings()
    print(results)
    (ROOT / "docs/recovery-public.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n"
    )
