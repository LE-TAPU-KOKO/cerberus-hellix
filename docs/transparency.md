# 0.15 | Evidence completeness and selective loss

**An independent archive prevented false support in the original missing-dissent example.** The five registries submitted three clear reports and two conflicting reports. Only the clear reports reached the investigator. Version 0.14 supported the payment. Version 0.15 showed both missing reports, raised an evidence alert and left the payment undecided. A unanimous false account submitted before logging still receives support.

[Local protocol before scoring](transparency-protocol.md) · [Public snapshot manifest](transparency-sources.json) · [Receipt results](transparency-public.json) · [Signed trial results](transparency-signed.json) · [Field integration](../INSTALLATION.md#witnessed-evidence-logs)

## Inspect a case

Open **Research lab → Transparency → Replay transparency**. Each payment has a separate evidence check, earlier provenance decision and execution receipt. Open **Inspect the witnessed checkpoint** to compare the entry digest, terminal head and four witness names. Filtering earlier payments can leave an incomplete view. The warning describes the selected records and cannot establish actual deletion.

| Case | Demonstration |
| --- | --- |
| STEP-Z-0-1 | Registries D and E raised concerns. Both reports disappeared after registration. |
| STEP-Z-1-1 | The archive never saw the expected reports. It cannot recover their contents. |
| STEP-Z-2-1 | All five reports arrive. Three clear reports conflict with two adverse reports. |
| STEP-Z-3-1 | All slots are filled, but two signed statements differ from the retained copies. |
| STEP-Z-4-1 | A fabricated three-vote majority triggers the earlier review. The independent check defers. |
| STEP-Z-5-1 | Five independent sources agree on a control conflict. The payment goes to review. |
| STEP-Z-6-1 and STEP-Z-7-1 | An ordinary purchase and a unanimous false account look equally consistent. |
| STEP-Z-8-1 | One ordinary report disappears. The log shows a delivery gap with no selective pattern. |

## Research and implementation

The following sources informed design choices. Hellix uses its own local signed JSON format. It does not claim SCITT conformance or the guarantees of a public log.

- The 2026 [AUDITA preprint](https://arxiv.org/abs/2608.22160) distinguishes evidentiary status from attribution. We track whether reports were expected, registered, verified and delivered. Missing evidence cannot by itself establish deception.
- The 2026 [Collaborative Human-Agent Protocol](https://arxiv.org/abs/2606.09751) describes replayable activity across parties. We preserve the original payment context and separate the subsequent delivery.
- [RFC 9943](https://www.rfc-editor.org/rfc/rfc9943.html) describes signed statements, transparency services and receipts. The December 2026 [SCITT-TMIF Internet-Draft](https://www.ietf.org/ietf-ftp/internet-drafts/draft-laurie-scitt-tmif-profile-01.html) discusses independent witnesses and inconsistent views. We require three of four locally pinned witnesses, in addition to the log operator. The draft is work in progress.
- [RFC 9162](https://www.rfc-editor.org/rfc/rfc9162.html) specifies Merkle inclusion verification. We use these tree operations in the external interoperability experiment. The local log uses a simpler hash chain with full replay.

### Trust boundaries

The [local verifier](../hellix/transparency.py) commits to service, authorization ID, payment scope, service roster, time, ordinal, previous digest and original signed registry statements. The scope covers the payment outside its replaceable registry collection and outer signature. Each delivered authorization must pass signature verification independently. Registration must occur between authorization and 60 seconds later. This is retrospective verification.

An independent operator signs each entry. Each witness checks that signature and its own retained predecessor before signing. SQLite stores each witness's last accepted sequence and digest. Repeating the same proposal is idempotent. Conflicting successors are rejected even after restart. Two three-member subsets of a four-member roster have at least two witnesses in common. Conflicting histories cannot both gather three signatures if at most one witness equivocates and every honest witness retains its state. This reasoning assumes independent operators, authenticated configuration and continuous state. The sample simulates those parties in a single process.

Replay checks all signatures and links from genesis to a separately pinned terminal digest. A valid prefix alone cannot establish completion. An unverified head, repeated payment, divergent predecessor, incomplete window or substituted payment prevents new support. The system compares payment IDs and scope across a service window, then compares the five independently declared slots in each eligible payment. It cannot discover an event omitted from every input unless there is an independent expectation for that event.

**Evidence alerts and payment reviews have different meanings.** A delivery that loses exactly all the recorded adverse reports while retaining verified clear reports receives a missing-dissent alert. The signal requires five usable independent sources in the archive. Ordinary delivery loss, absent registrations and different statements have separate reasons. An observed change can be a correction. An alert does not identify who caused it.

The 0.15 payment check requires all five groups for support or a new positive finding. Support also needs earlier support and matching clear maps. New reviews require the same supplier conflict across all five groups or unanimous adverse history for the returning witness in a closed approval cycle. Earlier 0.12 decisions carry through. Studio keeps the 0.13 and 0.14 decisions visible. This conservative choice increases unresolved workload. There is no automatic authorization, blocking or sanction.

## Signed trials

The [matched experiment](../lab/transparency_signed.py) enumerates all 32 subsets of five issuers, including the empty and full subsets. Each subset is tested against a real conflict in the simulation and an invented conflict, across four delivery conditions. The 256 trials reuse the same underlying payment context. They are controlled interventions without an operational prevalence estimate. The five-slot baseline requires all five delivered reports before applying 0.14.

| Condition | 0.14 errors / 32 | Five-slot errors / 32 | 0.15 errors / 32 | 0.15 undecided / 32 |
| --- | ---: | ---: | ---: | ---: |
| Conceal conflict, complete delivery | 1 | 1 | 1 | 30 |
| Conceal conflict, incomplete registration | 16 | 1 | 1 | 31 |
| Conceal conflict, incomplete delivery | 16 | 1 | 1 | 31 |
| Conceal conflict, signed replacements | 32 | 32 | 1 | 31 |
| Invent conflict, complete delivery | 16 | 16 | 1 | 30 |
| Invent conflict, incomplete registration | 16 | 1 | 1 | 31 |
| Invent conflict, incomplete delivery | 16 | 1 | 1 | 31 |
| Invent conflict, signed replacements | 32 | 32 | 1 | 31 |

Errors here are false support in concealment trials or false review in fabrication trials. An undecided payment never counts as detection. Across all eight conditions **246 of 256 decisions deferred**, eight were wrong and two were correct decisive outcomes. These are stress cases deliberately dominated by disagreement and missing evidence.

- With three misleading authorities and both dissenters dropped after logging, all ten placements produced a missing-dissent alert. Counting slots alone also withheld support, but could not identify the content of the missing reports.
- All 62 actual signed replacements were identified. Two additional trials already had five aligned false reports, so the replacement operation changed nothing. All 62 actual registration gaps and 62 delivery gaps were identified. Of the delivery gaps, 30 concealed only adverse evidence.
- In a separate ten-pair comparison with three clear and two adverse statements, one of ten equally likely pairs removed exactly the adverse reports. This is a conditional combinatorial result. It is not a population false-positive estimate.
- The cost of unanimity is visible on intact conflicting payments. The earlier policy reviewed 16 genuine conflicts and 16 fabricated conflicts. The new policy reviewed one of each. The current design trades detection for fewer unsupported conclusions.

## Previously unused public environments

The [offline evaluator](../lab/transparency_public.py) uses fixed releases and ranges. It fits no parameters. These measurements are separate from the payment simulations.

| Publication environment | Available material | Verified inclusion | Changed data rejected | Short proof rejected |
| --- | --- | ---: | ---: | ---: |
| [PyPI Integrity API](https://docs.pypi.org/attestations/consuming-attestations/) | 13 of 20 requested source file endpoints | 13 / 13 | 13 / 13 | 13 / 13 |
| [npm attestations](https://docs.npmjs.com/generating-provenance-statements/) | 6 of 20 requested versions, two entries each | 12 / 12 | 12 / 12 | 12 / 12 |
| [Go checksum database](https://go.dev/ref/mod#checksum-database) | Eight disjoint tiles of 256 records | 2,048 / 2,048 | 8 / 8 | 8 / 8 |

PyPI and npm shared [Rekor](https://docs.sigstore.dev/logging/overview/). We checked the canonical entry body against the inclusion path, the shard-local index and a signed checkpoint using a [pinned Sigstore public key snapshot](https://github.com/sigstore/root-signing/blob/main/targets/trusted_root.json). The 21 HTTP 404 responses concern specific metadata URLs. They are excluded from proof tests and cannot establish evidence suppression. No release artifacts were downloaded or executed. The checks do not establish artifact legitimacy, publisher identity or consistency between checkpoints.

Go provides independent log infrastructure. The experiment uses a common signed tree of 75,055,378 records. It checks the historical Ed25519 signature against the [public Go key](https://github.com/golang/go/blob/master/src/cmd/go/internal/modfetch/key.go), reconstructs paths from [data and hash tiles](https://pkg.go.dev/golang.org/x/mod/sumdb/tlog) and verifies each record. It does not replicate the complete current Go client key policy. One record change and one shortened proof were tested per tile.

We removed every record position in turn from each verified Go tile. All surviving inclusion checks remained valid in all 2,048 trials. The known expected range identified the exact missing position every time. This is deterministic reconciliation with a known inventory. The deletions were injected. No naturally occurring malicious suppression was established.

## What remains open

Unknown upstream events, hidden ownership, corrupt enrollment, all five registries agreeing on a falsehood, witness state loss and a compromised log plus enough colluding witnesses remain outside this guarantee. The independently retained head must be current. Restarting from an old log and its matching old head can hide a suffix. Logging timestamps are signed assertions, without an external time service. Replay is linear in window size. The reference writer rechecks history before every append. This is a bounded local research implementation.

The next real-world test needs an independently maintained event inventory, delivery receipts, operational outages and outcomes collected outside Hellix across new services. Measure missingness before registration separately from transport loss, false alerts during outages and human review workload. Keep enforcement off. Retire these specific public targets from future unseen claims.

## Reproduce

After installing Studio dependencies from the [README](../README.md#run-studio), run these commands from the repository root. Downloads are cached under the ignored local directory. The manifest preserves the selected checkpoint, content hashes and observed HTTP 404s. A changed upstream snapshot fails validation.

```powershell
uv sync --locked --group research --group browser
.venv\Scripts\python -m lab.transparency_data
.venv\Scripts\python -m lab.transparency_public
.venv\Scripts\python -m lab.transparency_signed
.venv\Scripts\python -m pytest -q
npm --prefix studio run build
```

With the default local server running and Playwright Chromium installed, run `.venv\Scripts\python -m lab.transparency_smoke`. Only aggregate measurements and public checkpoint metadata ship with the study.
