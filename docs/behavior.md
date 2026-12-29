# Identity behavior across environments

**Preview 0.4 decision** • Keep models in shadow mode. No frozen detector reached 80% recall at 1% background flags or better on both sites. None of the exploratory methods met that target either. The signed graph is useful for reviewing associations. A link cannot establish intent or unauthorized impact.

[Pre-scoring protocol](behavior-protocol.md) · [Source versions, ranges and hashes](identity-sources.json) · [Annotation coverage](identity-coverage.json) · [Frozen metrics](behavior-results.json) · [Adaptive diagnostics](behavior-online.json)

## Research translated into tests

- [PIDSBench, December 2026](https://arxiv.org/abs/2612.12181) examines misleading provenance evaluation, context-free shortcuts and alert timing. We included a marginal baseline, exact-match coverage and time to the first flagged marked event per account.
- [Self-Supervised Open-Set Network Intrusion Detection, December 2026](https://arxiv.org/abs/2612.25874) reports a gap between ranking and threshold performance. We measure average precision separately from workload at predetermined thresholds.
- [ST-GAT, November 2026](https://arxiv.org/abs/2611.19109) and [Timestamp-Aware Spatio-Temporal Graph Contrastive Learning, June 2026](https://arxiv.org/abs/2606.17109) motivated explicitly time-bounded graph updates. Context windows can share past events, but earlier predictions cannot read later observations or fitted target statistics.
- [Time-aware subgraph classification on authentication logs](https://arxiv.org/abs/2411.10279) motivated explicit relationships between accounts and devices. Hellix implements a small causal graph and sequence baselines. These are independent experiments inspired by the papers, without attempts to reproduce their reported scores.

## What was held out

The [CERT r4.2 logons](https://doi.org/10.1184/R1/12841247.v1) are synthetic and include simulated insider behavior. Treat them as a self-supervised training stream with possible contamination. The first 376,446 account-seconds fit the detectors. A later 94,144 set frozen cutoffs. No target-specific identifiers, labels or target weights were used in fitting. The external streams start from empty history. The original SIH CSVs have no role in this experiment.

| Evaluation | Input | Account-seconds | First observations | Primary marks |
| --- | ---: | ---: | ---: | ---: |
| LANL enterprise | 19,374,688 authentication rows | 4,383,570 | 12,985 | 261 across 45 accounts |
| Norwegian RBA | 2,234,600 login rows | 2,109,343 | 662,881 | 22 across 22 accounts |

[LANL 2015](https://csr.lanl.gov/data/cyber1/) supplies de-identified authentication logs and a separate set of known red-team events. We selected the 24-hour interval with the most listed annotations to increase support. This enriches the cohort and prevents claims about average daily performance. Restricting source users to U-number accounts excluded 12,368,701 rows. The exact join requires second, source account including namespace, source computer and destination computer. Of 273 annotations, 261 matched. All 12 unmatched annotations had a user-time match and none had the same device pair at that second. Relaxing the join would introduce unverifiable attribution. The raw destination only serves the annotation join.

The [Norwegian RBA dataset](https://www.kaggle.com/datasets/dasgroup/rba-dataset) synthesizes features from large-scale SSO activity described by [Wiefling et al.](https://doi.org/10.1145/3546069). Its authors caution against production use. We read complete lines in a fixed 640 MiB prefix. This is a convenience sample with sparse labels. The takeover indicator is primary. The separate IP-reputation field provides a secondary comparison only. These sites differ in task, origin semantics, instrumentation and prevalence. Their results cannot be pooled into one accuracy claim.

## Models and leakage controls

One observation groups an account's activity in a single second. Group all its origins and take the union of labels for evaluation. Score the entire second before mutating identity history. Track prior account–origin edges and whether another identity has used an origin. Account and origin strings are opaque lookup keys. The model receives an 18-state vocabulary, comprising two first-observation states and 16 combinations of time gap, novelty and sharing. Time gaps are at most 60 seconds, up to an hour, up to one day and longer. Neither outcome nor absolute time enters the predictor.

A binary new-link baseline, smoothed marginal frequency and first-order Markov model share the same stream with a causal GRU. The GRU uses eight prior symbols, a separate pad symbol, 12-dimensional embeddings, 24 hidden units and a linear next-token head. Train for five epochs with AdamW, seed 17. The probability models score negative log likelihood in nats. Thresholds strictly exceed the higher-method 99th percentile of the CERT calibration scores. The binary baseline ties at its maximum and cannot issue an alert at that threshold. The portable NumPy runtime matched the trained PyTorch logits within 0.000002 on the checked calibration subset. Two training runs produced the same local weight digest. Runtime inference loads numerical arrays without pickle and checks the local manifest. The digest detects inconsistency, with no claim of publisher authentication.

### Frozen results

Background flags are the fraction of observations **without** a primary mark that would be flagged. Unmarked activity may include undetected attacks. Treat this as review volume. The first two counts show marked observations found.

| Detector | LANL / 261 | LANL background | RBA / 22 | RBA background |
| --- | ---: | ---: | ---: | ---: |
| New link | 0 | 0% | 0 | 0% |
| Frequency | 157 | 92.67% | 21 | 81.61% |
| Markov chain | 18 | 9.93% | 4 | 11.32% |
| GRU | 144 | 91.95% | 6 | 55.11% |

The GRU flagged a marked event for 37 of 45 LANL accounts, with zero median seconds from the first mark among accounts it detected. It also flagged more than four million background observations. The Markov model reached 14 accounts with a 579 second median delay among those detected. Neither is suitable for paging analysts.

In RBA, 15 of the 22 marks were first observations for their accounts. The GRU missed all 15. It found six of the seven remaining marks at an 80.36% background flag rate among returning accounts. Small counts make estimates unstable. A first observed event can occur after substantial activity outside the selected interval.

### Exploratory reuse of the external sites

After observing the first transfer failure, we tested online adaptation without label inputs. Transition counts and empirical 99th percentiles update from completed hours only. Before 1,000 past observations are available, abstain. Observations in this waiting period count in evaluation. The first 125,441 LANL and 1,166 RBA observations were ineligible to alert. Neither period contained primary marks. Graph features update after every timestamp group.

| Online detector | LANL / 261 | LANL background | RBA / 22 | RBA background |
| --- | ---: | ---: | ---: | ---: |
| Local transitions | 33 | 1.25% | 1 | 1.01% |
| Distinct accounts previously sharing a new origin | 0 | 0.87% | 0 | 3.31% |
| Edge familiarity | 31 | 1.39% | 0 | 1.40% |

Edge familiarity contrasts how active the two endpoints have been with how frequently they have appeared together. Specifically, divide the product of their prior activity counts by the product of their distinct-neighbor counts and the square of their shared edge count. Add one to each count before division. Take log1p of the maximum ratio over current origins. LANL average precision rose to 0.004392 against prevalence 0.00005954. At the hourly threshold only 31 of 61,042 flags matched marks. The same score missed all RBA marks at its threshold. These exploratory findings require new independent sites before drawing conclusions about generalization.

## Reproduce locally

Use a separate research environment when the Studio server is running. The fetcher retrieves about 2.05 GB of bounded byte ranges from pinned mirrors. Allow extra working space and memory for Python. Keep logs and models in ignored .hellix/ and check source terms before sharing data. Program code in these datasets is never executed.

```powershell
uv sync --locked --group research --group training
$env:OPENBLAS_NUM_THREADS = '1'
.venv\Scripts\python -m lab.identity_data
.venv\Scripts\python -m lab.identity_audit
.venv\Scripts\python -m lab.behavior
.venv\Scripts\python -m lab.online
npm --prefix studio run build
```

Use lab.behavior --fit-only to regenerate local weights after fetching. Restart the local API to pick up weights. Studio has a separate signed synthetic sample. **Import evidence → Identity sample** loads it. **Research lab → Behavior** displays these aggregate results even without model files.

## Next experiment

Reserve future sites before changing the feature set again. Obtain approved, pseudonymous identity histories with a pre-evaluation warm-up interval, device stability indicators, authentication results, independent incident adjudication and service boundaries. Evaluate first-seen accounts separately. Compare a frozen model, earlier-only adaptation and an abstaining cold-start rule against a fixed review budget per service-day. Measure label coverage, time to first supported lead, distinct investigations and analyst-reviewed precision. An anomalous event can suggest an investigation. It cannot supply a missing signed record.
