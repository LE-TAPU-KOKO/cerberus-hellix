"""Repeat the matched stress experiment with independent synthetic streams."""

import json

from lab.domain_verify import ROOT, stress

if __name__ == "__main__":
    out = {}
    for seed in (805, 806, 807):
        out[seed] = {}
        for name in ("stable", "reversal"):
            data = stress(name, seed)["after"]
            out[seed][name] = data
            print(
                seed,
                name,
                [
                    (k, v["tp"], v["flags"] - v["tp"], v["undecided"])
                    for k, v in data.items()
                    if k != "requests"
                ],
                flush=True,
            )
    (ROOT / "docs/domain-repeat.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
