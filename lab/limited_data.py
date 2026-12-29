"""Fetch only pinned flow tables. Never execute archive contents."""

import io
import json
from urllib.request import urlopen
from zipfile import ZipFile

from lab.context_data import ROOT, digest

DATA = ROOT / ".hellix/limited"
PINS = json.loads((ROOT / "docs/limited-sources.json").read_text())


def verified(name):
    pin = PINS[name]
    file = DATA / (name + ".parquet")
    if file.stat().st_size != pin["bytes"] or digest(file) != pin["sha256"]:
        raise ValueError("Unexpected flow table")
    return file


def cache(name):
    DATA.mkdir(parents=True, exist_ok=True)
    pin = PINS[name]
    file = DATA / (name + ".parquet")
    if not file.exists():
        with urlopen(pin["url"], timeout=120) as src, ZipFile(io.BytesIO(src.read(85000000))) as z:
            if z.getinfo(pin["file"]).file_size != pin["bytes"]:
                raise ValueError("Unexpected member size")
            raw = z.read(pin["file"])
            from hashlib import sha256

            if sha256(raw).hexdigest() != pin["sha256"]:
                raise ValueError("Unexpected hash")
            with file.open("xb") as out:
                out.write(raw)
    print(verified(name).name)


if __name__ == "__main__":
    for key in PINS:
        cache(key)
