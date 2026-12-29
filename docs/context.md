# Verified login context · Hellix 0.6

**Decision. Keep every candidate in research mode.** Hellix can score a first login with independent, fresh directory and device claims even when neither endpoint has a history. We could not demonstrate reliable cold-start attack detection at the required workload. None of the four previously unused publications contained independently signed claims together with adjudicated attack outcomes. A verified signature authenticates a collector's statement. A misconfigured or compromised source can still be wrong.

In Studio choose **Research lab → Verified context → Replay signed login**. LOGIN-4 shows the two contributions to a three-point score. LOGIN-2 has a stale device report. Compare LOGIN-3 to LOGIN-1 to see how sharing enters the explanation. These examples use isolated demonstration keys. All four decisions remain inconclusive.

## Findings on held-out public sources

The [protocol](context-protocol.md) fixes scope, cutoffs and comparisons. We inspected field formats before scoring. These sources were absent from the 0.5 training and evaluation streams. No test labels are used to train the graph or set the rules. Each site starts empty, processes observations in time order and commits tied observations together. We used 227,594 rows across four distinct tasks. The tasks have different endpoints and labels, so pooling their detection rates would be misleading.

| External source | Cohort | Frozen context + graph | What it establishes |
| --- | --- | --- | --- |
| [Database login anomaly](https://www.kaggle.com/datasets/ak170577/db-login-anomaly) | 796 first observations out of 1,550 | 0 / 365 marked, 0 flags on the first slice | Role and IP sharing gave little separation. There was no account age or evidence of enrollment. Collection provenance is uncertain. |
| [Karanam Shrivasta, Login Fraud Detection](https://www.kaggle.com/datasets/karanamshrivasta/login-fraud-detection-dataset) | 450 synthetic sessions | 10 / 180 marked, 0 / 270 background flagged | No account identifier. This forces a lack of personal history. Fingerprint match is a synthetic proxy. Educational research use only. |
| [Mayor Gallego et al., IAM-UEBA v1](https://zenodo.org/records/22871318) | 21,743 first observations among 74,482 login portal successes | 187 first observations flagged, 1,839 overall | 21,736 first observations had a prior creation record. This provides context availability and review volume only. The source has no incident labels. |
| [Fraud ecommerce](https://www.kaggle.com/datasets/vbinh002/fraud-ecommerce) | 151,112 purchases | 7,640 / 14,151 marked, 769 background flags | Different prediction task. Signup time and prior device sharing yielded 53.99% recall with 0.56% of background flagged. |

The [source manifest](context-sources.json) pins bytes and URLs. IAM-UEBA is distributed under CC BY 4.0. We selected successful login portal events, linked strictly earlier account creation records by the supplied typed tokens and invalidated them on deletion. We used the OS family as a frequency group and counted browser availability (74,467). The original data spans 2,184,272 records. No re-identification was attempted. Follow source-specific terms before downloading. No raw datasets are included in the repository.

### What changed when we added context?

- The graph scored 47 of 796 first database observations. Context scored all 796. Both missed every marked first observation. Of the 365 marked rows, 353 concerned non-DBA accounts. A privilege indicator can describe potential consequence without predicting incident likelihood.
- On synthetic login sessions the frozen graph abstained throughout. Average precision on the whole sample was 0.814 for the fingerprint proxy and 0.824 with age added. The three-point cutoff found only 5.56% of marked sessions (descriptive 95% interval 3.05–9.92%). The zero observed background flags are based on only 270 examples.
- On purchases, account age alone captured 7,600 marks with zero background flags. Adding sharing found just 40 more at the cost of 769 extra background flags. The graph's conditional average precision of 0.946 covered only 13,156 of 151,112 purchases. The age shortcut and different task make this poor evidence of general login protection.
- On the IAM archive 0.86% of first observations triggered the combined rule. A popular network address can represent many legitimate users. Treating every flagged row as an attack or every successful login as benign would fabricate labels.

[Full external results](context-results.json) include all observations, first-timestamp slices where identifiable, method-specific coverage, conditional average precision, hits and review load. A missing value means insufficient support. Intervals use the Wilson method without accounting for dependence between events. One account can contribute several rows at its first timestamp. The session-only dataset never receives an artificial first-account denominator.

## Signed stress tests

These tests exercise the real validation and scoring code on locally generated records. No public data was signed to simulate independent provenance. A generator samples a hidden incident indicator, then draws context with scenario-dependent probabilities. All login outcomes are allowances. Each simulated service gets three ephemeral signing keys. Missing and stale device claims prevent scoring and remain in recall denominators.

The [office model](signed-stress.json) is logistic regression fitted on the first 3,000 office logins with a 1,000-row chronological calibration tail. Of these, 2,782 training records and 847 calibration background records were eligible. The input vector is one-day age, one-minute age, privilege, weak factor, device mismatch, unmanaged, noncompliant, other principals capped at five, graph availability and frozen graph surprise. Coefficients and cutoff use logit units. Held-out shared workstations yielded 86.84% recall but 56.98% of background flagged. Shared terminals created legitimately high peer counts.

For a follow-up we promoted the initial office, remote and shared settings to development, removed the last three inputs, pooled the training prefixes and selected the maximum of the three eligible background 99th percentiles. We changed both features and calibration, so this experiment cannot identify which change explains the difference. [Follow-up results](context-transfer.json) use new draws from the same simulator, each with 2,000 first logins.

| Signed simulation | Office recall | Office background flagged | Pooled recall | Pooled background flagged |
| --- | ---: | ---: | ---: | ---: |
| Branch | 87.26% | 28.21% | 67 / 157 (42.68%) | 2 / 1,843 (0.11%) |
| Mobile | 79.43% | 12.05% | 80 / 175 (45.71%) | 11 / 1,825 (0.60%) |
| Enrolled-device negative control | 0% | 0.71% | 0 / 164 | 0% |

The negative control deliberately gives both classes identical observable distributions. This checks whether the pipeline invents discrimination from identifiers, labels or hidden future information. A repeatable security claim needs independent evidence that actually changes with the incident. These simulations cannot demonstrate performance in an external organization.

## Research behind the experiments

- [Ombiro, Friction Control for Risk-Based Authentication, December 2026 preprint](https://arxiv.org/abs/2612.09077) distinguishes holding a challenge budget from actual detection. We report recall and background flags together and keep the decision threshold frozen on the target site.
- [Context-aware and adaptive multi-factor authentication model, July 2026](https://doi.org/10.1016/j.jisa.2026.104508) examines factor trust and source devices. We separate identity, factor and device evidence and check its timing before scoring.
- [Campus ZTNA study, November 2026](https://www.mdpi.com/2076-3417/16/22/11157) describes the limitations of operational proxy labels. We leave incident metrics undefined on the observational IAM archive.
- [F-RBA](https://arxiv.org/abs/2412.12324) explores sharing learned information for new users. We compared a single development setting with pooled local simulations. We did not implement federation.
- [NIST SP 800-63B-4](https://csrc.nist.gov/pubs/sp/800/63/b/4/final) provides the authentication assurance reference. Our factor categories are local research descriptors and do not assign an authenticator assurance level.

These design choices are our own. The experiments do not reproduce the cited papers' numbers.

## Collector contract

Configure three distinct Ed25519 public keys in the [local registry](verification.md#collectors) with source names `Authorization`, `Directory` and `Device`, distinct administrative domains and the same service. Public keys embedded in uploads cannot configure trust. Keep private keys at the producers. Use the [signed example](../bench/context.jsonl) only under demo trust.

1. Allocate a unique event ID, transaction and trace before the decision. Bind the service, principal, operation `login` and a stable pseudonymous device origin. Each collector independently checks these bindings against its own source. Never infer device ownership from a shared IP.
2. The directory producer supplies a [DirectoryAssertion](../hellix/schema.py) containing account creation time, privilege and factor category available before the decision. The device producer supplies a [DeviceAssertion](../hellix/schema.py) with binding status and optional managed and compliant booleans. Unknown device binding with no posture is insufficient.
3. Each producer calls `sign_context(request, assertion, sign_callback)` from [collector.py](../hellix/collector.py) using its own key. The domain-separated message includes the request binding, role, issuer, assertion fields and timing. Each observation must be no more than five minutes old. Require observed ≤ issued < decision < expiry and account creation ≤ directory observation. The check uses event time for historical replay.
4. The authorization producer adds the returned assertions as `directory` and `device`, records the actual allowance or denial and decision timestamp, then calls `attest(event, issuer, sign_callback)` over the whole event. Preserve the original signed JSON Lines for evaluation. Signatures authenticate reported fields and times. Clock integrity, immutable request IDs, correct source mapping, secure key storage and trustworthy device enrollment are upstream responsibilities. There is no hardware attestation service, key-revocation service or global replay cache in this preview.
5. [Scoring](../hellix/context.py) only uses complete verified claims. First appearance uses earlier verified authorization history, even if context was missing. Other-account counts require earlier fully verified context in the same service. The exact graph term can use prior verified authorization records. Group fallback never counts as a device-specific graph flag. Without graph weights the context terms remain available and the graph term is omitted. The point score is explanatory and has no effect on the case verdict, ordering or enforcement. Both trained models are offline research comparators.

## Reproduction and prospective evaluation

Install the locked research environment and generate the [0.5 graph weights](inductive.md#reproduction) with `lab.identity_data` and `lab.inductive_train`. From the repository root run the following in PowerShell.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python -m lab.context_data
.venv\Scripts\python -m lab.context_eval
.venv\Scripts\python -m lab.signed_stress
.venv\Scripts\python -m lab.context_transfer
.venv\Scripts\python -m pytest -q
npm --prefix studio run build
```

Start the server as in the [README](../README.md). With Playwright installed, run `python -m lab.context_smoke`. Reports are bundled into Studio at build time.

For a new site use the [offline replay harness](../lab/signed_replay.py) with one service per file, up to 10,000 login observations per snapshot. Supply a separate independently adjudicated JSON object mapping every event ID to integer 0 or 1. Missing and duplicate adjudications fail validation. The operator is responsible for label provenance. Keep labels and raw data private.

```powershell
.venv\Scripts\python -m lab.signed_replay .hellix/site.jsonl .hellix/adjudications.json
```

Report the observation interval, truncation, unsupported records and missing context. Reset state between sites. Splitting a single site into separate snapshots restarts history and can inflate apparent cold starts. Use an independently reviewed prospective cohort before considering release. Require at least 80% recall and at most 1% background flags for both the overall and first-observation cohorts at every site. Treat these four public sources as development material for future work.
