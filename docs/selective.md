# When does another check help? · Hellix 0.7

**Decision. Keep the detector in shadow mode.** Verification improved detection in a controlled simulation when the verifier worked as assumed. On external login proxies, the same idea missed almost every marked first observation. Two disjoint sets of real organizations showed that evidence allocation can improve triage under some conditions. Neither established the login release criteria of 80% recall with at most 1% of background events flagged at every site.

Open **Research lab → Selective verification** to compare policies and export the reports. **Replay verification** loads four signed first logins. CHECK-4 receives a conflicting possession check, CHECK-3 has no reply, CHECK-2 remains uncertain after a consistent reply and CHECK-1 needs no additional check under the model. Every case verdict stays inconclusive.

## What was held out

The [protocol](select-protocol.md) specifies two separately frozen organization tests, an external login replay and a native signed stress experiment. The [manifest](select-sources.json) records input URLs, sizes and SHA-256 checksums. These studies have different labels, budgets and estimators. Do not combine their metrics. Here, cold start can mean an organization's first observed incident or an account's first observed login. Observation boundaries may omit prior history.

### Real security incident triage

[Scott Freitas, Jovan Kalajdjieski, Amir Gharib and Robert McCann, AI-Driven Guided Response for Security Operation Centers with Microsoft Copilot for Security, WWW Companion 2025](https://doi.org/10.1145/3701716.3715209) describes [Microsoft GUIDE](https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction). We used the v2 incident tables under [CDLA-Permissive 2.0](https://cdla.dev/permissive-2-0/). Analysts assigned incident grades. We treat TruePositive as positive and both FalsePositive and BenignPositive as background. The customer identifiers are anonymized. Released timestamps contain noise. The first recorded alert may differ from the actual first alert.

Each incident contributes one row. The observation is the first alert ordered by published timestamp and alert ID, with evidence from that alert only. Outcomes, actions, final verdicts and analyst judgments never enter predictive features. No user, IP or device IDs are predictors. A check means revealing masked evidence already in the archive. We cannot assume it would have been available during a live login.

| Experiment | Held-out sites | Incidents | Checks | Hits / positives | Recall | Background flagged |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Initial, random | 862 | 67,246 | 13,141 | 183 / 14,715 | 1.24% | 0.14% |
| Initial, entropy | 862 | 67,246 | 13,141 | 310 / 14,715 | 2.11% | 0.29% |
| Initial, expected value | 862 | 67,246 | 13,141 | 412 / 14,715 | 2.80% | 0.24% |
| Follow-up, random | 1,319 | 2,509 | 87 | 52 / 423 | 12.29% | 1.77% |
| Follow-up, entropy | 1,319 | 2,509 | 87 | 65 / 423 | 15.37% | 2.40% |
| Follow-up, expected value | 1,319 | 2,509 | 87 | 64 / 423 | 15.13% | 2.40% |

**Initial design.** We repartitioned the released GUIDE_Test table by organization. This is a custom transfer study, separate from the official benchmark. The 4,147,992 evidence rows yielded 303,220 incidents. We fitted on 2,664 organizations and calibrated on 874 others. A smoothed frequency model sees only the alert category before selecting a detector lookup or an entity summary. A category gets ten prior observations at the overall rate and a lookup gets twenty at its category rate. The method estimates the reduction in equal-cost classification error, then ranks the site's queue. The same channel choice applies across ranking policies. [Code](../lab/select_guide.py) and [report](select-guide.json).

The initial value policy found 12 of 172 marked first incidents. Only 2 of 291 sites with both classes met the numerical screen. The Brier loss difference against random was −0.00509, with a paired 95% organization-bootstrap interval of −0.01178 to +0.00173. Against no reads the difference was +0.00032. A lower loss is better. More hits under policy-specific thresholds do not establish a reliable improvement in probability quality.

**Follow-up design.** After inspecting that result, we reused the initial organizations for development and excluded every one of them from GUIDE_Train before filtering on grade. This left 27,281 evidence rows from 1,319 new organizations. We fitted LightGBM models with and without evidence composition. Both see category, detector identifier and hour. The second sees counts of evidence types and roles. Each site's per-incident weight scales with the inverse square root of its size. We estimated evidence benefit on a separate development partition from paired squared error reductions by detector and risk decile, shrunk with forty observations of global benefit. The former 862 test sites became calibration sites for this second model. [Code](../lab/select_transfer.py) and [report](select-transfer.json).

On that second holdout the value policy found 34 of 197 marked first incidents. Of the 72 sites with both classes, nine passed the numerical screen. The two holdout estimates cannot be interpreted as a before-and-after model improvement because the populations differ.

**Small-site effect.** The fixed 20% budget rounds down per site. In the second holdout 1,238 organizations had fewer than five incidents. A diagnostic reusing these cases allowed a single pooled budget and used 501 reads. It flagged 70 of 423 positives and 46 background cases. The reads went to 301 organizations. This changes which sites can receive attention and requires separate validation.

**How uncertain were the decisions?** Each policy has its own calibration cutoff, strictly exceeding the 99th background percentile. Separately, class-conditional split conformal prediction uses absolute error as nonconformity, counts ties conservatively and includes a class when its p-value exceeds 0.10. A set with neither or both labels leaves the decision open. On the initial holdout the value policy attained 93.29% overall set coverage but only 77.83% for true positives. It returned both labels for 48,550 incidents. The 18,696 single-label decisions had 24.12% error. On the follow-up, true-positive coverage was 90.31% and 1,676 of 2,509 sets contained both labels. The alert cutoff and prediction sets answer different questions. Set coverage cannot substitute for recall. These empirical results carry no coverage guarantee on a shifted site.

### External login replay

We froze feature and reply mappings before measuring the label relationships. Each account uses strictly earlier timestamps within its publication. The two-percent prior, time and place adjustments and assumed response likelihoods are hypotheses listed in the [protocol](select-protocol.md). They have no target calibration. The retrieval budget is 20% of the full stream. First appearances are reported as a slice of that allocation. These are offline queues with knowledge of all initial scores, so their budgets cannot be interpreted as an online guarantee.

| Publication | Rows used | Marked first observations found | All marked rows found |
| --- | ---: | ---: | ---: |
| [FinnGen FSLAD-2025](https://github.com/school-of-software/finngen-synthetic-login-dataset) | 48,711 | 25 / 3,595 | 25 / 3,595 |
| [AnomX](https://github.com/kabirmore-ship-it/AnomX) | 3,320 | 0 / 90 | 6 / 702 |
| [Benjamin Brady, behavioral anomaly detection](https://github.com/BenBrady1/Behavioral_Anomaly_detection) | 3,100 | No marked rows | 18 / 100 |
| [Identity theft and spoofing risk analysis](https://github.com/premashtekar/Identity-Theft-Spoofing-Risk-Analysis-Project---L1) | 5,801 | No marked rows | No marked rows |

Every FinnGen user hash was unique. The value policy read 9,742 challenge fields and flagged 322 rows. Random retrieval found 26 marked events. Even revealing all challenge outcomes found just 116 marked events. No denial or failed challenge should be treated as proof of compromise. The AnomX outcome is after the login decision. Brady's typed-speed field is an observational proxy. The trusted-device file contains only unmarked observations and produced 79 background flags overall. None of these publications supplies independently authenticated collector replies with prospectively adjudicated first-login attacks. [Replay code](../lab/select_logins.py) and [all cohorts](select-logins.json).

### Signed first-login simulation

The [native model](../hellix/uncertainty.py) takes the pooled 0.6 context score and calibrates five bands on the chronological calibration tails of the three old simulations. It uses Laplace-smoothed incident frequencies and the envelope of per-setting Wilson intervals. These ranges show sensitivity to the simulated environments. They are neither individual confidence bounds nor a validated estimate of attack probability at an external organization. Missing required context, unknown posture fields, a returning account or fewer than 30 calibration examples prevents a selective estimate.

For each eligible login Hellix computes binary entropy and the [expected reduction in classification error](../hellix/selective.py) for possession and inventory verification. It selects the larger gain and recommends retrieval above one percentage point. A lower bound of at least 50% suggests review. An upper bound below 5% means low signal. All other ranges remain undecided. A signed reply updates the point and the range endpoints through Bayes' rule. The method assumes the response rates transfer and does not model dependence between the check and initial features.

| Simulation on the same 2,000 accounts | Checks | Usable replies | Hits / 139 | Background flags | Undecided |
| --- | ---: | ---: | ---: | ---: | ---: |
| No requests | 0 | 0 | 45 | 0 | 653 |
| Random, assumed quality | 370 | 360 | 57 | 0 | 558 |
| Entropy, assumed quality | 370 | 345 | 99 | 0 | 370 |
| Value, assumed quality | 370 | 342 | 103 | 0 | 373 |
| Value, degraded quality | 370 | 256 | 78 | 29 | 457 |
| Value, missing replies | 370 | 0 | 45 | 0 | 653 |

The generator uses a new workforce mixture and seed 910. Of 2,000 records, 1,850 qualified. The 20% budget applies to these 1,850. Full budget still skips checks with modeled value at or below the minimum. Assumed conflict rates for marked/background activity are 94%/0.8% for possession and 76%/0.2% for inventory. Assumed availability is 91% for possession, reduced to 55% with a weak factor, and 98% for inventory. The degraded run changes the generator to 45%/15% and 70% availability while leaving the model frozen. The expected-quality run generates replies from the same assumptions used in scoring, making it deliberately favorable. No evidence of real verifier performance follows from that run. [Calibration card](select-card.json), [stress test](../lab/select_signed.py) and [results](select-signed.json).

## Fourth collector

Keep the [0.6 collector contract](context.md#collector-contract). An additional local pin with source `Verification` must use the same service and a fourth independent administrative domain and key. The producer creates an optional [CheckAssertion](../hellix/schema.py) with method `possession` or `inventory` and result `consistent`, `conflict` or `unavailable`. It signs through `sign_context` using the original unique request binding. The authorization producer includes this as `check` before signing the complete decision.

The supplemental observation must follow both context issuances and precede the authorization decision, with valid timestamps and freshness. Different methods, incorrect bindings, stale observations, shared domains and absent responses cannot update a valid prior. Invalidating the outer authorization signature makes the record ineligible. Upstream issuers are responsible for source integrity, non-reuse of unique request identifiers and key management. No prompt, identity provider call, automated clearance or enforcement action occurs. Studio shows the single-record recommendation using available evidence. The offline benchmark imposes the additional queue budget.

For prospective replay use a single service of at most 10,000 native login observations and a separate JSON object mapping each event ID to an independently adjudicated integer zero or one. The CLI requires an authentic signed outer record and a principal and origin. Label all records independently of selection. It cannot reconstruct a reply that was never collected. Capture response availability, latency, workload and consent at new sites. Study unselected cases through independent adjudication to avoid verification bias.

## Reproduction

From the repository root with the [0.5 frozen graph](inductive.md#reproduction) installed, use a separate environment or stop Studio before syncing. Allow several GB of temporary storage for the local GUIDE queries. Input data stays under ignored `.hellix/select/`. The UI needs only bundled reports and the calibration card.

```powershell
uv sync --locked --group research --group training
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python -m lab.select_data
.venv\Scripts\python -m lab.select_fit
.venv\Scripts\python -m lab.select_signed
.venv\Scripts\python -m lab.select_logins
.venv\Scripts\python -m lab.select_guide
.venv\Scripts\python -m lab.select_transfer
.venv\Scripts\python -m pytest -q
npm --prefix studio run build
```

With Chromium installed and Studio running, run `python -m lab.select_smoke`. To evaluate a new signed site locally use `.venv\Scripts\python -m lab.select_signed --site .hellix/site.jsonl .hellix/adjudications.json`. This command prints aggregates. Reserve new sites for the next prospective test.

## Research informing the design

- [Yang et al., December 2026](https://arxiv.org/abs/2612.09562) distinguish uncertainty from the expected benefit of an additional measurement and study misspecified measurement quality. We compared entropy, estimated value, risk and random assignment, including degraded responses.
- [Ombiro, December 2026](https://arxiv.org/abs/2612.09077) separates authentication friction from security performance. We record requests, replies, misses and background flags independently.
- [pcpbench, December 2026](https://arxiv.org/abs/2612.00905) investigates per-class coverage under shift. We expose true-positive coverage, set sizes and error on single-label predictions alongside the pooled metric.
- [Khadka and Das, May 2026](https://arxiv.org/abs/2605.02979) describe cost-sensitive adaptive authentication. Our current equal-error utility is a research simplification. Operational costs require local estimates.

These are independent implementations and hypotheses. All evaluated publications and simulation settings are now development material.
