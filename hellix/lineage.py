"""Independent source corroboration and strictly time-ordered approval chains."""

from collections import Counter, defaultdict, deque
from itertools import groupby

from . import coordination as previous

ROLES = previous.WITNESSES
LIMIT = 4096


def components(trust, service):
    """Use the entire local roster including absent issuers to preserve transitive overlap."""
    pins = {name: p for name, (p, _) in trust.pins.items() if p.service == service}
    panel = {k: p for k, p in pins.items() if p.source == "Lineage"}
    if len(panel) != 5 or any(
        not p.roots or len(set(p.roots)) != len(p.roots) for p in panel.values()
    ):
        return {}

    def roots(pin):
        return {pin.domain, *pin.roots}

    reserved = set().union(*(roots(p) for p in pins.values() if p.source != "Lineage"))
    groups = {}
    for name, pin in sorted(panel.items()):
        shared = roots(pin)
        if shared & reserved:
            return {}
        members = {name}
        for other in list(groups):
            sources, people = groups[other]
            if shared & sources:
                shared.update(sources)
                members.update(people)
                del groups[other]
        groups[min(members)] = (shared, members)
    return {name: key for key, (_, members) in groups.items() for name in members}


def inspect(event, login, trust):
    claims = event.intent.business.evidence.lineage or ()
    roster = components(trust, event.service)
    panel = {
        "groups": len(set(roster.values())),
        "reports": [],
        "valid": 0,
        "clean": 0,
        "matches": 0,
        "conflicts": [],
        "adverse": {r: 0 for r in ROLES},
        "divided": False,
        "state": "verified",
    }
    if not claims:
        panel["state"] = "missing"
        return panel
    if not roster or len({c.issuer for c in claims}) != len(claims):
        panel["state"] = "invalid roster" if not roster else "repeated issuer"
        return panel
    by_group = defaultdict(list)
    conclusions = set()
    for c in sorted(claims, key=lambda c: c.issuer):
        status = previous.validate(event, c, login, trust)
        group = roster.get(c.issuer)
        if status == "verified":
            if trust.pins[c.issuer][0].lineage_suspended:
                status = "suspended locally"
            elif not group or sorted(c.roots) != sorted(trust.pins[c.issuer][0].roots):
                status = "unregistered origin"
            elif not login.at - previous.MONTH <= c.as_of < login.at:
                status = "outside history window"
        report = {"issuer": c.issuer, "group": group, "status": status}
        panel["reports"].append(report)
        if status != "verified":
            continue
        g = previous.control_graph(c)
        if g["state"] != "complete":
            report["status"] = g["state"]
            continue
        findings = {(tuple(x["pair"]), x["root"]) for x in g["conflicts"]}
        grades = {r: previous.grade(getattr(c, r)) for r in ROLES}
        clean = (
            not findings and not g["dependencies"] and all(v == "reliable" for v in grades.values())
        )
        report.update(
            roots=sorted(c.roots),
            as_of=c.as_of.isoformat(),
            grades=grades,
            map="conflict" if findings else "dependent" if g["dependencies"] else "clear",
        )
        by_group[group].append((frozenset(c.links), grades, findings, clean))
    conflicts = Counter()
    maps = Counter()
    for votes in by_group.values():
        links, grades, findings, clean = votes[0]
        if any(x != votes[0] for x in votes):
            panel["divided"] = True
            continue
        conclusions.add((links, tuple(grades.items())))
        panel["valid"] += 1
        conflicts.update(findings)
        if clean:
            panel["clean"] += 1
            maps[links] += 1
        for role in ROLES:
            panel["adverse"][role] += int(grades[role] == "adverse")
    panel["matches"] = max(maps.values(), default=0)
    panel["conflicts"] = [
        {"pair": list(pair), "root": root, "votes": n}
        for (pair, root), n in sorted(conflicts.items())
    ]
    panel["divided"] |= len(conclusions) > 1
    if panel["valid"] < 3:
        panel["state"] = "insufficient independent sources"
    return panel


def path(history, actor, payer, stamp, limit=LIMIT):
    """Breadth-first search for a simple earlier path. Never treat truncation as absence."""
    queue = deque([(actor, None, [actor], [])])
    while queue:
        node, last, people, steps = queue.popleft()
        for when, other, case in reversed(history.get(node, ())):
            if stamp - when > previous.MONTH or (last and when <= last):
                break
            limit -= 1
            if limit < 0:
                return None, True
            if when >= stamp or other in people:
                continue
            if other == payer:
                return {"actors": [*people, payer, actor], "cases": [*steps, case]}, False
            if len(steps) < 3:
                queue.append((other, when, [*people, other], [*steps, case]))
    return None, False


def decide(row, mode="full"):
    if mode == "baseline":
        return row["coordination"]["decision"], row["coordination"]["reason"]
    if mode not in ("maps", "full"):
        raise ValueError("Invalid policy")
    base = row["legitimacy"]
    if base["decision"] != "supported":
        return base["decision"], base["reason"]
    data = row["lineage"]
    panel = data["panel"]
    if any(x["votes"] >= 3 for x in panel["conflicts"]):
        return "review", "corroborated control conflict"
    if mode == "full":
        for chain in data["cycles"]:
            if panel["adverse"][chain["role"]] >= 3:
                return "review", "approval cycle with adverse history"
    if panel["state"] != "verified":
        return "undecided", panel["state"]
    if row["coordination"]["decision"] != "supported":
        return "undecided", "earlier checks unresolved or disputed"
    if mode == "full" and (data["cycles"] or data["truncated"]):
        return "undecided", "approval cycle" if data["cycles"] else "history search incomplete"
    if panel["divided"] or panel["matches"] < 3:
        return "undecided", "sources disagree or lack reliable coverage"
    return "supported", "independent sources agree"


def evaluate_rows(records, trust):
    lookup = {e.id: e for e in records}
    histories = defaultdict(lambda: defaultdict(list))
    for stamp, batch in groupby(previous.evaluate_rows(records, trust), key=lambda x: x[0].at):
        updates = []
        for e, row, receipt in batch:
            if "legitimacy" in row:
                data = {"cycles": [], "truncated": False, "panel": {"state": "not assessed"}}
                row["lineage"] = data
                if row["legitimacy"]["decision"] == "supported":
                    b = e.intent.business
                    history = histories[e.service, b.supplier]
                    data["panel"] = inspect(e, lookup[row["login"]], trust)
                    for role in ROLES:
                        actor = getattr(b.evidence, role).actor
                        trail, limited = path(history, actor, e.principal, stamp)
                        data["truncated"] |= limited
                        if trail:
                            data["cycles"].append({"role": role, **trail})
                        updates.append((history, e.principal, (stamp, actor, e.transaction)))
                decision, reason = decide(row)
                data.update(decision=decision, reason=reason)
            yield e, row, receipt
        for history, payer, edge in updates:
            history[payer].append(edge)


def annotate(records, cases, trust):
    if not any(e.intent for e in records):
        return
    views = {c["id"]: c for c in cases}
    for e, result, receipt in evaluate_rows(records, trust):
        views[e.transaction].setdefault("intent", []).append(
            {"id": e.id, **result, "receipt": receipt}
        )
