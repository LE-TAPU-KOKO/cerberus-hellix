"""Fetch public receipt metadata and hash tiles only. Never download or execute packages."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from lab.context_data import ROOT

PYPI = """pip 25.1.1
setuptools 80.9.0
wheel 0.45.1
packaging 25.0
twine 6.1.0
build 1.2.2.post1
pytest 8.4.1
pydantic 2.11.7
fastapi 0.115.12
httpx 0.28.1
starlette 0.47.1
rich 14.0.0
click 8.2.1
requests 2.32.4
urllib3 2.5.0
certifi 2025.6.15
idna 3.10
flask 3.1.1
jinja2 3.1.6
attrs 25.3.0"""
NPM = """typescript 5.8.3
eslint 9.29.0
prettier 3.5.3
vue 3.5.17
svelte 5.34.3
react 19.1.0
rollup 4.44.0
webpack 5.99.9
vitest 3.2.4
axios 1.10.0
zod 3.25.67
express 5.1.0
chalk 5.4.1
debug 4.4.1
postcss 8.5.6
tailwindcss 4.1.10
pnpm 10.12.1
npm 11.4.2
lodash 4.17.21
commander 14.0.0"""
TILES = (10000, 30000, 60000, 90000, 120000, 150000, 180000, 210000)
BASE = ROOT / ".hellix/transparency"
DOC = ROOT / "docs/transparency-sources.json"
GO = "https://sum.golang.org/"
SIG = "https://raw.githubusercontent.com/sigstore/root-signing/main/targets/trusted_root.json"


def releases():
    for site, values in (("pypi", PYPI), ("npm", NPM)):
        for line in values.splitlines():
            name, v = line.split()
            url = (
                f"https://pypi.org/integrity/{name}/{v}/{name}-{v}.tar.gz/provenance"
                if site == "pypi"
                else f"https://registry.npmjs.org/-/npm/v1/attestations/{name}@{v}"
            )
            yield site, name, url


def tile(level, index, width=256):
    parts = []
    while index >= 1000:
        parts.insert(0, f"{index % 1000:03}")
        index //= 1000
    parts.insert(0, f"{index:03}")
    path = "/".join(["x" + v for v in parts[:-1]] + [parts[-1]])
    return GO + f"tile/8/{level}/" + path + ("" if width == 256 else f".p/{width}")


def cache(url):
    return BASE / hashlib.sha256(url.encode()).hexdigest()


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": "CerberusResearch/0.15"}), timeout=30) as r:
        raw = r.read(2_000_001)
    if not raw or len(raw) > 2_000_000:
        raise ValueError("Invalid receipt size")
    return raw


def prepare():
    BASE.mkdir(parents=True, exist_ok=True)
    prior = json.loads(DOC.read_text()) if DOC.exists() else {}
    if prior:
        head = prior["checkpoint"]
    else:
        page = fetch(GO + "lookup/golang.org/x/text@v0.22.0")
        head = page.split(b"\n\n", 1)[1].decode().splitlines()[:5]
    size = int(head[1])
    paths = {SIG}
    for i in TILES:
        paths.add(tile("data", i))
        for level in range(1, 4):
            full = size // 256**level
            index = i // 256**level
            paths.add(tile(level, index, min(256, full - index * 256)))
    for level in range(4):
        n = size // 256**level
        if n % 256:
            paths.add(tile(level, n // 256, n % 256))
    optional = {u for _, _, u in releases()}

    def one(url):
        existing = prior["sources"][url] if prior else None
        if existing == "404":
            return url, "404"
        path = cache(url)
        try:
            raw = path.read_bytes() if path.exists() else fetch(url)
        except HTTPError as e:
            if not prior and url in optional and e.code == 404:
                return url, "404"
            raise
        digest = hashlib.sha256(raw).hexdigest()
        if prior and digest != existing:
            raise ValueError(f"Snapshot changed for {url}")
        if not path.exists():
            path.write_bytes(raw)
        return url, digest

    with ThreadPoolExecutor(4) as pool:
        sources = dict(pool.map(one, sorted(paths | optional)))
    if not prior:
        DOC.write_text(json.dumps({"checkpoint": head, "sources": sources}, indent=2) + "\n")
    print(
        len(sources), "sources including", list(sources.values()).count("404"), "absent endpoints"
    )


def verified(url, manifest):
    expected = manifest["sources"][url]
    if expected == "404":
        return None
    raw = cache(url).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Snapshot changed")
    return raw


if __name__ == "__main__":
    prepare()
