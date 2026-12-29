# Cerberus Hellix 0.9 · First-contact intelligence

**Cold start remains unresolved.** The first-contact screen improved detection in controlled environments where compromised sessions left distinct evidence. A person using a valid device with current grants often looked identical to the legitimate user. Keep this version in shadow mode.

Open **Research lab → First contact**. The workstation separates the signed study from public proxy data and independent WebAuthn examples. **Replay first contact** shows a device revocation, a recent recovery, incomplete records and direct and team access paths. Underlying case verdicts stay unchanged.

## Research behind the design

* [IETF RATS architecture, RFC 9334](https://www.rfc-editor.org/rfc/rfc9334.html) separates evidence collection, appraisal and relying-party decisions. Hellix verifies device key possession and an independently signed appraisal. The issuer remains responsible for device measurements, manufacturer roots and revocation checks.
* [NIST SP 800-63B-4, authenticator management](https://pages.nist.gov/800-63-4/sp800-63b/events/) and [risk-based account recovery research](https://arxiv.org/abs/2403.11798) motivated explicit enrollment and recovery states. The five-minute claim age and one-day recovery hold are local experimental parameters.
* [Dual-Scale Relational Graph Transformers, October 2026](https://arxiv.org/abs/2610.04138) studies temporal context and relational evidence for fraud detection. Here a bounded typed graph allows direct assignment or a two-edge team path. A shared device alone creates no grant.
* [Friction Control for Risk-Based Authentication, December 2026](https://arxiv.org/abs/2612.09077) discusses the gap between controlling challenge rates and detecting compromise. Report misses, abstentions, erroneous support and background alerts separately. No adaptive threshold is fitted to the test sites.

These choices are engineering hypotheses. We did not reproduce the cited models or certify standards compliance.

## What the workstation checks

The [collector contract](../INSTALLATION.md#first-contact-replay) and [runtime](../hellix/contact.py) implement the following procedure without learning trust from a user's first login.

1. Verify the authorization envelope, role-specific keys, service, request binding and time ordering. Four independently pinned domains are required. Verify an additional Ed25519 signature from a device key outside the collector set. The request, principal, trace, origin, decision timestamp, asset and one-use challenge are bound to the proof.
2. Require the same asset and key digest in the enrollment and relationship records. Reject future or out-of-order history, duplicate active binds and renewals or revocations without an active binding. Within a snapshot, a later complete history for the same service, principal, asset and key must extend the previously accepted history. Repeated challenges and same-second conflicts prevent a decision. The authorizing service must enforce replay protection beyond this window.
3. Verify the account’s assignment or membership and allocation path at login time. Expiration is exclusive. History and grant lists explicitly declare completeness. Incomplete evidence remains undecided. A full negative appraisal, revocation, or a missing grant together with absent or changed enrollment within 24 hours triggers research review. Active, accepted equipment with an active grant can receive support. Recent recovery with a valid grant defers. Support is evidence of a relationship, never authorization or proof of the operator's intent.
4. Recompute from the selected snapshot in whole-second cohorts. A first observation has no strictly earlier signed login for that principal and service. Earlier enrollment may still exist. This is a fixed rule system. The frozen 0.8 neural ensemble supplies the matched behavioral baseline.

The independent [WebAuthn check](../lab/contact_vectors.py) reads pinned literal data from [Yubico's published fixtures](https://github.com/Yubico/python-fido2/blob/5a743ad9d3fe749cbe5db16a7a40ee773283af76/tests/test_attestation.py) without executing downloaded code. Using python-fido2 2.3.0, TPM, FIDO U2F, packed and Apple fixtures verified with the provided client hashes. All four rejected changed hashes. [Results](contact-vectors.json). This checks attestation statements and supplied chain links where present. It does not establish a live ceremony, trusted manufacturer roots, origin policy or present hardware health. No fixture provisions a collector. The [WebAuthn specification](https://www.w3.org/TR/webauthn-3/) describes the broader ceremony.

## Signed mechanisms

[Simulation and evaluation](../lab/contact_signed.py) used fresh keys per site and 2,000 distinct accounts per scenario. Every event is a first observation. The 0.8 ensemble saw none of these generated events during training. The same simulator creates all four environments. Their signatures are real, their device appraisals, relationship records and incident labels are simulated. These trials test mechanism behavior under stated assumptions. They cannot validate real-world accuracy.

| Scenario | 0.8 hits | 0.9 hits / marked | Recall | False alerts | Background rate | Undecided | Marked but supported |
|---|---:|---:|---:|---:|---:|---:|---:|
| Managed fleet | 6 | 107 / 143 | 74.83% | 19 | 1.02% | 116 | 5 |
| Shared workshop | 8 | 111 / 163 | 68.10% | 16 | 0.87% | 159 | 22 |
| Interrupted feeds | 3 | 62 / 165 | 37.58% | 9 | 0.49% | 1,007 | 17 |
| Mostly valid grants | 5 | 22 / 169 | 13.02% | 9 | 0.49% | 114 | 134 |

[Original results](contact-signed.json) include per-reason counts, marginal Wilson intervals and ablations. The managed fleet produced 25 hits using signed negative appraisals alone, 45 adding revocations and 107 with the full relationship rules. The partial screens defer all cases without a negative finding. Their decision coverage differs. The full policy defers when a required channel is unavailable, even if an isolated source would have flagged.

Incident prevalence is sampled at 8%. The four scenarios use shared-device probabilities of 5%, 80%, 40% and 15%. Their probabilities of incomplete or stale claims are 2%, 4%, 48% and 2%. The probabilities of generating an apparently normal incident before outage substitution are 5%, 12%, 15% and 85%. Other incident manifestations are sampled from failed appraisal, revocation, unassigned recovery, absent enrollment and expired access. Some ordinary cases also show negative signals. The generator deliberately creates features the policy understands. The comparison measures what information the additional sources can supply in this model.

[Three subsequent seeds per environment](contact-repeat.json) add 24,000 signed logins. Managed recall ranged from 68.94% to 76.35%, workshop from 61.58% to 65.19%, interrupted from 31.45% to 39.51% and valid grants from 10.69% to 15.62%. None achieved the [protocol](contact-protocol.md) requirement of 80% recall and at most 1% background alerts.

### How much can a different threshold recover?

After the primary experiment we computed an optimistic in-sample bound. Group records by available evidence stage, reason, appraisal, enrollment state, grant type, recent recovery, change count and whether binding age is under a day. Give an oracle the true positive and background counts in each cell. Rank cells by positive-to-background ratio, take pure positive cells first, and allow a fractional final cell to use exactly 1% of the background budget where possible. This maximizes expected in-sample hits among randomized policies acting identically on identical summaries. It uses labels only for this diagnostic.

In the valid-grant experiment, 161 of 169 marked logins shared a cell with ordinary logins. The optimistic bound was **16.58% recall**. The corresponding figures were 94.17% for managed, 82.96% for workshop and 42.94% for interrupted. These figures concern this particular discretization and finite sample. They say nothing about the ceiling with new evidence, better measurement or a different population. No oracle thresholds enter Studio decisions.

## Independent public inputs

[Input manifest](contact-sources.json) · [Reader](../lab/contact_data.py) · [Evaluation](../lab/contact_public.py) · [Results](contact-public.json)

We fixed the screens before computing metrics. The six previously unused third-party publications contain 1,166,630 evaluated records across different tasks. They are synthetic, with BAF derived from real account applications. None provide the signed four-source chain. Native coverage is zero on all six. The proxy screens are separate, unsigned analyses. All six publications are now development data.

| Login publication | All observations | First observations | 0.8 first hits | Proxy first hits | First false alerts |
|---|---:|---:|---:|---:|---:|
| [Account directory](https://github.com/shravyatgowda/user-behavior-anomaly-detection-fraud-project) | 60,050 | 5,000 | 0 / 3 | 3 / 3 | 284 |
| [ATO Investigator](https://github.com/naspter333/ato_investigator) | 936 | 80 | 0 / 12 | 0 / 12 | 0 |
| [AI Risk Manager](https://github.com/Vikaskum77/AI-Risk-Manager) | 2,000 | 599 | 0 / 68 | 0 / 68 | 0 |

The proxy flags either a prior device record under 24 hours old plus country disagreement, or three other previously observed accounts on the device. Investigator only supports the second condition. Manager has device categories, so the proxy withheld every decision. The directory generator assigns attack timestamps two minutes after the login and deliberately injects new devices with country changes. The generator was inspected to establish the label join. Signup dates and device records must predate login. No future traffic, success field or attack descriptor feeds the scorer.

**Why the three hits cannot validate the model.** Just three of 5,000 first observations had a matching earlier device record. The recent-device diagnostic caught all three and abstained on 4,997. Device sharing alone generated all 284 false alerts. The combined rule achieved 1.05% precision and a 5.68% background rate. Any claim of perfect detection based on this generator would be misleading.

Additional proxy checks exposed insufficient input variation. The [health-record study](https://www.kaggle.com/datasets/kashishmudliar/healthcare-ehr-access-logs-insider-threat-dataset) found no role or department mismatches in 77 eligible profiles among 150 first accesses. The [payment test interval](https://www.kaggle.com/datasets/rohit8527kmr7518/digital-payment-fraud-detection-benchmark) had 36,701 first observations and no accounts under one day old. The [BAF Base sample](https://www.kaggle.com/datasets/sgpjesus/bank-account-fraud-dataset-neurips-2022) had at most two device-associated emails against the predeclared threshold of three. None of these screens produced a hit. They concern different labels and should never be pooled into a login detection score.

## Reproduction

Use a separate environment if Studio is running. The bundled reports work offline. Fetching the pinned datasets and WebAuthn fixtures needs internet access. Allow about 500 MB of temporary disk space beyond the dependencies. The signed simulations generate new ephemeral keys and one-use challenges. Aggregate results are deterministic on the tested environment.

```powershell
uv sync --locked --group research
.venv\Scripts\python -m lab.contact_data
.venv\Scripts\python -m lab.contact_public
.venv\Scripts\python -m lab.contact_vectors
.venv\Scripts\python -m lab.contact_signed
.venv\Scripts\python -m lab.contact_repeat
.venv\Scripts\python -m pytest -q
npm --prefix studio ci
npm --prefix studio run build
```

With Chromium, Playwright and Studio running locally on port 8731, run `python -m lab.contact_smoke`. For a private external test see [native field evaluation](../INSTALLATION.md#first-contact-replay). A fresh independent site with signed context and complete adjudication remains necessary. Prioritize independently confirmed user intent on valid-grant incidents, normal shared-device access and recovery. Measure the friction and workload of any further check.
