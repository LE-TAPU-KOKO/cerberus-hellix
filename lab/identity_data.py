"""Pinned public research corpora. Fetch bounded ranges, never follow references in records."""

import hashlib
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".hellix/identity"
HF = "https://huggingface.co/datasets/"
LANL = HF + "Taqui/lanl-cyber-datasets/resolve/26b44e74f7ee7fd76acd37c1bef97064a423c977/lanl-2015/"
TARGETS = {
    "cert": (
        HF
        + "jinmang2/cert_insider_threat/resolve/010e4562bb025ea15ea73c7a1f9231037b237ad2/r4.2/logon.csv",
        58514706,
    ),
    "rba": (
        HF
        + "ersindemirel94/rba-dataset/resolve/933d3a43ceba49f4e16bdb1ec5a8482667312391/rba-dataset.csv",
        9052907531,
    ),
    "lanl": (LANL + "auth.txt", 31666995200),
    "truth": (LANL + "redteam.txt.gz", 4846),
}
MB = 2**20


def part(site, start, stop):
    url, total = TARGETS[site]
    expected = f"bytes {start}-{stop - 1}/{total}"
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{stop - 1}"})
            with urllib.request.urlopen(req, timeout=85) as res:
                if res.getheader("Content-Range") != expected:
                    raise ValueError("Unexpected range " + str(res.getheader("Content-Range")))
                result = res.read(stop - start + 1)
                if len(result) != stop - start:
                    raise ValueError("Incomplete range")
                return result
        except (OSError, ValueError):
            if attempt == 4:
                raise
            time.sleep(1 + attempt * 2)


def locate(t):
    lo, hi = 0, TARGETS["lanl"][1] - 4096
    while hi - lo > MB:
        pos = (lo + hi) // 2
        stamp = int(part("lanl", pos, pos + 4096).splitlines()[1].split(b",")[0])
        if stamp < t:
            lo = pos
        else:
            hi = pos
    return lo, hi + 4096


def fetch(site, start, stop):
    folder = BASE / site
    folder.mkdir(parents=True, exist_ok=True)

    def block(a):
        b = min(a + 8 * MB, stop)
        dest = folder / f"{a:012d}-{b:012d}.bin"
        if not dest.exists() or dest.stat().st_size != b - a:
            raw = part(site, a, b)
            dest.write_bytes(raw)
        return dest

    with ThreadPoolExecutor(max_workers=4) as pool:
        files = list(pool.map(block, range(start, stop, 8 * MB)))
    sig = hashlib.sha256()
    for path in files:
        sig.update(path.read_bytes())
    info = {"start": start, "stop": stop, "sha256": sig.hexdigest(), "url": TARGETS[site][0]}
    print(site, info, flush=True)
    return info


if __name__ == "__main__":
    path = ROOT / "docs/identity-sources.json"
    if path.exists():
        for name, record in json.loads(path.read_text()).items():
            if fetch(name, record["start"], record["stop"]) != record:
                raise ValueError("Source mismatch " + name)
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            start, end = list(pool.map(locate, [8 * 86400, 9 * 86400]))
        ranges = {
            "cert": (0, TARGETS["cert"][1]),
            "truth": (0, 4846),
            "rba": (0, 640 * MB),
            "lanl": (start[0], end[1]),
        }
        print(ranges, flush=True)
        result = {name: fetch(name, *limits) for name, limits in ranges.items()}
        path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
