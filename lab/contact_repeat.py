"""Reliability of synthetic metrics across pre-set replication seeds."""

import json

from lab.contact_signed import ROOT, SITES, evaluate, simulate

if __name__ == "__main__":
    out = {}
    for site in SITES:
        out[site] = []
        for replicate in (1, 2, 3):
            events, trust, labels = simulate(site, replicate=replicate)
            res = evaluate(events, trust, labels)["first"]
            out[site].append({k: res[k] for k in ("full", "oracle", "behavior")})
        print(
            site,
            [
                (round(r["full"]["recall"], 4), round(r["full"]["background_per_100k"], 2))
                for r in out[site]
            ],
            flush=True,
        )
    (ROOT / "docs/contact-repeat.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n"
    )
