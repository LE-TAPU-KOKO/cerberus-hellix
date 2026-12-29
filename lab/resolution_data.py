"""Cache only pinned CSV snapshots. No message links or attachments are opened."""

import json
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen

from lab.context_data import ROOT, digest

BASE = ROOT / ".hellix/resolution-data"
PINS = ROOT / "docs/resolution-sources.json"
ORIGIN = "https://zenodo.org/api/records/8339691/files/"
MIRROR = "https://huggingface.co/datasets/kudzaiprichard/aura-phishing-email-corpus/resolve/539567cee21d03c83bd2fb1b142c18a80904eb72/"


def local(name):
    return BASE / (name + (".zip" if name == "YouTube" else ".csv"))


SIZES = {
    "YouTube": 163567,
    "TREC_07": 100246925,
    "Enron": 44837129,
    "TREC_06": 41922386,
    "Ling": 9337509,
    "SpamAssasin": 14879195,
    "CEAS_08": 67902056,
}


def verified(name):
    file = local(name)
    item = json.loads(PINS.read_text())[name]
    if file.stat().st_size != SIZES[name] or digest(file) != item["sha256"]:
        raise ValueError("Changed input snapshot")
    return file


def cache(name):
    path = local(name)
    url = (
        "https://archive.ics.uci.edu/static/public/380/youtube+spam+collection.zip"
        if name == "YouTube"
        else ORIGIN + path.name + "/content"
    )
    if not path.exists():
        tmp = path.with_suffix(".part")
        for candidate in (
            [url]
            if name == "YouTube"
            else [
                url,
                "https://zenodo.org/records/8339691/files/" + path.name + "?download=1",
                MIRROR + path.name,
            ]
        ):
            try:
                with (
                    urlopen(
                        Request(candidate, headers={"User-Agent": "CerberusResearch/0.18"}),
                        timeout=65,
                    ) as src,
                    tmp.open("wb") as f,
                ):
                    while chunk := src.read(524288):
                        if f.tell() + len(chunk) > SIZES[name]:
                            raise ValueError("Oversized file")
                        f.write(chunk)
                if tmp.stat().st_size != SIZES[name]:
                    raise ValueError("Incomplete file")
                if PINS.exists() and digest(tmp) != json.loads(PINS.read_text())[name]["sha256"]:
                    raise ValueError("Changed snapshot")
                tmp.replace(path)
                break
            except (OSError, ValueError) as e:
                print(name, str(e)[:120], flush=True)
    if path.stat().st_size != SIZES[name]:
        raise ValueError("Incomplete file")
    print(name, path.stat().st_size, flush=True)
    if PINS.exists():
        verified(name)
    return name, {"url": url, "bytes": path.stat().st_size, "sha256": digest(path)}


if __name__ == "__main__":
    BASE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        pins = dict(pool.map(cache, SIZES))
    if not PINS.exists():
        PINS.write_text(json.dumps(pins, indent=2) + "\n")
