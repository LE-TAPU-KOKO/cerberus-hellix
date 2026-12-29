# What can Hellix learn before an account has history?

**Preview 0.5 · December 2026 · Research only**

The temporal graph made substantially better predictions on first appearances in an observed OpenSSH log. On the independent labeled samples, surprise alone missed most marked activity. No candidate passed the [original screening rule](inductive-protocol.md). In Studio open **Research lab → Cold start** to inspect counts and cohort results, export the tables, or replay a signed login with its earlier account history withheld.

## Findings on new sources

Training used CERT, LANL and RBA. None of the following five sources supplied pretraining examples, thresholds or model selection. Each replay starts with empty node state and the same source weights. The adaptive results include learning from earlier unlabeled blocks of the same test stream. Frozen results isolate transfer with unchanged weights. Results cover **939,779 unique pair-seconds** after collapsing duplicates.

| Source | Pair-seconds | First-account rows scored / total | History loss | Frozen graph loss | Continual loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Enterprise simulation v2](https://www.kaggle.com/datasets/codewithdaniel1/synthetic-enterprise-auth-logs) | 179,990 | 420 / 498 | 0.02459 | 0.03244 | 0.02466 |
| [Linux simulation v4](https://www.kaggle.com/datasets/lnorbaci/linux-auth-log-anomalies) | 489,278 | 1 / 11,245 | 0.91394 | 0.86182 | 0.05118 |
| [Loghub OpenSSH](https://github.com/logpai/loghub/tree/master/OpenSSH) | 194,651 | 1,676 / 1,750 | 0.12286 | 0.09400 | 0.09088 |
| [JODIE Wikipedia](https://snap.stanford.edu/jodie/) | 37,764 | 2,683 / 3,233 | 0.59065 | 0.51252 | 0.47008 |
| [JODIE Reddit](https://snap.stanford.edu/jodie/) | 38,096 | 6,240 / 6,699 | 1.25681 | 1.09898 | 0.94588 |

Loss columns average negative log likelihood in nats over **all scored observations**. Lower values mean better prediction of the relation category. Graph context improved over the history ablation in four of five streams. Continual learning improved on the frozen graph in all five over the full stream. Differences are descriptive, from one seed. Repeated observations within a stream are dependent.

- **Observed log.** Of 655,147 OpenSSH lines, 197,576 matched the password-result parser. Account strings can denote invalid names. On first appearances with a known origin, history loss was 3.3877 and graph loss was 1.7621, a 48.0% reduction. Adaptation worsened this subset to 1.8367. The [archive](https://zenodo.org/records/8196385) lacks adjudicated incidents, so detection performance remains unknown.
- **Authentication simulations.** Use the enterprise malicious flag and every non-normal label from the full unbalanced Linux file. Enterprise had zero marked first-account rows. Linux had six, five with both endpoints new. No model detected a marked first appearance. The different authors and generators provide independent publications, with limited evidence about live deployments.
- **Other interactions.** Take complete rows from the first 128 MiB per JODIE stream. Treat users and items as the two endpoint types and ignore text. Platform state changes (63 Wikipedia, one Reddit) cannot validate security performance. These rows serve only as a test of interaction forecasting.

### Detection across all account histories

| Simulation | Marked | Frozen hits | Hits with local cutoffs | Continual hits | Continual recall | Continual background flags / 100k |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Enterprise | 64,858 | 0 | 506 | 449 | 0.69% | 1,025.8 |
| Linux | 39,278 | 120 | 355 | 1,010 | 2.57% | 2,742.9 |

A single marked duplicate marks its pair-second. Recall counts all misses including abstentions. Background flags divide by all unmarked rows. Average precision is conditional on having a score and both classes. Missing metrics remain null. The development screen requires at least 80% recall and at most 1% background flags on each labeled authentication site and first-account subset. Missing support fails the screen. See [all cohorts and model metadata](inductive-results.json) and [source hashes](inductive-sources.json).

### When both endpoints are new

Because the main sites yielded only six marked first appearances, we recorded a [second protocol](inductive-extension.md) before evaluating two more publications. Each graph sees earlier timestamps only. A second graph uses a broader group when neither endpoint on the primary graph has history. Rows at an account's first timestamp count individually in this study.

| Source | First appearances | Scored with peer | Scored with fallback | Marked | Frozen fallback hits | Adaptive fallback hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Synthetic login profiles](https://www.kaggle.com/datasets/mmumairkhattak/login-anomaly-dataset) | 50,000 | 49,700 | 49,985 | 4,977 | 0 | 23 |
| [Multi-cloud sessions](https://www.kaggle.com/datasets/geoffreyduru/multi-cloud-user-authentication-session-logs-data) | 447 | 0 | 435 | 76 | 0 | 0 |

The profile peer combines device type, OS, browser and country. The fallback uses device type and OS. Cloud uses IP and falls back to provider and authentication method. We processed 600 cloud sessions. Marks combine suspicious and malicious flags. Collection provenance is unclear. No generated risk fields or login outcomes entered the graph. A group match cannot establish device identity. [Results and hashes](cold-context.json) include a simple past group/hour frequency baseline. Its score uses different units so its prediction loss is omitted.

**Could a cutoff alone fix this?** A [retrospective diagnostic](cold-budget.json) counts how many marks a single descending-score cutoff per site could capture with at most 1% of all background rows flagged. Equal scores stay together. Labels enter only after scoring. Even with hindsight, the frozen fallback could reach at most 46 of 4,977 profile marks (0.92%), the continual fallback 38 and simple frequency 59. On cloud, the corresponding counts were 0, 0 and 1 of 76, with just three background flags allowed. This diagnoses ranking at this budget. It provides no deployable cutoff and makes no claim about alternative features or policies.

### Did the model forget?

The original reference loss was 0.4840 on the first 2,048 calibration rows per development source, excluding ineligible predictions. After Linux it reached 0.8640. A [follow-up replay](inductive-guard.json) constrained each proposed update on the last 512 rows per source, disjoint from that reference. It shrinks the proposal toward the frozen head until guard loss stays within 5% of its own baseline. The limit applies only to the guard sample.

On Linux, 907 of 947 updates needed adjustment. Reference loss ended at 0.5060, but background flags rose from 2.74% to 8.61% and hits fell from 1,010 to 723. Preserving prior behavior can interfere with adapting to a new site. This replay reused test streams after inspection and remains exploratory. Studio exposes the comparison under **How the model adapts**. The live shadow scores use bounded head updates without the additional retention guard.

## Design and research

- [Temporal Graph Networks](https://arxiv.org/abs/2006.10637) motivated per-node memory and temporal message passing. [ReSEAL, December 2026](https://arxiv.org/abs/2612.04371) explores efficient recency-aware graph context. Hellix uses up to six recent messages per endpoint, a learned 24-dimensional representation, attention with age decay and a latest-message path. Counts, distinct peers, time gaps, prior neighbor statistics and link recurrence supply context. The matched history ablation masks neighbor and link attributes and retrains from the same seed.
- [Vocabulary-Free Next-Event Prediction on Temporal Graphs, November 2026](https://arxiv.org/abs/2611.16063) motivated avoiding a fixed vocabulary of user IDs. IDs index local memory only. The self-supervised task predicts a repeated link or a new peer with zero, one, two to seven or eight-plus prior interactions. Each direction with history contributes equally to surprise. For a first-time account, only the origin can predict. The observed target then always corresponds to a new peer with zero history. An origin that often sees new accounts will assign low surprise regardless of intent. With neither side known, the primary graph abstains.
- [Selective learning for temporal graphs](https://arxiv.org/abs/2503.01580) highlights forgetting under evolving graphs. We measure reference loss and update only the output layer after scoring. These are original experiments inspired by the papers. The tasks, implementations and metrics differ.

The [training code](../lab/inductive_train.py) uses the first 60,000 scoped raw rows per development source through the last timestamp, chronological 80/20 splits at whole seconds, 134,006 training pair-seconds and 33,644 calibration pair-seconds. Labels are discarded before fitting. CPU PyTorch, seed 215, six AdamW epochs, batch size 1,024 and learning rate 0.006. Maximum observed NumPy logit discrepancy was below 0.000001. The [runtime](../hellix/inductive.py) scores each second before adding any of its observations.

Use strict exceedance of the maximum development 99th percentile per history cohort. Local thresholds use eight previous blocks and require 128 scores in the cohort. Blocks contain 512 edges extended through ties. A short final block updates only after its predictions. The continual head uses a step of 0.25, gradient norm cap 1, source penalty 0.04 and radius 1.5. In Studio all adaptation resets per service and snapshot. The model never supplies an impact predicate, changes case ordering or persists learned updates. The offline harness holds arrays in memory and graph indexes grow with distinct entities and links.

## Reproduction

Run in a separate environment or stop the preview before syncing dependencies. Review each source's terms before downloading. Budget several GB of disk and RAM. The [development manifests](identity-sources.json) and external checksums pin this run. Raw data and local weights stay under ignored `.hellix/`.

```powershell
uv sync --locked --group research --group training
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '3'
.venv\Scripts\python -m lab.identity_data
.venv\Scripts\python -m lab.inductive_data
.venv\Scripts\python -m lab.inductive_train
.venv\Scripts\python -m lab.inductive_eval
.venv\Scripts\python -m lab.cold_context
.venv\Scripts\python -m lab.guarded
.venv\Scripts\python -m lab.cold_budget
.venv\Scripts\python -m pytest -q
npm --prefix studio ci
npm --prefix studio run build
.venv\Scripts\python -m uvicorn hellix.api:app --host 127.0.0.1 --port 8731 --no-access-log
```

The model loader caches weights per process. Restart after training. With Playwright and Chromium installed, run `python -m lab.cold_smoke` against the preview. The bundled reports remain available without weights.

**Next validation.** Treat all seven publications as development data from now on. Freeze a comparison of graph surprise, group/hour frequency and a model using independently verified pre-login context such as managed-device enrollment and account age. Enforce event-time availability for every field. Recruit fresh sites with incident adjudication, retain accounts with no history in the denominator, record support and uncertainty by site, and measure analyst workload prospectively before any deployment.
