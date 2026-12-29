"""External policy and transaction diagnostics. No signed authority or compromise labels."""

import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder

from lab.context_eval import metrics
from lab.intent_data import ROOT, archive, table, traces


def cents(text):
    v = Decimal(text) * 100
    if not v.is_finite() or v != v.to_integral_value():
        raise ValueError("Unexpected money precision")
    return int(v)


def bucket(manager):
    return int.from_bytes(hashlib.sha256(manager.encode()).digest(), "big") % 5


def employee():
    with archive("employee") as z:
        rows = list(table(z, "train.csv"))
    y = np.array([{"0": 1, "1": 0}[r["ACTION"]] for r in rows])
    g = np.array([bucket(r["MGR_ID"]) for r in rows])
    fit, cal, test = g < 3, g == 3, g == 4
    sites = [{r["MGR_ID"] for r, yes in zip(rows, m, strict=True) if yes} for m in (fit, cal, test)]
    if any(a & b for i, a in enumerate(sites) for b in sites[:i]):
        raise ValueError("Manager overlap")
    known = {r["RESOURCE"] for r, yes in zip(rows, ~test, strict=True) if yes}
    cold = test & np.array([r["RESOURCE"] not in known for r in rows])
    result = {"managers": [len(s) for s in sites], "rows": [int(s.sum()) for s in (fit, cal, test)]}
    for method in ("prior", "role", "resource"):
        if method == "prior":
            score = np.full(len(rows), y[fit].mean())
        else:
            fields = [k for k in rows[0] if k.startswith("ROLE_")]
            if method == "resource":
                fields.append("RESOURCE")
            x = np.array([[r[k] for k in fields] for r in rows])
            encoder = OneHotEncoder(handle_unknown="ignore").fit(x[fit])
            m = LogisticRegression(max_iter=1000, tol=1e-7, random_state=10).fit(
                encoder.transform(x[fit]), y[fit]
            )
            score = m.predict_proba(encoder.transform(x))[:, 1]
        cutoff = float(np.quantile(score[cal & (y == 0)], 0.99, method="higher"))
        result[method] = {
            "cutoff": cutoff,
            **{
                k: metrics(y[q], score[q], score[q] > cutoff)
                for k, q in (("held", test), ("cold", cold))
            },
        }
    return result


def at(e):
    return datetime.fromisoformat(e["time:timestamp"])


def loans():
    counts = Counter()
    for t, events in traces("loanxes"):
        counts["applications"] += 1
        for row in events:
            if row["concept:name"] != "O_Accepted":
                continue
            counts["accepted"] += 1
            earlier = [e for e in events if at(e) < at(row)]
            created = [e for e in earlier if e["concept:name"] == "O_Create Offer"]
            removed = {
                e.get("OfferID")
                for e in earlier
                if e["concept:name"] in ("O_Cancelled", "O_Refused")
            }
            matched = [
                e
                for e in created
                if e.get("EventID") == row.get("OfferID") and e.get("EventID") not in removed
            ]
            if len(matched) != 1:
                counts["unresolved"] += 1
                continue
            offer = matched[0]
            counts["matched"] += 1
            counts["multiple"] += int(len(created) > 1)
            latest = max(map(at, created))
            counts["latest_wrong"] += int(at(offer) != latest)
            counts["latest_tied"] += int(sum(at(e) == latest for e in created) > 1)
            counts["different_amount"] += int(
                cents(offer["OfferedAmount"]) != cents(t["RequestedAmount"])
            )
    return dict(counts)


CREATED = "Create Purchase Order Item"
GOODS = "Record Goods Receipt"
INVOICE = "Record Invoice Receipt"
CLEAR = "Clear Invoice"
CHANGES = {
    "Change Quantity",
    "Change Price",
    "Delete Purchase Order Item",
    "Cancel Goods Receipt",
    "Cancel Invoice Receipt",
}


def classify(events):
    if not any(e["concept:name"] == CLEAR for e in events):
        return "no_clearance"
    when = min(at(e) for e in events if e["concept:name"] == CLEAR)
    earlier = defaultdict(list)
    for e in events:
        if at(e) > when:
            continue
        kind = e["concept:name"]
        if at(e) == when and kind in CHANGES | {CREATED, GOODS, INVOICE}:
            return "ambiguous"
        earlier[kind].append(e)
    if (
        len(earlier[CLEAR]) != 1
        or CHANGES.intersection(earlier)
        or any(len(earlier[k]) > 1 for k in (CREATED, GOODS, INVOICE))
    ):
        return "ambiguous"
    if any(not earlier[k] for k in (CREATED, GOODS, INVOICE)):
        return "missing"
    values = [earlier[k][0].get("Cumulative net worth (EUR)") for k in (CREATED, GOODS, INVOICE)]
    if None in values:
        return "missing"
    return "match" if len(set(map(cents, values))) == 1 else "value_change"


def procurement():
    counts = Counter()
    companies = defaultdict(Counter)
    for t, events in traces("procure"):
        counts["items"] += 1
        if not t["Item Category"].lower().startswith("3-way"):
            continue
        result = classify(events)
        counts["eligible"] += 1
        counts[result] += 1
        companies[t["Company"]][result] += 1
    return {
        **counts,
        "companies": len(companies),
        "site_counts": sorted(companies.values(), key=lambda c: -c.total()),
    }


def commerce():
    with archive("orders") as z:
        people = {
            r["customer_id"]: r["customer_unique_id"]
            for r in table(z, "olist_customers_dataset.csv")
        }
        prices = Counter()
        payments = defaultdict(dict)
        for r in table(z, "olist_order_items_dataset.csv"):
            prices[r["order_id"]] += cents(r["price"]) + cents(r["freight_value"])
        for r in table(z, "olist_order_payments_dataset.csv"):
            pay = payments[r["order_id"]]
            idx = int(r["payment_sequential"])
            if idx in pay:
                raise ValueError("Duplicate payment")
            pay[idx] = cents(r["payment_value"])
        orders = [
            (r["order_purchase_timestamp"], people[r["customer_id"]], r["order_id"])
            for r in table(z, "olist_orders_dataset.csv")
        ]
    first = {}
    out = {"all": Counter(), "first": Counter()}
    for stamp, user, oid in sorted(orders):
        first.setdefault(user, stamp)
        for k in ("all", "first") if first[user] == stamp else ("all",):
            a = out[k]
            a["orders"] += 1
            if oid not in prices or not payments[oid]:
                a["missing"] += 1
                continue
            pay = payments[oid]
            prefix = "split" if len(pay) > 1 else "single"
            a[prefix] += 1
            a[prefix + "_changed"] += int(prices[oid] != sum(pay.values()))
            a["first_payment_changed"] += int(prices[oid] != pay[min(pay)])
            a["all_payments_changed"] += int(prices[oid] != sum(pay.values()))
    return out


if __name__ == "__main__":
    result = {}
    for f in (employee, loans, procurement, commerce):
        result[f.__name__] = f()
        print(
            f.__name__,
            {k: v for k, v in result[f.__name__].items() if k != "site_counts"},
            flush=True,
        )
    (ROOT / "docs/intent-public.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
