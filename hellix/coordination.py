"""Read-only organizational trust and reciprocal approvals. Never a finding of fraud."""

from collections import defaultdict
from datetime import timedelta
from graphlib import CycleError, TopologicalSorter
from itertools import combinations, groupby

from . import business, legitimacy
from .reliability import interval

WITNESSES = legitimacy.SOURCES
PARTIES = ("buyer", "supplier", *WITNESSES)
MODES = ("baseline", "ownership", "reciprocity", "full")
MONTH = timedelta(days=30)


def control_graph(claim):
    """Edges point to controlling entities. Infrastructure dependencies never imply ownership."""
    links = claim.links
    if len(set(links)) != len(links):
        return {"state": "duplicate link"}
    controls = defaultdict(set)
    providers = defaultdict(set)
    for edge in links:
        (controls if edge.kind == "control" else providers)[edge.subject].add(edge.parent)
    try:
        order = list(TopologicalSorter(controls).static_order())
    except CycleError:
        return {"state": "control cycle"}
    paths = defaultdict(dict)
    for node in order:
        for parent in sorted(controls[node]):
            paths[node][parent] = [node, parent]
            for root, trail in paths[parent].items():
                paths[node].setdefault(root, [node, *trail])
    conflicts = []
    dependencies = []
    services = {}
    for node in PARTIES:
        services[node] = set()
        for entity in (node, *paths[node]):
            for p in providers[entity]:
                services[node].update((p, *paths[p]))
    for a, b in combinations(PARTIES, 2):
        common = paths[a].keys() & paths[b].keys()
        if common:
            root = min(common, key=lambda k: (len(paths[a][k]) + len(paths[b][k]), k))
            finding = {
                "pair": [a, b],
                "root": root,
                "kind": "control",
                "paths": [paths[a][root], paths[b][root]],
            }
            (conflicts if "supplier" in (a, b) else dependencies).append(finding)
        elif (
            overlap := (services[a] & services[b])
            | (services[a] & paths[b].keys())
            | (services[b] & paths[a].keys())
        ):
            dependencies.append({"pair": [a, b], "root": min(overlap), "kind": "provider"})
    covered = all(paths[p] for p in PARTIES)
    return {
        "state": "complete" if covered and claim.complete else "partial",
        "links": [edge.model_dump() for edge in links],
        "conflicts": conflicts,
        "dependencies": dependencies,
    }


def grade(window):
    # A conservative sensitivity test for up to two miscoded historical outcomes.
    n = window.cases
    good = n - window.errors
    lower = interval(max(good - 2, 0), n)[0]
    upper = interval(min(good + 2, n), n)[1]
    if n < 40:
        return "thin"
    if upper < 0.8 or window.recent_errors >= 4:
        return "adverse"
    if lower >= 0.8 and window.recent_errors <= 1:
        return "reliable"
    return "uncertain"


def validate(e, claim, login, trust):
    status = business.current(e, claim, login, trust)
    if status == "verified" and claim.digest != business.mandate_digest(e.intent.business.mandate):
        return "wrong mandate"
    return status


def audit_panel(e, login, trust):
    panel = {
        issuer: pin
        for issuer, (pin, _) in trust.pins.items()
        if pin.service == e.service and pin.source == "Assurance"
    }
    statements = e.intent.business.evidence.audits or ()
    if not statements:
        return {"state": "missing", "votes": {}}
    if len(panel) != 3 or len({p.domain for p in panel.values()}) != 3:
        return {"state": "invalid panel", "votes": {}}
    if len({a.issuer for a in statements}) != len(statements):
        return {"state": "repeated auditor", "votes": {}}
    votes = {k: [] for k in WITNESSES}
    reports = []
    for a in statements:
        status = validate(e, a, login, trust)
        if status == "verified" and not login.at - MONTH <= a.as_of < login.at:
            status = "out of window"
        if status != "verified":
            reports.append({"issuer": a.issuer, "status": status})
            continue
        observations = {}
        for w in WITNESSES:
            window = getattr(a, w)
            vote = grade(window)
            votes[w].append(vote)
            observations[w] = {**window.model_dump(), "vote": vote}
        reports.append({"issuer": a.issuer, "status": status, "grades": observations})
    consensus = {
        w: next((k for k in ("reliable", "adverse") if v.count(k) >= 2), "uncertain")
        for w, v in votes.items()
    }
    state = (
        "adverse"
        if "adverse" in consensus.values()
        else "uncertain"
        if "uncertain" in consensus.values()
        else "reliable"
    )
    return {"state": state, "votes": votes, "consensus": consensus, "reports": reports}


def decide(base, signals, mode="full"):
    if mode not in MODES:
        raise ValueError("Unknown coordination screen")

    def verdict(d, r):
        return {
            "decision": d,
            "reason": r,
            "new_conflict": d == "review" and base["decision"] == "supported",
        }

    if mode == "baseline" or base["decision"] != "supported":
        return verdict(base["decision"], base["reason"])
    graph = signals["graph"]
    panel = signals["panel"]
    if graph.get("conflicts"):
        return verdict("review", "supplier control conflict")
    if mode in ("reciprocity", "full") and signals["reversals"]:
        if mode == "full" and any(
            panel.get("consensus", {}).get(x["role"]) == "adverse" for x in signals["reversals"]
        ):
            return verdict("review", "reciprocal approvals with adverse history")
        return verdict("undecided", "reciprocal approvals")
    if graph["state"] != "complete":
        return verdict("undecided", "organization " + graph["state"])
    if graph["dependencies"]:
        return verdict("undecided", "dependent evidence sources")
    if mode == "full" and panel["state"] != "reliable":
        return verdict("undecided", "audits " + panel["state"])
    return verdict("supported", "checks agree")


def evaluate_rows(records, trust):
    """Keep directed payer -> witness edges within a service, supplier and thirty-day window."""
    by_id = {e.id: e for e in records}
    edges = {}
    for stamp, batch in groupby(legitimacy.evaluate_rows(records, trust), key=lambda x: x[0].at):
        updates = {}
        for e, row, receipt in batch:
            base = row.get("legitimacy")
            if base is None:
                yield e, row, receipt
                continue
            signals = {
                "graph": {"state": "not assessed"},
                "panel": {"state": "not assessed", "votes": {}},
                "reversals": [],
            }
            if base["decision"] == "supported":
                login = by_id[row["login"]]
                b = e.intent.business
                evidence = b.evidence
                org = evidence.organization
                state = validate(e, org, login, trust)
                signals["graph"] = control_graph(org) if state == "verified" else {"state": state}
                signals["panel"] = audit_panel(e, login, trust)
                for name in WITNESSES:
                    actor = getattr(evidence, name).actor
                    prior = edges.get((e.service, b.supplier, actor, e.principal))
                    if prior and stamp - prior[0] <= MONTH:
                        signals["reversals"].append(
                            {
                                "role": name,
                                "actor": actor,
                                "prior": prior[1],
                                "prior_case": by_id[prior[1]].transaction,
                                "earlier_role": prior[2],
                            }
                        )
                    key = (e.service, b.supplier, e.principal, actor)
                    updates[key] = min((stamp, e.id, name), updates.get(key, (stamp, e.id, name)))
            signals.update(decide(base, signals))
            row["coordination"] = signals
            yield e, row, receipt
        edges.update(updates)


def annotate(records, cases, trust):
    if not any(e.intent for e in records):
        return
    views = {c["id"]: c for c in cases}
    for e, result, receipt in evaluate_rows(records, trust):
        views[e.transaction].setdefault("intent", []).append(
            {"id": e.id, **result, "receipt": receipt}
        )
