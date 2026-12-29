from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from .shape import Shape

Identity = Annotated[str, Field(min_length=1, max_length=144, pattern=r"^[a-zA-Z0-9.:_@-]+$")]
Kind = Literal[
    "flow",
    "request",
    "response",
    "alert",
    "block",
    "action",
    "effect",
    "clear",
    "deny",
    "allow",
    "session",
]
SOURCES = {
    "flow": "Network",
    "request": "Network",
    "response": "Network",
    "alert": "Detection",
    "block": "Gateway",
    "action": "Application",
    "effect": "Audit",
    "clear": "Review",
    "deny": "Authorization",
    "allow": "Authorization",
    "session": "Continuity",
}


class Assertion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    issuer: Identity
    observed: AwareDatetime
    issued: AwareDatetime
    expires: AwareDatetime
    signature: str | None = Field(default=None, max_length=128)

    @field_validator("observed", "issued", "expires")
    @classmethod
    def normalize(cls, value):
        return value.astimezone(UTC)


class DirectoryAssertion(Assertion):
    created: AwareDatetime
    privileged: Annotated[bool, Field(strict=True)]
    factor: Literal["weak", "strong", "unknown"]

    @field_validator("created")
    @classmethod
    def normalize_created(cls, value):
        return value.astimezone(UTC)


class DeviceAssertion(Assertion):
    binding: Literal["match", "mismatch", "unknown"]
    managed: Annotated[bool, Field(strict=True)] | None = None
    compliant: Annotated[bool, Field(strict=True)] | None = None


class CheckAssertion(Assertion):
    method: Literal["possession", "inventory"]
    result: Literal["consistent", "conflict", "unavailable"]


Fingerprint = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class ProvenanceAssertion(Assertion):
    asset: Identity
    public_key: str = Field(min_length=44, max_length=44)
    challenge: Fingerprint
    proof: str = Field(min_length=88, max_length=88)
    appraisal: Literal["accepted", "failed", "unknown"]


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    at: AwareDatetime
    action: Literal["bind", "recover", "renew", "revoke"]


class EnrollmentAssertion(Assertion):
    asset: Identity
    fingerprint: Fingerprint
    complete: Annotated[bool, Field(strict=True)]
    history: tuple[Change, ...] = Field(max_length=64)


class Grant(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["assignment", "membership", "allocation"]
    subject: Identity
    target: Identity
    start: AwareDatetime
    end: AwareDatetime | None = None


class RelationshipAssertion(Assertion):
    asset: Identity
    fingerprint: Fingerprint
    complete: Annotated[bool, Field(strict=True)]
    edges: tuple[Grant, ...] = Field(max_length=64)


Quantity = Annotated[int, Field(strict=True, ge=1, le=9_007_199_254_740_991)]


class IntentData(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SessionRef(IntentData):
    login: Identity
    digest: Fingerprint


class SessionSignal(IntentData):
    session: SessionRef
    sequence: Quantity
    state: Literal["active", "revoked", "credential_changed", "device_changed", "unknown"]


class Target(IntentData):
    verb: Literal["pay", "export", "grant"]
    resource: Identity
    recipient: Identity
    purpose: Identity
    unit: Literal["INR-paise", "USD-cents", "EUR-cents", "rows", "permissions"]


class Terms(Target):
    quantity: Quantity


class Confirmation(Assertion):
    approval: Identity
    decision: Literal["confirmed", "declined", "unknown"]
    terms: Terms


class Permission(Assertion):
    policy: Identity
    decision: Literal["permit", "deny", "unknown"]
    target: Target
    maximum: Quantity
    session_limit: Quantity


class Mandate(Assertion):
    """Single-use instruction from a business system before this login."""

    service: Identity
    principal: Identity
    order: Identity
    revision: Quantity
    supplier: Identity
    terms: Terms


class MandateStatus(Assertion):
    digest: Fingerprint
    state: Literal["current", "withdrawn", "superseded", "consumed", "unknown"]


class Ownership(Assertion):
    account: Identity
    holder: Identity | None = None
    outcome: Literal["match", "no_match", "close", "unavailable", "closed"]


class Witness(Assertion):
    digest: Fingerprint
    roots: tuple[Identity, ...] = Field(min_length=1, max_length=12)
    actor: Identity


class Demand(Witness):
    requisition: Identity
    recorded: AwareDatetime
    supplier: Identity
    terms: Terms
    state: Literal["approved", "cancelled", "disputed", "unknown"]


class Standing(Witness):
    enrolled: AwareDatetime
    supplier: Identity
    state: Literal["active", "suspended", "closed", "unknown"]


class Callback(Witness):
    established: AwareDatetime
    channel: Identity
    result: Literal["confirmed", "denied", "unreachable", "unknown"]


class Communication(Assertion):
    digest: Fingerprint
    signals: tuple[
        Literal["urgency", "secrecy", "bypass", "payment_change", "authority", "reward"], ...
    ] = Field(max_length=6)


OrganizationId = Annotated[str, Field(pattern=r"^org\.[A-Za-z0-9_-]{1,100}$")]
Party = Literal["buyer", "supplier", "demand", "standing", "callback"]


class ControlEdge(IntentData):
    subject: Party | OrganizationId
    parent: OrganizationId
    kind: Literal["control", "provider"]


class OrganizationMap(Assertion):
    digest: Fingerprint
    complete: Annotated[bool, Field(strict=True)]
    links: tuple[ControlEdge, ...] = Field(max_length=64)


class AuditWindow(IntentData):
    cases: Annotated[int, Field(strict=True, ge=10, le=500)]
    errors: Annotated[int, Field(strict=True, ge=0, le=500)]
    recent_errors: Annotated[int, Field(strict=True, ge=0, le=10)]

    @model_validator(mode="after")
    def recent_subset(self):
        if not 0 <= self.errors - self.recent_errors <= self.cases - 10:
            raise ValueError("Latest ten must be a subset of adjudicated cases")
        return self


class Assurance(Assertion):
    digest: Fingerprint
    as_of: AwareDatetime
    demand: AuditWindow
    standing: AuditWindow
    callback: AuditWindow


class Lineage(OrganizationMap):
    roots: tuple[Identity, ...] = Field(min_length=1, max_length=12)
    as_of: AwareDatetime
    demand: AuditWindow
    standing: AuditWindow
    callback: AuditWindow


class Corroboration(IntentData):
    lineage: tuple[Lineage, ...] | None = Field(default=None, max_length=5)
    demand: Demand | None = None
    standing: Standing | None = None
    callback: Callback | None = None
    communication: Communication | None = None
    organization: OrganizationMap | None = None
    audits: tuple[Assurance, ...] | None = Field(default=None, max_length=3)


class BusinessIntent(IntentData):
    order: Identity
    supplier: Identity
    mandate: Mandate | None = None
    status: MandateStatus | None = None
    ownership: Ownership | None = None
    evidence: Corroboration | None = None


class ActionIntent(IntentData):
    session: SessionRef
    checkpoint: Identity
    requested: Terms
    consent: Confirmation | None = None
    permission: Permission | None = None
    business: BusinessIntent | None = None


class ExecutionReceipt(IntentData):
    authorization: Identity
    session: SessionRef
    executed: Terms


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: Identity
    at: AwareDatetime
    transaction: Identity
    service: Identity
    kind: Kind
    detail: str = Field(min_length=1, max_length=320)
    trace: Identity | None = None
    principal: Identity | None = None
    origin: Identity | None = None
    origin_group: Identity | None = None
    directory: DirectoryAssertion | None = None
    device: DeviceAssertion | None = None
    check: CheckAssertion | None = None
    provenance: ProvenanceAssertion | None = None
    enrollment: EnrollmentAssertion | None = None
    relationships: RelationshipAssertion | None = None
    signal: SessionSignal | None = None
    intent: ActionIntent | None = None
    receipt: ExecutionReceipt | None = None
    resource: Identity | None = None
    operation: Identity | None = None
    change_id: Identity | None = None
    shape: Shape | None = None
    issuer: Identity | None = None
    signature: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def envelope(self):
        if (
            (self.kind == "session") != (self.signal is not None)
            or self.intent is not None
            and (self.kind not in ("allow", "deny") or self.operation == "login")
            or self.receipt is not None
            and self.kind != "effect"
        ):
            raise ValueError("Action evidence must match its record kind")
        return self

    @field_validator("at")
    @classmethod
    def utc(cls, value: datetime):
        return value.astimezone(UTC)

    @property
    def source(self):
        return SOURCES[self.kind]

    def public(self):
        return {**self.model_dump(mode="json", exclude_none=True), "source": self.source}
