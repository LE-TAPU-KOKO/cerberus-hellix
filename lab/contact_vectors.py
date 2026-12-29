"""Check published WebAuthn examples as data. No fixture provisions a trusted collector."""

import ast
import hashlib
import json
import urllib.request

from cryptography.exceptions import UnsupportedAlgorithm
from fido2.attestation import Attestation, verify_x509_chain
from fido2.attestation.base import InvalidAttestation
from fido2.webauthn import AuthenticatorData

from lab.contact_data import BASE, ROOT

URL = "https://raw.githubusercontent.com/Yubico/python-fido2/5a743ad9d3fe749cbe5db16a7a40ee773283af76/tests/test_attestation.py"
PIN = "72476e9243075c29bee4a99fb9bf3b92634cefb78dd5ce6486aa5c9b1b2bb98e"
CASES = {
    "test_fido_u2f_attestation": "fido-u2f",
    "test_packed_attestation": "packed",
    "test_apple_attestation": "apple",
    "test_tpm_windows_hello_attestation": "tpm",
}


def literal(node):
    if isinstance(node, ast.Dict):
        return {literal(k): literal(v) for k, v in zip(node.keys, node.values, strict=True)}
    if isinstance(node, ast.List):
        return [literal(v) for v in node.elts]
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "replace"
        and [literal(v) for v in node.args] == ["\n", ""]
    ):
        return literal(node.func.value).replace("\n", "")
    if isinstance(node, ast.Call) and len(node.args) == 1 and not node.keywords:
        name = ast.unparse(node.func)
        if name == "bytes.fromhex":
            return bytes.fromhex(literal(node.args[0]))
        if name == "AuthenticatorData":
            return AuthenticatorData(literal(node.args[0]))
    return ast.literal_eval(node)


def test_case(fmt, data):
    verifier = Attestation.for_type(fmt)()
    stmt, auth, h = data["statement"], data["auth_data"], data["client_param"]
    try:
        result = verifier.verify(stmt, auth, h)
        if len(result.trust_path) > 1:
            verify_x509_chain(result.trust_path)
    except UnsupportedAlgorithm:
        return {"verified": False, "reason": "unsupported legacy algorithm"}
    try:
        verifier.verify(stmt, auth, hashlib.sha256(h).digest())
    except InvalidAttestation:
        return {
            "verified": True,
            "altered_hash_rejected": True,
            "certificate_count": len(result.trust_path),
            "type": result.attestation_type.name,
        }
    raise ValueError("Changed client hash accepted")


def run():
    BASE.mkdir(exist_ok=True, parents=True)
    path = BASE / "webauthn-fixtures.txt"
    if not path.exists():
        with urllib.request.urlopen(URL, timeout=45) as src:
            path.write_bytes(src.read(100000))
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Changed attestation fixtures")
    out = {}
    for node in ast.walk(ast.parse(raw)):
        if isinstance(node, ast.FunctionDef) and node.name in CASES:
            args = {}
            for assignment in node.body:
                if isinstance(assignment, ast.Assign) and isinstance(
                    assignment.targets[0], ast.Name
                ):
                    key = assignment.targets[0].id
                    if key in ("auth_data", "statement", "client_param"):
                        args.setdefault(key, literal(assignment.value))
            fmt = CASES[node.name]
            out[fmt] = test_case(fmt, args)
    if set(out) != set(CASES.values()):
        raise ValueError("Missing fixture")
    return out


if __name__ == "__main__":
    results = run()
    print(results)
    (ROOT / "docs/contact-vectors.json").write_text(json.dumps(results, indent=2) + "\n")
