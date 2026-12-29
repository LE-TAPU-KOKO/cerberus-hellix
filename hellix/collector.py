"""Producer-side helpers. Signing keys stay on the originating collector."""

import base64
from collections.abc import Callable

from .schema import Event
from .trust import message


def attest(record: Event, issuer: str, sign: Callable[[bytes], bytes]) -> Event:
    """Bind an already adjudicated native observation to a collector via its signing callback."""
    if record.issuer or record.signature:
        raise ValueError("Expected an unsigned original record")
    envelope = Event.model_validate({**record.model_dump(), "issuer": issuer})
    signed = sign(message(envelope))
    if len(signed) != 64:
        raise ValueError("Expected an Ed25519 signature")
    return envelope.model_copy(update={"signature": base64.b64encode(signed).decode("ascii")})


def sign_context(login: Event, assertion, sign: Callable[[bytes], bytes]):
    """Run on the directory or device collector before the authorization record is signed."""
    from .context import claim_message

    if assertion.signature or login.issuer or login.signature:
        raise ValueError("Expected an unsigned assertion and request")
    raw = sign(claim_message(login, assertion))
    if len(raw) != 64:
        raise ValueError("Expected an Ed25519 signature")
    return assertion.model_copy(update={"signature": base64.b64encode(raw).decode("ascii")})


def device_proof(login: Event, asset: str, challenge: str, sign: Callable[[bytes], bytes]) -> str:
    """Device-side callback. The authority must issue and consume a one-use challenge."""
    import re

    from .contact import proof_message

    if login.signature or login.issuer or not re.fullmatch("[a-f0-9]{64}", challenge):
        raise ValueError("Expected an unsigned request and a 32-byte hex challenge")
    raw = sign(proof_message(login, asset, challenge))
    if len(raw) != 64:
        raise ValueError("Expected an Ed25519 device signature")
    return base64.b64encode(raw).decode("ascii")


def sign_action(event: Event, claim, sign: Callable[[bytes], bytes]):
    """Sign only this authority's own typed statement for one action."""
    from .intent import claim_bytes

    if event.issuer or event.signature or claim.signature:
        raise ValueError("Sign claims before the outer authorization")
    raw = sign(claim_bytes(event, claim))
    if len(raw) != 64:
        raise ValueError("Expected Ed25519 signature")
    return claim.model_copy(update={"signature": base64.b64encode(raw).decode("ascii")})


def sign_mandate(mandate, sign: Callable[[bytes], bytes]):
    """Sign on the independent business system before a login exists."""
    from .business import mandate_bytes

    if mandate.signature:
        raise ValueError("Expected unsigned mandate")
    raw = sign(mandate_bytes(mandate))
    if len(raw) != 64:
        raise ValueError("Expected Ed25519 signature")
    return mandate.model_copy(update={"signature": base64.b64encode(raw).decode("ascii")})
