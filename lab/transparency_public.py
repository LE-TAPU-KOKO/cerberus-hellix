"""Offline interoperability checks on pinned public log material, no artifact verification."""

import base64
import hashlib
import json
from functools import lru_cache

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519

from lab.transparency_data import DOC, ROOT, SIG, TILES, releases, tile, verified

GO_KEY = "Ac4zctda0e5eza+HJyk9SxEdh+s3Ux18htTTAD8OuAn8"


def decode(s):
    return base64.b64decode(s, validate=True)


def leaf(data):
    return hashlib.sha256(b"\0" + data).digest()


def pair(left, right):
    return hashlib.sha256(b"\x01" + left + right).digest()


def inclusion(data, index, size, proof, root):
    if not 0 <= index < size <= 2**63 or any(len(h) != 32 for h in proof):
        return False
    node = leaf(data)
    end = size - 1
    for other in proof:
        if end == 0:
            return False
        if index % 2 or index == end:
            node = pair(other, node)
            while index and not index % 2:
                index //= 2
                end //= 2
        else:
            node = pair(node, other)
        index //= 2
        end //= 2
    return end == 0 and node == root


def checkpoint(lines, name, hint, key):
    if len(lines) != 5 or lines[3] or not lines[4].startswith("— " + name + " "):
        raise ValueError("Malformed checkpoint")
    signed = ("\n".join(lines[:3]) + "\n").encode()
    sig = decode(lines[4].split(" ")[-1])
    if sig[:4] != hint:
        raise ValueError("Unexpected signer")
    if isinstance(key, ec.EllipticCurvePublicKey):
        key.verify(sig[4:], signed, ec.ECDSA(hashes.SHA256()))
    else:
        key.verify(sig[4:], signed)
    return int(lines[1]), decode(lines[2])


def receipt(entry, log):
    if entry["logId"] != log["logId"]:
        raise ValueError("Wrong log")
    key = serialization.load_der_public_key(decode(log["publicKey"]["rawBytes"]))
    p = entry["inclusionProof"]
    lines = p["checkpoint"]["envelope"].splitlines()
    if not lines[0].startswith("rekor.sigstore.dev - "):
        raise ValueError("Wrong origin")
    size, root = checkpoint(lines, "rekor.sigstore.dev", decode(log["logId"]["keyId"])[:4], key)
    if int(p["treeSize"]) != size or decode(p["rootHash"]) != root:
        raise ValueError("Checkpoint mismatch")
    return (
        decode(entry["canonicalizedBody"]),
        int(p["logIndex"]),
        size,
        [decode(s) for s in p["hashes"]],
        root,
    )


def registries(manifest):
    log = json.loads(verified(SIG, manifest))["tlogs"][0]
    result = {}
    for site, name, url in releases():
        stats = result.setdefault(
            site,
            {
                "requested": 0,
                "absent": 0,
                "entries": 0,
                "verified": 0,
                "changed_rejected": 0,
                "short_rejected": 0,
            },
        )
        stats["requested"] += 1
        raw = verified(url, manifest)
        if raw is None:
            stats["absent"] += 1
            continue
        obj = json.loads(raw)
        if site == "pypi":
            entries = [
                e
                for b in obj["attestation_bundles"]
                for a in b["attestations"]
                for e in a["verification_material"]["transparency_entries"]
            ]
        else:
            entries = [
                e
                for a in obj["attestations"]
                for e in a["bundle"]["verificationMaterial"]["tlogEntries"]
            ]
        for entry in entries:
            stats["entries"] += 1
            try:
                data, i, n, proof, root = receipt(entry, log)
            except (InvalidSignature, ValueError, KeyError):
                continue
            if inclusion(data, i, n, proof, root):
                stats["verified"] += 1
                stats["changed_rejected"] += int(not inclusion(data + b" ", i, n, proof, root))
                stats["short_rejected"] += int(not inclusion(data, i, n, proof[:-1], root))
    return result


def go(manifest):
    lines = manifest["checkpoint"]
    if lines[0] != "go.sum database tree":
        raise ValueError("Wrong checkpoint type")
    key = ed25519.Ed25519PublicKey.from_public_bytes(decode(GO_KEY)[1:])
    size, root = checkpoint(lines, "sum.golang.org", bytes.fromhex("033de0ae"), key)

    @lru_cache(None)
    def read(level, index):
        width = min(256, size // 256**level - index * 256)
        raw = verified(tile(level, index, width), manifest)
        if len(raw) != width * 32:
            raise ValueError("Invalid tile size")
        return raw

    @lru_cache(None)
    def subtree(start, n):
        if n & (n - 1) == 0 and (n.bit_length() - 1) % 8 == 0:
            pos = start // n
            data = read((n.bit_length() - 1) // 8, pos // 256)
            offset = 32 * (pos % 256)
            return data[offset : offset + 32]
        m = 1 << ((n - 1).bit_length() - 1)
        return pair(subtree(start, m), subtree(start + m, n - m))

    stats = {
        "size": size,
        "tiles": len(TILES),
        "entries": 0,
        "verified": 0,
        "omissions": 0,
        "survivor_alerts": 0,
        "range_alerts": 0,
        "changed_rejected": 0,
        "short_rejected": 0,
    }
    for number in TILES:
        raw = verified(tile("data", number), manifest)
        records = [s + b"\n" for s in raw.removesuffix(b"\n").split(b"\n\n")]
        if len(records) != 256:
            raise ValueError("Incomplete data tile")
        # Use the fetched leaves within the data tile. Larger siblings come from hash tiles.
        offset = number * 256
        paths = branch_blocks(offset, size, subtree)
        level_nodes = [leaf(r) for r in records]
        proofs = [[] for _ in records]
        for level in range(8):
            for i in range(256):
                proofs[i].append(level_nodes[(i >> level) ^ 1])
            level_nodes = [
                pair(a, b) for a, b in zip(level_nodes[::2], level_nodes[1::2], strict=True)
            ]
        observed = {}
        for i, r in enumerate(records):
            proof = proofs[i] + paths
            observed[offset + i] = inclusion(r, offset + i, size, proof, root)
        stats["entries"] += len(records)
        stats["verified"] += sum(observed.values())
        if not all(observed.values()):
            continue
        proof = proofs[0] + paths
        stats["changed_rejected"] += int(
            not inclusion(records[0] + b" ", offset, size, proof, root)
        )
        stats["short_rejected"] += int(not inclusion(records[0], offset, size, proof[:-1], root))
        expected = set(range(offset, offset + 256))
        for lost in observed:
            delivered = observed.copy()
            del delivered[lost]
            stats["omissions"] += 1
            stats["survivor_alerts"] += int(not all(delivered.values()))
            stats["range_alerts"] += int(expected - delivered.keys() == {lost})
    return stats


def branch_blocks(offset, n, subtree, start=0):
    if n == 256 and start == offset:
        return []
    if n < 256:
        raise ValueError("Partial data tile")
    m = 1 << ((n - 1).bit_length() - 1)
    if offset < start + m:
        return branch_blocks(offset, m, subtree, start) + [subtree(start + m, n - m)]
    return branch_blocks(offset, n - m, subtree, start + m) + [subtree(start, m)]


if __name__ == "__main__":
    manifest = json.loads(DOC.read_text())
    report = registries(manifest)
    report["go"] = go(manifest)
    print(report)
    (ROOT / "docs/transparency-public.json").write_text(json.dumps(report, indent=2) + "\n")
