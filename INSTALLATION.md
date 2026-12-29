# Cerberus Hellix workstation guide

For the private Windows x64 review kit, extract the full ZIP first. Open `Hellix-0.25` and double-click `Range.cmd` for the guided tour. Use `Install.cmd` for a verified per-user copy. The [presentation guide](docs/review.md) covers first launch, offline operation, prerequisites, build steps, backup and removal.

## Development setup

Use a current Python 3.12 environment, uv and Node 22.12 or newer. Run [the quick start](README.md#run-studio) in the repository root. The app binds to IPv4 loopback. Keep it local to one trusted user. It lacks authentication and multi-user isolation. The browser calls the same origin, the API serves the compiled Studio, and no external LLM or hosted telemetry is required. After setup you can launch offline with `.venv\Scripts\python.exe -m uvicorn hellix.api:app --host 127.0.0.1 --port 8731 --no-access-log` on Windows.

For source development, start the API then run `npm --prefix studio run dev`. Rebuild after editing the UI. Restart the API after the first build or a Python change. The [historical setup](docs/legacy/INSTALLATION.md) applies only to AEGIS-Ω.

## Hellix Range

After the [quick start](README.md#run-studio), double-click [Range.cmd](Range.cmd) on Windows or run `.venv\Scripts\python -m hellix.launch --range`. The launcher opens the matching running workstation or starts one on loopback. Stop any active capture before closing an older server. Use [Range](http://127.0.0.1:8731/?v=0.24#range) or [the guided tour](http://127.0.0.1:8731/?v=0.24#range/bank/tour). No packet driver, Docker, hosted model or API key is needed. The server, compiled UI, bench fixtures and local dependencies must be present. See [the offline walkthrough](docs/range.md) for replay checks, privacy and troubleshooting.

## Hellix Protect

Open [Protect](http://127.0.0.1:8731/?v=0.24) for live monitoring or [Studio](http://127.0.0.1:8731/#studio) for imported files. Once the dependencies and Studio build are present, double-click [Protect.cmd](Protect.cmd) on Windows. It opens a running 0.24 server or starts one on loopback. Keep the server window open. The launcher never installs software or begins monitoring.

On a Windows computer with an authorized Npcap installation the settings screen lists supported active network adapters. TCP connections mode uses psutil and can work without a packet driver. Confirm the selected sensor before starting. The session runs until you stop, discard or reach the selected duration even if you close the tab. Up to 25 sessions and 25 separate Range exercises are retained in local unencrypted SQLite. For demonstrations without collecting any device activity, choose **Try a demo**.

See [the Protect guide](docs/protect.md) for coverage, risk checks, recovery, assistant routing, evidence and the reproducible walkthrough.

## Prepare a file

Use a single sensor export or up to 32 native files sharing one environment and transaction namespace. Import one UTF-8 JSON object per line, up to 5 MiB and 10,000 observations after expansion. The server rejects the entire batch on an unsupported record. Split large datasets by complete transactions. Filter mixed sensor logs to supported record types before import. Identifiers are case sensitive. Never combine exports with overlapping namespaces.

- **Native Hellix** uses the [sample file](bench/demo.jsonl) and [schema](hellix/schema.py). Supply a unique id, a timezone-aware at timestamp, a transaction ID, a service identifier, a kind and short detail. A matching trace is required for corroboration. Source categories derive from kind. Do not include a separate source field. The API accepts these observation kinds.

| Kind | Meaning |
| --- | --- |
| flow | Protect summary for one peer, transport and remote port. No application request or authorization is implied. |
| request / response | Network observations. An HTTP status alone cannot establish impact. |
| alert | Detector reports a suspected attempt. Filter irrelevant informational alerts upstream. |
| block | The enforcing gateway explicitly records blocking this transaction. |
| action | The application recorded the action under investigation. |
| effect | The audit authority reports the committed change. |
| deny / allow | The authorization authority records its decision for the operation. |
| clear | An analyst explicitly cleared the transaction. |

Follow the [signed collector guide](docs/verification.md) for issuer, signature, principal, resource, operation and change_id. Signed authorization, application and audit evidence is required to confirm impact. Never treat the sample registry as operational trust.

- **Zeek HTTP JSON** needs ts, uid, trans_depth and id.resp_h or host. Request and optional status share a log timestamp.
- **Suricata EVE HTTP or alert JSON** needs timestamp, flow_id, tx_id, dest_ip and the corresponding http or alert object. Use one sensor and consistent server address direction. An alert needs signature. An EVE alert alone does not prove enforcement. These adapters synthesize line references and strip URL query strings and fragments. They optionally retain numeric query summaries. String content and summaries can still be sensitive.

### Local PCAP conversion

Install TShark separately and use a trusted local capture. This CLI does not accept network clients. Run packet dissectors without elevated privileges in an isolated environment. Use a fresh output path.

```powershell
New-Item -Type Directory -Force .hellix | Out-Null
uv run --locked python -m hellix.capture "path/to/input.pcap" ".hellix/observations.jsonl"
```

Import the resulting file in Studio. The converter supports visible IPv4 HTTP/1 fields with one message per frame. It names transactions by capture digest prefix, TCP stream and request frame. Unmatched responses stand alone. Multiple messages per frame fail closed. It cannot recover encrypted content, reconstruct missing packets or classify payloads. It excludes message bodies, query strings and fragments. Host addresses and paths may be sensitive. Delete derived files according to your retention policy.

## Local API

- GET /api/demo returns the synthetic input as text.
- POST /api/investigate with Content-Type application/x-ndjson returns a policy version, input SHA-256 and cases with evidence IDs.
- POST /api/investigate?lab=true accepts the same body and returns source-removal comparisons. These measure sensitivity on that file.

- POST /api/investigate?agent=true&budget=7 accepts one visible case. Use sample=true only for exact subsets of the built-in fixture.

Ordinary imports remain ephemeral. The live and memory endpoints below persist data. Case export contains the visible normalized events, citations, original file digest and replay selection. It is a report, not a raw evidence backup. Store exports privately. Keep originals available for provenance checks. A file digest establishes byte identity only.

## Live feeds and investigation memory

Run Studio first. Start a separate terminal in the repository. Choose a new stream name for each sensor and transaction namespace. Point to an authorized append-only JSON Lines export. Use one of the following examples with an actual local file.

```powershell
.venv\Scripts\python -m hellix.forward edge .\http.jsonl --follow
.venv\Scripts\python -m hellix.forward ids .\eve.jsonl --follow
.venv\Scripts\python -m hellix.forward audit .\events.jsonl --follow
```

The forwarder reads from the beginning. Omit --follow to stop at EOF. Following waits for a newline before consuming a partial record. Stop with Ctrl+C. Stop and restart on file rotation or truncation. Zeek and EVE records use stable content-derived IDs. Identical sensor rows collapse within a stream. Native IDs and signatures are preserved. Other EVE event types are skipped by the CLI. Invalid supported rows stop the CLI. Earlier committed batches remain. Resolve the input problem and rerun the same file to retry. The forwarder retries transport errors up to three times.

In **Workspace**, open a feed. The UI polls every three seconds and keeps the current investigation stable until you refresh. Pausing the list leaves ingestion running. Scope each feed to a maximum of 10,000 normalized observations and 5 MiB, whichever comes first. A full feed rejects the next oversized batch without replacing history. Pause the sender, export and rotate at transaction boundaries. No automatic deletion. Exporting a stream produces normalized JSON Lines.

Under **Investigator**, select budget and required sources. Choose **Save investigation**, add an optional note and choose a review status. Saving runs the investigator again on the selected evidence with those settings. A planner may choose a different read order. Incomplete reports keep their withheld status. Reopening recalculates the case with current keys and restores the investigator settings. The case policy and investigator are separate. The investigator may withhold a conclusion even if the underlying case policy has a verdict. Snapshot export includes the original investigation, note, status and normalized evidence. The notes are analyst context and cannot supply proof or change model weights.

The database is .hellix/workstation.sqlite3. Protect the directory and exports with OS permissions. Data is unencrypted at the application layer. Service identifiers, event details, paths, numerical summaries and notes may be sensitive. Redact native detail fields before ingestion. Any local process with access to the loopback server may read, write or delete data. Do not proxy or expose it. Delete streams and saved snapshots independently through Workspace. Deletion is logical and does not erase previously downloaded copies or guarantee forensic removal. No cloud sync or background capture.

| Endpoint | Contract |
| --- | --- |
| POST /api/live/{stream} | application/x-ndjson. Alphanumeric, dash or underscore name of 1–48 characters. Up to 32 feeds. Atomic deduplication by ID, 409 on conflicting content or storage limit. |
| GET /api/live and GET /api/live/{stream} | List streams or fetch normalized raw text with revision. Live feeds always use local trust. |
| DELETE /api/live/{stream}?revision=N | Reject if a newer batch has arrived. |
| POST /api/memory | JSON with raw JSON Lines string, sample boolean, status Open, Reviewed or Escalated, note of up to 1,200 characters and optional budget and require_chain. One transaction, up to 250 events. Maximum 1,000 snapshots. |
| GET /api/memory and GET /api/memory/{id} | List searchable review metadata or retrieve one snapshot. |
| DELETE /api/memory/{id} | Remove one snapshot. |

## Signed identity history

Choose **Import evidence → Identity sample** to load a separate 18-event synthetic dataset. It uses demo keys only and cannot be combined with the original payments sample under demo trust. In SESSION-118, expand the prior denials, select I-117, and follow the signed account and origin fields. The Services panel reports graph coverage. You can search principal, origin and resource values from Evidence.

For actual data, see the [signed collector guide](docs/verification.md). Use a native authorization record with kind allow or deny, operation login, a stable pseudonymous principal and an optional origin identifying the originating device or network endpoint. Use only one identity namespace per service. Sign the complete record including origin. Adding, changing or removing a signed field invalidates its signature. Keep clocks synchronized. Only verified records with both principal and origin contribute to login sequences. Ordinary HTTP records cannot supply identity proof.

The graph uses just the active snapshot. Same-second records cannot establish a prior link. Signed principal, origin and resource values are compared within service over a 24-hour lookback. Skip ties and show at most 12 earlier links per case. Each allowance can cite up to five prior distinct denials on that origin if at least three occurred in the preceding five minutes. The graph is a review aid. The primary impact policy remains unchanged. Shared devices, proxies and reused identifiers can associate unrelated people. Removing sources during replay and reopening single-case memory restrict history to the visible case. Full stream export preserves multi-case context.

GRU and transition scores require a matching local bundle under .hellix/models/behavior-v1. Train it with the [behavior study commands](docs/behavior.md#reproduce-locally). If absent or corrupt, signature checks and direct history continue to work. The graph and frozen models recompute from the loaded records. The exploratory hourly models run in the offline lab only.

## Troubleshooting

If the root route returns 404, build Studio and restart the server. If a JSONL row fails, check its timezone, identifier format, length, uniqueness, required fields and sensor type. An empty converter result means no supported application records were available. This carries no implication of safety.

## Cold-start replay

Open **Research lab → Cold start** to inspect the bundled experiments. For scores on local evidence, follow the [training steps](docs/inductive.md#reproduction) and restart the server. The optional signed field `origin_group` on a login can describe a coarse, stable category such as a device class. Omit it for missing information. A shared category carries statistical context only. It cannot prove shared device ownership or link principals. Use the same category definition throughout a service. Avoid secrets and personally identifying attributes.

Each service starts from an empty graph on every replay. Only earlier signed login observations in the selected snapshot contribute to a prediction. Feed truncation or replay filters can cause a known account to appear new. Changes to the adaptive head stay in memory for that replay. No score can change the evidence verdict.

## Verified login context

Open **Research lab → Verified context → Replay signed login** to inspect the isolated demo. The synthetic sample needs no local keys. The new signed context terms work without model weights. For the graph term and research benchmark install the [0.5 graph](docs/inductive.md#reproduction) and restart Studio. See the [collector requirements and offline evaluation](docs/context.md#collector-contract) before importing native signed logins. Public dataset fields are unverified proxies. No external dataset download or training is required to view the bundled reports.

## Selective verification

Open **Research lab → Selective verification** to inspect bundled results. **Replay verification** replaces the current view with four signed examples. The first-login uncertainty estimate uses the bundled synthetic calibration card. No network provider or API key is needed. The 0.6 context scores remain available.

For independently signed replies see the [fourth collector contract](docs/selective.md#fourth-collector). This preview replays supplied evidence and cannot issue authentication prompts. The [reproduction guide](docs/selective.md#reproduction) covers optional offline research dependencies, held-out organization processing, the signed evaluator and data requirements.

## Domain transfer and verifier audits

Open **Research lab → Domain shift**. The bundled [study](docs/domain.md) runs without training or external data. The model scores signed logins by service, with no history beyond the current replay. The optional signed `origin_group` acts as a coarse place and `origin` as a device proxy. A score is uncalibrated. The joint model failed the release criteria. It cannot authorize, block or change a case verdict.

**Independent local testing.** Use the research dependency group. Keep records, adjudications and keys under the local operator's control. Use one new service per evaluation, with at most 10,000 signed login events per file, each with a unique ID, principal and origin. The [collector contract](docs/selective.md#fourth-collector) applies. Supply a JSON object mapping every event ID to an independent integer outcome, such as `{"login-01":0,"login-02":1}`. Include unselected logins and unresolved verification requests. If the outcome is unknown, an unmarked label cannot be assumed. The evaluator rejects incomplete mappings.

```powershell
.venv\Scripts\python -m lab.domain_field .hellix/field.jsonl .hellix/labels.json
```

**Optional audit history.** For a separate earlier interval use a JSON mapping such as `{"login-00":{"mark":0,"available":"2026-11-20T08:05:00Z"}}`. Record when each outcome first became available. The compiler requires a signed response for every recommended check, including a signed `unavailable` response during an outage. Use only a complete independently adjudicated period. The software can check that the mapping covers the supplied input. It cannot check for omitted events or establish the independence of human adjudication.

```powershell
.venv\Scripts\python -m lab.domain_verify --compile .hellix/earlier.jsonl .hellix/earlier-labels.json .hellix/verifier-audit.json
.venv\Scripts\python -m lab.domain_field .hellix/field.jsonl .hellix/labels.json --audit .hellix/verifier-audit.json
```

The compiler creates a new file and refuses to overwrite it. The ledger contains hashed scope and event references, times, labels and replies. Treat it as sensitive operator-provided input. It has no independent signature. Keep it access-controlled. Only the eligible check records enter the ledger. The evaluator rejects overlap with those records. Maintain disjoint capture periods including the unselected records. Run the first command without an audit for a truly new service and report any warm-verifier results separately.

Studio reads `.hellix/verifier-audit.json` for local evidence and ignores it in demos. The 0.7 fixed-rate estimate remains visible for comparison. An absent, stale or invalid ledger prevents the audit gate from applying a reply. The original interval remains visible. Key rotation starts a new verifier history. UI imports cannot supply audit history.

## First contact replay

Open **Research lab → First contact → Replay first contact** to replace the current view with five local examples. Review the enrollment timeline, device proof and active grant in the identity graph. Demo pins are isolated. You do not need a live hardware key or research dependencies to inspect the bundled results.

For native records install the public keys of four independently administered collectors in `.hellix/collectors.json`. Give each a distinct trust domain, the same service and exactly one source from `Authorization`, `Provenance`, `Enrollment` and `Relationships`. A device signing key must be different from every collector key. Never copy demo pins into local trust. Use [the typed contract](hellix/schema.py), [collector helpers](hellix/collector.py) and [local example schema](bench/contact.jsonl) for serialization. Send no private keys. Keep signed records, grant edges, outcomes and stable identifiers under local access control.

1. Allocate a unique login ID, transaction, service, trace, principal, origin and planned decision timestamp in UTC. Each claim binds the same login and operation. The collector must enforce an unpredictable one-use 32-byte challenge, its expiration and consumption. The offline replay checks duplicates only in the selected snapshot. It cannot enforce uniqueness across imports or a live authentication session.
2. Have the device sign the request, asset and challenge with `device_proof`. Supply the base64 Ed25519 public key and proof plus a lowercase hex challenge. An independent provenance verifier must check its device inventory, attestation policy, key binding and freshness before signing the appraisal. Set unknown when assurance is missing. The workstation verifies the signed appraisal and device response. It does not perform live TPM or manufacturer attestation.
3. Bind each enrollment and grant assertion to the asset and the lowercase SHA-256 digest of the raw device public key. Provide strictly chronological bind, renew, recover or revoke events for that principal and key. Provide direct account-to-asset assignments or account-to-team membership and team-to-asset allocation edges. Each edge has a start and optional exclusive end. At most 64 changes and 64 edges are accepted. When authoritative coverage is partial, set `complete` to false. Never label truncated history complete.
4. Claims must be observed at most five minutes before the login, issued on or after observation and strictly before the login, and expire after it. Call `sign_context` separately under each source, then `attest` the entire login through Authorization. No credential prompt, grant or enrollment action is performed by Hellix.

For a new field study, keep a single service per input and use up to 10,000 signed native logins with unique IDs and one independent integer label per login. Supply all signed logins, including those without supplementary claims. The JSON mapping takes the form `{"event-a":0,"event-b":1}`. Use the research dependency group. The evaluator rejects unsigned logins, duplicate IDs, mixed services and incomplete label mappings. Record upstream exclusions separately. The analysis starts from an empty observation history for each run. Preserve one chronological capture boundary per study.

```powershell
.venv\Scripts\python -m lab.contact_signed --field .hellix/field.jsonl .hellix/labels.json
```

The output separates all and first observations. Use only the fixed screens to evaluate detection. The label-aware oracle is a retrospective diagnostic. See the [report and reproduction commands](docs/contact.md#reproduction).

## Transaction intent replay

Use **Research lab → Action intent → Replay actions** for seven local transactions. The workstation processes evidence only. Keep live authorization, challenge consumption, balance reservations, revocation and enforcement with the responsible services. A supported replay must never be used as a permission token.

For native events, follow [first contact](#first-contact-replay) first. Pin four additional public keys under distinct trust domains on the same service with sources `Continuity`, `Confirmation`, `Permission` and `Audit`. Use independently administered collectors. The test keys in [the sample registry](bench/intent-collectors.json) apply only to exact sample records. See [event types](hellix/schema.py), [the signed sample](bench/intent.jsonl) and [producer helpers](hellix/collector.py). Never import signing keys into Hellix.

1. Use `hellix.intent.reference(signed_login)` for the login ID and digest. Preserve the exact service, principal and origin. Allocate distinct action IDs, transactions and traces. Maintain one strictly increasing checkpoint per action, including denied actions, starting at 1. Have Continuity attest a `session` event with the reference, sequence and current state. Session invalidation requires a new login. Keep every earlier action and signal in the import.
2. Prepare an unsigned Authorization event with operation, resource and `intent`. Set `checkpoint` to the session event ID. Supply the six typed fields in `requested`. Use positive integers for INR paise, USD or EUR cents, rows or permissions. Use stable, canonical identifiers for recipient, resource and purpose. Keep free text and secrets out of those fields.
3. Collect explicit transaction confirmation through an independent trusted display. Only sign the terms actually shown and decided. Include a unique service-wide approval ID and decision. Obtain the policy authority's separate target with its policy ID, decision, per-action maximum and cumulative session limit. Each authority uses `sign_action(unsigned_action, claim, signing_callback)` with its own private key. Include observed, issued and exclusive expiry times. An absent confirmation stays absent. Never derive either assertion from the request itself.
4. Insert both signed statements and call `attest` on the complete allow or deny record using the login's Authorization authority. The claim signatures bind the action, transaction, trace, service, principal, origin and signed login reference. Follow the [timing and replay rules](docs/intent.md#evidence-contract). For execution, independently attest an effect with a receipt linking the authorization ID and login reference to the actual executed terms. Keep the same trace, transaction and actor. Distinguish missing receipts from evidence of no execution.
5. Import native JSON Lines in Studio or POST the evidence to the local `/api/investigate` endpoint. Each action appears in `cases[].intent[]`. Importing an incomplete window can remove replay protection, earlier limits or first-observation context. Keep records pseudonymous and access-controlled. Local storage is unencrypted.

For the field evaluator, keep one complete chronological service window per file, up to 10,000 events. Include all signed logins, checkpoints, authorization envelopes and available receipts. Supply an independent JSON mapping from every action authorization ID to an integer incident label, for example `{"authorization-1":0,"authorization-2":1}`. Exclude neither missing claims nor legitimate corrections. Never derive labels from the verifier. Use the research group.

```powershell
.venv\Scripts\python -m lab.intent_signed --field .hellix/actions.jsonl .hellix/outcomes.json
```

The evaluator checks local pins, outer signatures, service boundaries and label completeness. It prints aggregate diagnostics. It cannot establish upstream capture completeness, organizational independence or whether a person understood a confirmation. Preserve an independent record of excluded events, user burden, dropped records and delayed outcomes.

## Business intent replay

Start with [transaction intent replay](#transaction-intent-replay). The new check covers payments. For eight offline examples, select **Research lab → Business intent → Replay payments**. Inspect [native records](bench/business.jsonl), [types](hellix/schema.py) and [the verifier](hellix/business.py). The sample uses isolated test pins. Do not install them in the workstation registry.

For real captures add independently administered Ed25519 sources `Mandates` and `Payee` for the same service with distinct trust domains in `.hellix/collectors.json`. The verifier validates the public keys and configured domains. Operators must establish independence, control signing keys and ensure that source clocks agree. Prefer opaque supplier and account identifiers from a shared namespace. Keep sensitive details out of evidence exports.

1. Before the login, the order system signs a single-use `Mandate` via `hellix.collector.sign_mandate`. Include service, authorized principal, service-wide order ID, revision, legal supplier ID, exact payment terms, observation, issuance and expiry. Use an authoritative existing purchase record. A copy of the payment request cannot supply this evidence.
2. Attach `BusinessIntent` with the order ID, declared supplier and signed instruction to `ActionIntent.business` before signing confirmation and permission. The confirmed supplier, order and account must be displayed to the payer. Both signatures bind the declared supplier and order. Use the existing signed login and fresh continuity checkpoint.
3. After confirmation and before authorization, ask the same mandate issuer for a `MandateStatus` tied to `hellix.business.mandate_digest(mandate)`. The issuer checks its own latest revision and consumption ledger. A superseded instruction defers evaluation. Use a new login when the replacement was issued after login.
4. The independent account authority supplies `Ownership` for the exact destination. Use `match` with a resolved stable holder identifier, `no_match`, `close`, `closed` or `unavailable`. A close name alone cannot establish ownership. Sign the status and owner statements separately using `hellix.collector.sign_action` on the scoped unsigned payment. Observations must be at or after confirmation issuance and no more than 60 seconds old. Issue before payment authorization and set explicit exclusive expiries.
5. Attach the claims under `business.status` and `business.ownership`, sign the full authorization using `attest` and retain the separate receipt. Studio and `POST /api/investigate` expose the result under `cases[].intent[].business`. Keep the external payment authority responsible for atomic single-use reservations, cancellation and settlement. Replay cannot enforce these across captures.

For field evaluation use one new service per file and an independently adjudicated 0 or 1 for every payment authorization ID. Use the same mapping format as [0.10](#transaction-intent-replay). Include payments with no mandate, missing ownership evidence, unsatisfactory confirmation and denied transactions. Preserve the entire first-observation window within the 10,000-event limit. Never construct labels from verifier outputs.

```powershell
.venv\Scripts\python -m lab.business_signed --field .hellix/payments.jsonl .hellix/payment-labels.json
```

The report includes four screens on first and all payments. Earlier action alerts are carried forward across screens. Inspect `possible_misled` in the investigation response to distinguish new business conflicts from earlier alerts. Keep site reports separate. Refer to [study limitations](docs/business.md) before interpretation.

## Purchase legitimacy replay

Open **Research lab → Legitimacy → Replay purchases**. The eight local examples are fully signed with isolated test keys. The analysis assumes that collectors can supply trustworthy facts. Hellix never initiates a call, retrieves a private supplier record or changes a payment.

For a field replay, start with [business intent](#business-intent-replay). Use the [typed contract](hellix/schema.py), [example records](bench/legitimacy.jsonl) and [evidence verifier](hellix/legitimacy.py). Add separate local public key pins for `Demand`, `Standing`, `Callback` and optionally `Communication`. Each needs the same service and an independent trust domain. Never copy the sample pins into field trust.

1. Create the ordinary signed confirmation and permission with the declared supplier and order. Have the independent order and payee systems supply the 0.11 evidence. Keep the entire outer authorization unsigned while adding the new statements. Each new issuer signs the payment scope, exact request, session, checkpoint, order, supplier and confirmation signature with `hellix.collector.sign_action`. Each statement must include the exact `hellix.business.mandate_digest` of the original order.
2. The demand authority supplies the requisition ID, supplier, original full terms, recording time and current state. A separate registry supplies the supplier ID, enrollment time and current standing. The callback authority verifies the exact purchase using a contact established independently before the order and supplies a pseudonymous channel ID, establishment time and result. Never source that channel from the payment message itself. All three historical times must strictly predate the mandate observation.
3. Include canonical service-wide actor IDs and 1–12 upstream source identifiers in `roots` per witness. Include shared ancestors even if evidence passed through separate systems. Actors must differ from the payer and one another. Mark unknown or omit the witness when provenance cannot be established. Do not create artificial identifiers to make sources appear independent.
4. Each check is a fresh statement observed at or after confirmation issuance and at most 60 seconds before authorization. Issue on or after observation, strictly before authorization, with an exclusive expiry after it. The optional communications collector can run `hellix.deception.cues(text)` locally and sign only the returned English cue codes. No message body is needed. Do not put private contact data in the detail field.
5. Attach signed statements as `intent.business.evidence` using `Corroboration`, then sign the final allow or deny record with `attest`. Keep the receipt separate. Inspect `cases[].intent[].legitimacy` on the local investigation endpoint. Missing corroboration cannot turn a supported 0.11 payment into a supported 0.12 purchase. The communications source is optional.

Run the offline evaluator with one complete new service window per file, including all payments, unresolved checks and labels collected independently from the scores. Each payment authorization ID must map to an integer 0 or 1. Keep inputs under the 10,000-event limit. Preserve original event ordering, capture gaps and all prior session evidence. Restrict access to unencrypted local data.

```powershell
.venv\Scripts\python -m lab.legitimacy_signed --field .hellix/purchases.jsonl .hellix/independent-labels.json
```

A first payment means first observed per principal and service in that window. The field report carries earlier 0.11 findings into all evaluation modes. Use `possible_deception` to isolate new independent conflicts in the investigation response. Only the upstream ledger can enforce unique requisition use across windows. See the [evaluation report](docs/legitimacy.md) before interpreting results.

## Coordination replay

Start with [purchase legitimacy replay](#purchase-legitimacy-replay). The additional records are optional for earlier formats. Missing evidence leaves the corresponding coordination check unresolved. The policy runs locally on the supplied window.

1. Provision one independent `Organization` issuer and exactly three `Assurance` issuers for the service in `.hellix/collectors.json`. Give each a different key and independent administrative domain, separate from all existing collectors. Establish the independence of operators and audit samples outside Hellix. Keep private keys with the issuers. The sample registry applies only to the bundled sample.
2. Use consistent opaque identifiers for principals, requisition approvers, registry witnesses and callback contacts across the service. Sign all three purchase witnesses first. Attach them to the authorization before calling `hellix.collector.sign_action` for the additional claims. The signatures bind each assertion to all three witness signatures, approval, order, supplier, requested terms, session and action. Use `hellix.business.mandate_digest` for each digest and the same observation and expiry rules as the purchase checks.
3. Supply `Corroboration.organization` as an `OrganizationMap`. Its `links` hold up to 64 directed edges. For example, `{"subject":"supplier","kind":"control","parent":"org.vendor"}` links the supplier to its controlling entity. Cover buyer, supplier, demand, standing and callback. Use org-prefixed pseudonyms for intermediate parents and `provider` for shared infrastructure. Only declare `complete` when all branches are documented. Retain the underlying records for review.
4. Supply `Corroboration.audits` as up to three independently signed `Assurance` reports. Each carries a historical cutoff `as_of` in the preceding 30 days strictly before login. Include separate `demand`, `standing` and `callback` windows per actual witness with 10–500 adjudicated cases, total errors and errors among the latest ten. Do not derive history from current evaluation labels. Omit unavailable reports. Less than 40 cases cannot establish reliability.
5. Sign the completed event with `attest`. Inspect `cases[].intent[].coordination` for paths, reversal references and audit votes. Use `new_conflict` to distinguish new review findings from earlier ones. The graph rebuilds on replay and needs previous payments in the same file. Preserve the separate receipt.

Evaluate an independently adjudicated service window with one integer label (0 or 1) for every payment authorization ID. The 10,000-event limit and authenticated input requirements still apply. The evaluator prints aggregates only.

```powershell
.venv\Scripts\python -m lab.coordination_signed --field .hellix/purchases.jsonl .hellix/independent-labels.json
```

The report includes all payments, first observed payments and an exploratory subset of first payers with no previous appearance as a witness in this window. Read the [study and failure cases](docs/coordination.md) before interpreting these outcomes.

## Independent provenance

Start with the [coordination replay](#coordination-replay) collectors. Use independent data custodians to reconstruct ownership and witness histories. Keep a dated copy of the registry used for each evaluation. The registry is local configuration. Uploaded records cannot add a trusted issuer.

1. In `.hellix/collectors.json`, provision exactly five additional issuers with source `Lineage` per service. Use distinct public keys. Each pin includes the existing service, source, administrative domain and public key fields plus `roots`, a list of 1–12 distinct opaque identifiers for upstream providers. Use a consistent namespace across issuers and domains. Record the same identifier whenever two issuers depend on the same provider. Include known roots on other collectors to prevent conflicts across roles. One registry entry could look like this.

```json
{
  "regional-register": {
    "source": "Lineage",
    "service": "purchases",
    "domain": "regional-office",
    "public_key": "<base64 Ed25519 public key>",
    "roots": ["parent-register", "regional-audit"],
    "lineage_suspended": false
  }
}
```

2. Verify affiliations out of band. Set `lineage_suspended` to true on a suspect Lineage pin and replay using the updated local registry. Its report is excluded. Its registered relationships still connect origins for grouping. This flag only affects the independent provenance check. It is separate from key revocation or a determination of compromise.
3. Collect signed `Lineage` statements after signing the three purchase witnesses. Each issuer supplies the exact registered roots, a complete map using the same pseudonyms across sources, an audit cutoff and three witness-specific audit windows as described above. Use `hellix.collector.sign_action` to bind each claim to the existing approval and witnesses. Attach up to five reports under `intent.business.evidence.lineage` and sign the final event with `attest`. Preserve unavailable reports as missing. Keep receipts separate.
4. Inspect `cases[].intent[].lineage`. The panel contains origin groups, excluded reports, conflict votes and adverse grades. Cycles list actors and prior transaction references. The bounded search sets `truncated` when it cannot complete. Earlier coordination, legitimacy and receipt decisions remain separate. A review does not establish intent or collusion.
5. Evaluate one complete authenticated service window with an independent integer 0 or 1 per payment authorization ID. Supply the same local trust file used for replay. Exclude demo keys and restrict access to local records. History starts empty on each invocation.

```powershell
.venv\Scripts\python -m lab.lineage_signed --field .hellix/purchases.jsonl .hellix/independent-labels.json
```

The field report includes all payments, first observed payments and payers with no previous payment or witness role. The simulation-only focal subset has no field equivalent. A misleading majority combined with missing dissent can create false support. Keep the policy observational. See the [0.14 report](docs/lineage.md).

## Witnessed evidence logs

Start with [independent provenance](#independent-provenance). Version 0.15 adds a separate archive of registry statements for retrospective verification. Existing services without an EvidenceLog collector retain their earlier behavior. Work only with authorized records. The archive contains signed statements and identifiers in plaintext. Restrict access, define retention and use encrypted storage where appropriate.

### Collect and witness a service window

1. Register one `EvidenceLog` operator and four `LogWitness` collectors per service in `.hellix/collectors.json`. The pins use the existing service, source, domain, public key and optional upstream roots fields. Provision distinct keys and independent administrative domains. Their domains and upstream roots must also be separate from all other collectors for this service. Keep keys with the original custodians. Use a stable roster for the whole window.
2. Receive the original signed payment and its five independently signed reports through a channel separate from the investigation export. The single log operator calls `hellix.transparency.propose(event, trust, recorded, signer, previous)`. Supply the preceding Entry or None at genesis. Use an aware registration timestamp no earlier than authorization and at most 60 seconds later. Signers receive bytes and return Ed25519 signatures. The operator records what arrived, including incomplete collections.
3. Each independent witness calls `witness(candidate, trust, issuer, signer, store)` against its own persistent SQLite connection opened with default transaction settings. Keep the database across restarts and protect it from rollback. Witnesses accept consecutive extensions and can repeat the same signature after an interrupted delivery. A witness that missed entries needs the intervening proposals in order.
4. Gather three or four distinct witness seals. Attach them with `candidate.model_copy(update={"witnesses": tuple(seals)})`. The single writer calls `publish(location(event.service), checkpoint, trust)`. This validates the extension, appends a JSON line and flushes it to disk. The reference writer replays history on append. Use one writer and a bounded window of at most 10,000 entries and 128 MiB. The local reader checks the file at `.hellix/transparency/<sha256 of service name>.jsonl`.
5. Obtain the terminal entry digest independently from the witnesses, compare it to the published digest, and pin the confirmed lowercase 64-character value as `log_head` on the EvidenceLog collector. Preserve the authenticated roster and terminal digest separately from the log. Do not derive the trusted head from the investigation upload. The verifier expects the whole window from genesis. New entries require an independently confirmed updated head. Snapshot the roster, log and state together before a service changes keys. Automatic rollover and witness networking are outside this release.

The [signed example generator](lab/transparency_signed.py) demonstrates the producer calls using ephemeral test keys and one simulated process. Never provision those keys as field authorities. The application reads configured archives. Importing evidence does not create a log or update the trusted head.

### Evaluate a delivery

Use the full service window. The Studio upload size limit still applies. The offline evaluator accepts the same native event format and independent binary labels for every delivered payment authorization ID. It reports missing whole actions separately. A deleted action outside the delivered records cannot contribute a classified outcome.

```powershell
.venv\Scripts\python -m lab.transparency_signed --field .hellix/purchases.jsonl .hellix/independent-labels.json
```

Inspect the investigation response's `transparency` array for window coverage and `cases[].intent[].transparency` for per-payment registration, delivery, substitution, dissent, and checkpoint comparisons. An incomplete filtered view may create a window warning. An unavailable head or unverifiable chain never supplies independent support. A missing-dissent alert warrants investigation of delivery records and does not establish motive. See the [study](docs/transparency.md) for the effect of unanimity on unresolved cases.

## Independent event recovery

Version 0.16 adds an optional local verifier. Read the [study and limits](docs/recovery.md). Use a fresh service window and configure **all** pins before collecting any evidence. Changing the roster invalidates earlier commitments. Keep the 0.15 service archive and its original roster together when rotating windows.

1. Follow [witnessed evidence logs](#witnessed-evidence-logs). Add exactly one collector per source named `DispatchIndex`, `SettlementIndex` and `ControlIndex` to the local registry. Their issuer names can differ from the source names. Each needs its own public key, independent domain and declared upstream roots separate from every other collector on the service. Hold private keys at their custodians.
2. Each custodian builds a closed `hellix.recovery.Inventory` for the same service and half-open interval of up to 31 days. Supply aware timestamps, issue within one day of closing, and set `roster=hellix.transparency.roster(trust, service)`. Use one `Pointer` per known authorization with the original ID, authorization time and `hellix.transparency.scope(event)`. Omit the reference if a record is unavailable. Keep each manifest under 8 MB and at most 10,000 entries. An empty index is different from an absent file.
3. For available observations use `hellix.recovery.Observation` with the service, issuer, authorization ID, scope, observation time, completeness flag and actual control links. Observe between authorization and issue within 24 hours of the action. Include an original signed payment only if independently retained. Flag that pointer as a backup. Save JSON under `hellix.recovery.folder(service)` as `<commit(observation)>.json` and set the pointer reference to that commitment. Limit each observation to 400,000 bytes. The folder is `.hellix/recovery/<sha256 of UTF-8 service>`.
4. Call `manifest = hellix.recovery.seal(inventory, signer)` with an Ed25519 signing callback. Save its JSON in that folder under the **source** filename, for example `DispatchIndex.json`. Retain `hellix.recovery.commit(manifest)` as this collector's `log_head` in the local pins through a separate trusted channel. Keep the original evidence log head on its own operator. Protect pins against rollback and store the closed snapshots read-only. See [schemas and verifier](hellix/recovery.py) and [simulation producer](lab/recovery_signed.py). The fixture keys and synthetic relationships are unsuitable for field use.
5. Import the matching trace into Studio. The evidence recovery panel uses the full upload. Select a lead, a budget of 0 to 3 additional local reads, then **Verify evidence**. A failed observation read counts. **Save verification** exports the decision, trace digest, commitments and read history. The API accepts `lookup_service`, `lookup_action`, `reads` and optional `unanimous=true` on `POST /api/investigate` with the regular trace body. Avoid recording query strings containing identifiers. There is no external delivery, enforcement or automatic update to the original evidence.

For a local field audit, replace the example service and authorization with configured values. Omit `--trace` to scan with an entirely absent delivery. Without a trace, the result describes absence relative to an empty input. Only the optional new export file includes recovered artifacts. Protect it as sensitive plaintext. The verifier never overwrites an existing bundle.

```powershell
uv run --locked python -m hellix.recover payments.api
uv run --locked python -m hellix.recover payments.api --trace window.jsonl --action AUTH-7 --reads 3 --unanimous --export recovered.json
```

Read the log status alongside the discovery result. Absence from an unverified archive cannot establish that an event was never logged. A missing original cannot be reconstructed from the hash. A signed action by itself establishes no execution or business outcome.

## Adaptive evidence trust

Start with [independent event recovery](#independent-event-recovery). Verification retains 0.16 behavior unless you select a strategy. Studio's new demo is under **Research lab → Adaptive trust → Replay adaptive trust**. It uses two synthetic reviewers and 48 historical examples, with no private keys in the repository. [Research and limitations](docs/adaptive.md).

For an authorized retrospective service window, use the following local setup.

1. Collect independently adjudicated prior outcomes and reports from all three inventory authorities, including any sources the online verifier skipped. In `hellix.adjudication.Audit`, bind each historical authorization ID and its `hellix.transparency.scope`, the observation and later resolution times, three binary reports in dispatch, settlement, control order, and an independent binary conflict outcome. True denotes a supplier control conflict. Do not use decisions produced by Hellix as adjudications.
2. Build a `Ledger` with the service, `hellix.transparency.roster(trust, service)`, issue time and up to 4,096 records ordered by resolution. Use timezone-aware timestamps. The ledger must predate the target by no more than 30 days. Outcomes over 90 days old are ignored. IDs and scopes must be unique. For earlier targets retain the relevant historical snapshot. Do not merge future outcomes.
3. Two separate reviewers verify all records and sign the same ledger with `adjudication.sign(book, [first_signer, second_signer])`. Signing callbacks receive bytes and return Ed25519 signatures. Keep private keys with their holders. Store signed JSON as `audits.json` under `hellix.recovery.folder(service)`. Limit it to 4,000,000 bytes. Keep it private and protect it against modification.
4. Provision a separate `adjudication.Anchor` through a trusted channel with service, `head=adjudication.commitment(book)` and the ordered pair of reviewer domains, optional upstream roots and base64 public keys. Store as `.hellix/reviewers/<sha256 of UTF-8 service>.json` under 16,000 bytes. Use separate keys, domains and administrative roots from each other and all collectors. Protect the ledger and pin against rollback. Neither is supplied through the investigation upload. The [demo producer](lab/adaptive_signed.py) illustrates the format. Do not copy demo trust into the field registry.
5. Select a decision policy in the recovery panel or pass `strategy` on the existing investigation request. Options are `legacy`, `balanced`, `expensive`, `urgent` and `joint`. The last option is experimental. Set the budget up to three reads. The adaptive policy may defer without reading when the remaining budget cannot satisfy the evidence requirements. Missing deliveries still use the signed backup retrieval path. An invalid ledger prevents an adaptive verdict on a delivered payment.

```powershell
uv run --locked python -m hellix.recover payments.api --trace window.jsonl --action AUTH-7 --reads 3 --strategy balanced --export assessment.json
```

The recorded range measures how a model estimate varies when omitting a source. It is unsuitable for automatic authorization. Estimates and costs are research settings. The final outer decision includes the separate signature, evidence and graph checks.
## Calibrated decision recovery

Start with the [inventory setup](#independent-event-recovery) and the [reviewer pin](#adaptive-evidence-trust). The existing policies remain available. These two additional options only affect a selected retrospective check. The [sample generator](lab/resolution_signed.py) illustrates the formats with disposable keys. Do not put demo material into a real registry.

1. Identify two separate sources of control maps, in **Ownership**, **Assurance** order, plus two additional assessors to attest to past outcomes. Represent all four with `hellix.adjudication.Reviewer` using Ed25519 public keys encoded in base64, domains and any administrative roots. Keys and declared administrative control must be separate from one another, the two earlier adjudicators and all collectors. Verify real ownership and data dependencies out of band.
2. Build a `hellix.resolution.Book` with the service, `hellix.transparency.roster(trust, service)`, a revision identifying the measurement process, issue time, the two ordered witnesses, and up to 4,096 `Outcome` entries in `records`. Each has a unique authorization ID and scope digest, resolution time, agreement (true for conflict, false for clear, null for split), the lower integer score from 50 through 100 and an independently established boolean conflict label. Include split cases. Keep the same interpretation of scores and the same service throughout. Choose the audit sample independently of the decision. Never use the decision as its own label.
3. Supply up to 4,096 separate, strictly later outcomes in `checks` to monitor changes. Empty checks mean no post-calibration monitoring. Order both sets by resolution, without repeated IDs or scopes. All resolutions must be in the 90 days ending at issue. Use time zones. Issue the book strictly before the payment and at most 30 days earlier. Use the snapshot available at that time for historical replays. Retain the monitoring history across updates. Replacing the book can reset alarms, so require independent investigation and fresh calibration before reopening a stopped direction.
4. Have both assessors sign with `resolution.sign_book(book, [signer_a, signer_b])`. Each signer takes bytes and returns a signature. Store the resulting JSON in `hellix.recovery.folder(service) / "reserve.json"` within 4,000,000 bytes. Independently provision `adjudication.Anchor(service=service, head=resolution.head(book), reviewers=(a,b))` at `.hellix/reserve/<sha256 of UTF-8 service>.json` within 16,000 bytes. Keep the separate 0.17 reviewer pin. Protect both pins, the registry and the snapshots against rollback and unauthorized replacement.
5. For each payment have each witness sign a separate `resolution.Report` using `resolution.sign(report, signer)`. Bind service, authorization ID, `transparency.scope(event)`, book head, slot name, observation time from payment through 24 hours later, score, completeness and control edges. Store each JSON under the same recovery folder as `<scope>-Ownership.json` and `<scope>-Assurance.json` within 400,000 bytes each. The head must match exactly. Use only matching historical report and book versions. The client cannot supply these trust files.
6. Choose **Reserve · Calibrated** (`reserve`) for a separate two-read check. **Balanced + review recheck** (`recheck`) requires the earlier signed audit ledger too. It runs Balanced first, then can use two remaining reads to request review. Its exported assessment and audit head describe Balanced, and the nested resolution describes the reserve book. A three-source review requirement disables the two-source route. Missing deliveries still use the original signed backup path. The API accepts these strategies on the existing investigation request with a selected service and action.

```powershell
uv run --locked python -m hellix.recover payments.api --trace window.jsonl --action AUTH-7 --reads 3 --strategy recheck --export recheck.json
uv run --locked python -m hellix.recover payments.api --trace window.jsonl --action AUTH-7 --reads 2 --strategy reserve --export reserve.json
```

The exported receipt includes report digests and decisions. Retain the original signed files for independent verification. Installation does not provision external auditors or a background monitoring feed. Review the [results and threat assumptions](docs/resolution.md) before using either option.
## Few-label flow audit

This local, research-only command requires the research dependencies. It identifies review candidates in one closed population of de-identified flows. The operator supplies independent adjudications. The CLI cannot verify the truth of those labels, enforce unpredictable draws or prevent retries. Use a separate reviewer to lock each digest before the next draw and keep an independent record. Never select a seed for its results.

Prepare UTF-8 JSON within 4 MB. The top-level object contains `pilot` (16 or 32, fixed before sampling) and `rows` (65 to 4,096 entries). Each row has a distinct local ID and a distinct measurement tuple. The following is one example row.

```json
{"id":"flow-240","ms":32.7,"sent":156,"received":422,"packets":5}
```

Use nonnegative duration in milliseconds, forward bytes, reverse bytes and total integer packet count. Do not include payloads, addresses, labels or other fields. Keep the measurement method consistent. Save the command outputs as receipts. A seed is a newly generated 32-byte random value represented by 64 lowercase hexadecimal characters from the independent reviewer. Obtain the pilot seed after the population digest is recorded, then obtain a separate audit seed only after the candidate digest is recorded.

```powershell
uv run --locked --group research python -m hellix.flow_audit flows.json
uv run --locked --group research python -m hellix.flow_audit flows.json --pilot-seed $pilotSeed
uv run --locked --group research python -m hellix.flow_audit flows.json --pilot-seed $pilotSeed --training pilot.json
uv run --locked --group research python -m hellix.flow_audit flows.json --pilot-seed $pilotSeed --training pilot.json --audit-seed $auditSeed
uv run --locked --group research python -m hellix.flow_audit flows.json --pilot-seed $pilotSeed --training pilot.json --audit-seed $auditSeed --audit audit.json
```

For both answer files copy the matching `assignment` from the request, then supply `labels`, a JSON object mapping exactly the requested IDs to booleans. True means the independently adjudicated flow should be reviewed. Empty requests take an empty labels object. The pilot and audit IDs are excluded from the final decisions. Any output applies only to the listed population under the [study assumptions](docs/limited.md). The CLI has no network response capability.

## Signed batch review

For retrospective payment investigations, select **Batch · Few labels** in Studio or pass `strategy=batch` on the existing API with the selected action and service. This is a separate assessment. The [0.18 reserve path](#calibrated-decision-recovery) remains available. The batch needs the earlier reviewer pin for key separation, plus independent controls for the lock and draw. No trust material is accepted from the trace.

1. Set up the [inventories](#independent-event-recovery), service registry and original reviewer pin. Use two assessors and two witnesses whose keys, domains and upstream administrative roots are disjoint from one another, collectors and earlier adjudicators. Check real independence out of band.
2. Use [hellix.batch](hellix/batch.py) to define a `Window` with service, current `transparency.roster`, revision, ordered witnesses (Ownership and Assurance), opening and lock times, and fixed audit budget of 0, 8, 16, 32, 48 or 64. All timestamps must be timezone-aware. The window opens before lock, followed strictly by draw and issue. Total span cannot exceed 31 days.
3. Obtain both signed `resolution.Report` objects for each eligible payment, with head set to `batch.digest("window", window)`. Use the exact payment scope, slot, observation time, graph and score as in 0.18. Observe each within 24 hours and before or at lock. Save under `recovery.folder(service)` as `<scope>-batch-Ownership.json` and `<scope>-batch-Assurance.json`, up to 400,000 bytes each.
4. Verify the full authorized population and original signed actions independently. Derive each `Entry` through `batch.inspect_pair(witness_public_keys, window, event, reports)`. Create the ordered `Cohort` with up to 4,096 unique entries. Publish its `batch.digest("cohort", cohort)` to the independent local custody record before obtaining any audit labels. Keep full source evidence. The verifier reads only the selected pair on demand and relies on both assessors for the remaining summaries.
5. Obtain one unpredictable 64-character lowercase hex seed after lock. Record it with the draw time independently. Use `batch.assignments(cohort, seed)` to select zero-based background and targeted indices. Obtain exactly those independent outcomes. Build a `Batch` containing the cohort, seed, draw time, issue time and `Label(index=..., conflict=...)` entries. True denotes a control conflict. Sign with `batch.sign(book, [signer_a, signer_b])` using separate Ed25519 signing callbacks. Store as `batch.json` alongside the reports, up to 4 MB.
6. Separately provision `batch.Pin` with service, ordered reviewers, `head=batch.head(book)`, pre-draw commitment, seed and draw time at `.hellix/batch/<sha256 of UTF-8 service>.json` within 16,000 bytes. Check against the previously locked values. Protect pins and evidence from rollback. Never replace a failed draw with a new one. The [simulation producer](lab/limited_signed.py) illustrates serialization with deterministic research draws. Do not use those draws or test trust material for real assessments.

```powershell
uv run --locked python -m hellix.recover payments.api --trace window.jsonl --action AUTH-7 --reads 2 --strategy batch --export batch-receipt.json
```

The two reads verify the selected payment after the batch is audited. Collecting and checking all input reports is separate work. A missing delivery still uses original recovery. A three-source requirement disables this two-witness check. Audit cases cannot produce review. This route never issues support or executes a transaction.

## Active flow labeling

For a guided synthetic example open **Research lab → Rare attacks → Start practice**. The supplied encoder runs locally without PyTorch or dataset downloads. The browser practice session uses fixed example seeds. Keep those out of real sampling.

For retrospective review use the CLI below or POST the same JSON with content type `application/json` to `http://127.0.0.1:8731/api/rare`. Each request carries the transcript so far. The service replays the session without saving it. Protect transcripts locally. Use pseudonymous IDs, omit payloads, and never upload the full table of answers.

1. Create a JSON object with `population` containing `pilot` (8, 16 or 32) and `rows` (65–4,096 distinct measurements). A single row looks like `{"id":"f17","ms":12.2,"sent":780,"received":36,"packets":7}`. Use milliseconds, bytes by direction and integer packet count. IDs must be unique. Durations round to three decimals. Keep the transcript under 4,000,000 bytes.
2. Choose a top-level `mode` before viewing labels. Use `active` for the full study method, `fixed` for source scaling, `raw` to omit the learned features or `random` for random selection. Record the returned population commitment with an independent custodian. The commitment includes the mode, encoder hash, budget and ordered rows.
3. Generate a fresh 64-character lowercase hexadecimal `seed` after recording the commitment. The learner can ask about half the population. The other half stays separate. Preserve the order of the rows.
4. At each query obtain independent outcomes for exactly the four returned IDs. Append an object to the top-level `rounds` array containing the returned `assignment` and a `labels` object mapping each requested ID to a JSON boolean. True means attack, false means benign. Stop if evidence is unavailable. Submit the entire updated transcript after every round.
5. At **lock candidates**, record the returned `cohort` before obtaining a separate fresh `audit_seed`. The top 20 hypotheses are unverified ranking suggestions. A vote sign indicates direction, and the magnitude is a neighbor score. Neither indicates calibrated probability.
6. Send the audit seed. Collect independent outcomes for all requested IDs, up to 32. Put a single assignment and labels object under `audit`, outside `rounds`. If the request is empty, return its assignment with an empty labels object. Resubmit and save the final receipt. A review list excludes audited cases. Deferred counts refer only to the held-out half. Never reroll seeds or change an outcome to pass a check.

This PowerShell example creates a small illustrative population using synthetic measurements in the ignored workspace. It stops at the first query. Replace the generated rows with consented measurements for real use.

```powershell
New-Item -ItemType Directory -Force .hellix | Out-Null
$rows = foreach ($i in 1..128) {
    @{id="f$i"; ms=$i/2; sent=$i*9; received=$i*3; packets=$i}
}
$session = @{population=@{pilot=16; rows=$rows}; mode="active"; rounds=@()}
$session | ConvertTo-Json -Depth 8 | Set-Content .hellix/active-example.json -Encoding utf8NoBOM
.venv\Scripts\python -m hellix.rare_session .hellix/active-example.json
$session.seed = .venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
$session | ConvertTo-Json -Depth 8 | Set-Content .hellix/active-example.json -Encoding utf8NoBOM
.venv\Scripts\python -m hellix.rare_session .hellix/active-example.json
```

The assignment chain detects mismatched replies. Independent custody must establish prior commitment, randomness, label authenticity and a single draw. The stateless endpoint cannot enforce those properties. This is an offline advisory workflow. [Study, code and replication](docs/rare.md).

## Unified investigations

Start Studio and select **AI desk → Run pipeline**. The default sample should show HX-1042 with three cited records. **Source trace** shows the evidence read, signature counts and changes when a source is removed. **Coverage** shows which of the 20 research stages had applicable data. **Queue** selects another transaction to investigate. A queue priority is a lead. Always inspect the cited outcome separately.

For a signed recovery example open **Research lab → Few labels → Replay batch audit**. Return to **AI desk** and choose action `Y-A-Y-3-1`, strategy `batch` and two extra reads. The expected result is an audited control conflict for review. The impact verdict remains inconclusive. For local telemetry, open a feed in Workspace before selecting AI desk. Refresh after new observations arrive.

### Local command and API

Use PowerShell 7 from the repository root. This example runs the same job through both interfaces. It requires the loopback server for the HTTP step.

```powershell
$job = @{
    raw = Get-Content -Raw -Encoding utf8 bench/demo.jsonl
    sample = $true
    focus = "HX-1042"
    budget = 8
    provider = "offline"
}
New-Item -ItemType Directory -Force .hellix | Out-Null
$job | ConvertTo-Json -Depth 10 | Set-Content .hellix/demo-job.json -Encoding utf8NoBOM
.venv\Scripts\python -m hellix.harness.pipeline .hellix/demo-job.json
$base = "http://127.0.0.1:8731/api"
Invoke-RestMethod -Method Post -Uri "$base/pipeline" -ContentType application/json -InFile .hellix/demo-job.json
```

Supply exactly one input. Use `raw` for UTF-8 JSON Lines text, or use `stream` with the current integer `revision` from GET /api/live. Never supply sample mode with a feed. A changed feed revision returns 409. The optional `expected` field pins the SHA-256 of the exact UTF-8 snapshot. A request is limited to 15 MiB including JSON escaping. Evidence is limited to 5 MiB, 10,000 observations, one service per transaction and at most 250 observations in the focus. Keep one environment and unique transaction namespace per run.

- `focus` selects a transaction. Omission selects the first case under the existing policy ordering. `budget` permits 1–8 source groups in the focused investigation. A lower budget does not limit intake or processing of the initial snapshot. `require_chain` also requests absent authorization, application and audit records. Missing required sources and unfinished reads withhold the report.
- `lookup` optionally supplies an object such as `{"service":"harbor.demo","action":"Y-A-Y-3-1","strategy":"batch","reads":2,"unanimous":false}`. Choose one predeclared strategy from legacy, balanced, expensive, urgent, joint, reserve, recheck or batch. Permit 0–3 extra evidence reads. Supply the matching local pins and inventories from the earlier setup sections. Missing deliveries remain separate from the focused transaction.
- `flows` accepts the [active labeling transcript](#active-flow-labeling) as a JSON object or serialized JSON. AI desk accepts this transcript as a file. The optional API or CLI field `links` maps exact flow IDs to event IDs. Only a released review from a completed audit can add a linked flow hint to the queue. Supplied associations are unverified. No ID, time or address similarity creates a link.
- `remember` defaults to false. True saves a compact receipt for a completed run. The local SQLite journal holds at most 1,000 receipts of up to 1,000,000 serialized ASCII characters each. Inspect or remove them under **AI desk → Local receipts**, or use GET /api/receipts and GET or DELETE /api/receipts/{id}. A receipt includes identifiers and derived results. Preserve original evidence separately for replay. Protect exports as sensitive data. Receipt hashes detect accidental changes and cannot authenticate a hostile database.

### Optional planning providers

GET /api/pipeline lists the configured provider names. The default `offline` runs local models and rules without contacting an LLM. The optional planner may choose the next evidence source and suggest which approved check to display first. The workstation always computes the verdict and citations.

- For `ollama`, configure `HELLIX_OLLAMA_MODEL` with an installed model and start the loopback server at 127.0.0.1 port 11434. The adapter uses [Ollama generate](https://docs.ollama.com/api/generate). The older Investigator can also use this setting automatically.
- For `cloud`, supply `HELLIX_ALLOW_CLOUD=1`, `HELLIX_CLOUD_MODEL` and `HELLIX_CLOUD_KEY` to the server process using protected configuration. Choose a model supporting structured JSON schema output at [OpenAI Chat Completions](https://platform.openai.com/docs/api-reference/chat/create). Never put credentials in job files, source control or browser settings. Restart after changing the environment. Enable only where external processing of the category names and event kinds is approved. Select hosted planning explicitly for the run. Provider usage may incur charges. Clear the opt-in and restart to disable it.

The provider contract excludes free text, identifiers, URLs, request bodies, notes and measurements. The connector sends a short fixed prompt, a closed list of options and observed event kinds. At most two source choices and one follow-up choice are attempted. Each wait is at most four seconds within an eight-second planner window. An unavailable provider, invalid reply or capacity limit switches to deterministic planning. There is no retry or automatic cloud escalation. The complete investigation can take longer than the planner window. See [the integration report](docs/pipeline.md) for limitations and regression checks.

## Tool evidence and reports

Version 0.22 uses the same local launcher. Run `uv sync --locked --group research` and `npm --prefix studio run build` after updating an existing installation with Studio dependencies installed. The lock includes pySigma and YARA-X. Keep the `bench/ecosystem` directory beside the application. No external service or API key is required for the default planner.

1. Open the initial sample in **AI desk**. Keep **HX-1042** selected and click **Run tool demo**. **Tools** lists seven synthetic inputs and their evidence links. Use **Compare results** to see the same refund with a signed source removed.
2. For an approved HTTP export, choose **Import evidence** and one UTF-8 HAR 1.2 file named with a `.har` extension. The entire file goes to the loopback converter. Mask it before import. Hostname, timestamps, HTTP methods, numeric shape and response status remain. The synthetic slash is a placeholder. A request missing its response stays incomplete.
3. For other evidence, select a transaction and expand **Attach tool evidence**. Select the format and a record from that transaction, optionally enter a numeric version, then choose the file. Repeat for up to 16 artifacts totaling 4 MiB. Select **Run pipeline**. Review rejected items and matched fields before exporting. Changing focus clears the attachment selection.
4. **Report** offers an in-progress finding JSON and a print view. Disable browser headers and footers in print settings. Confirm the destination project design and review the text before sharing. **Export run** and **Export manifest** retain operational identifiers. Keep these private.

To exercise the same API on a running local instance in PowerShell, use the synthetic data below. The pipeline endpoint also accepts the existing CLI job format.

```powershell
$base = 'http://127.0.0.1:8731/api'
$job = @{
    raw = (Invoke-RestMethod "$base/demo")
    sample = $true
    focus = 'HX-1042'
    artifacts = @(Invoke-RestMethod "$base/tool-demo" | ForEach-Object { $_ })
}
$bytes = [Text.Encoding]::UTF8.GetBytes(($job | ConvertTo-Json -Depth 8))
$result = Invoke-RestMethod -Method Post -Uri "$base/pipeline" -ContentType 'application/json' -Body $bytes
$result.outcome
$result.ecosystem.matches | Select-Object title, events, slots
```

See the [adapter contracts, public fixture pins and validation procedure](docs/ecosystem.md). The live progress route uses newline-delimited JSON. Read its final result or error before presenting a decision.
