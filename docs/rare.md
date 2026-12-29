# Cerberus Hellix 0.20 · Finding rare attacks with few labels

**Active selection improved the odds of finding the first attack. Cold start remains unresolved.** On five new benchmark collections with 1% attacks, 16 active labels found at least one positive in 57 of 100 runs. Random selection did so in 7. On ten additional partitions per collection those rates were 56.8% and 16%. The active model ranked only 3.81 positives among its first 20 suggestions on the additional partitions. No tested method released a review group in the 1% study.

[Protocol written before scoring](rare-protocol.md) · [Follow-up design](rare-sensitivity.md) · [Primary results](rare-results.json) · [Repeated partitions](rare-sensitivity.json) · [Zero-label control](rare-unlabeled.json) · [Run a local session](../INSTALLATION.md#active-flow-labeling)

## Try it

Open **Research lab → Rare attacks**. Compare the fixed split and ten additional splits. Choose one collection to see where the mean conceals failure. **Start practice** walks through a separate synthetic example using the actual local learner. Each click supplies just four requested labels. After 16 labels the ranking freezes. Draw and finish a second audit to see why agreement between two views can still leave the group deferred. The practice generator makes the classes deliberately easy to separate. It contributes no evidence to the benchmark.

## What changed

1. **Learn a representation from prior measurements.** Take 4,096 distinct flows each from CTU-13, IoT-23 and CICIDS2017 using the [earlier extraction rules](limited.md). The old filters use benchmark labels for eligibility, including exclusion of unknown CTU background. Only four numbers enter self-supervised fitting. They are duration in milliseconds, two directional byte totals and packet count. Remove 25% of coordinates at random, add noise to the rest and reconstruct the clean inputs with double weight on masked residuals. A 4 → 32 → 8 encoder and mirrored decoder train for 40 epochs on CPU. Export only the encoder and normalization data for inference. Loss fell from 0.5392 to 0.2331 on the training objective. Transfer is evaluated separately.
2. **Adapt to an unlabeled query pool.** Split each site in half before fitting local transforms. Blend 40% source-standardized log measurements with 60% standardized local percentile coordinates. Combine the first four coordinates with the eight learned features for one view. A second view uses duration, count and four per-packet measures. These share inputs, so they can fail together. Measure isolation by the local percentile of the ninth-neighbor distance in each space. Held-out rows never supply reference statistics or neighbors.
3. **Choose four cases at a time.** Draw four at random. Then use one slot each for likely positives, ambiguity and disagreement, isolated flows and neglected regions. A distance term promotes variety inside a round. Fit two inverse-squared-distance votes on up to five labeled neighbors. No weights are retrained on the target. Rank the other half by 90% mean vote and 10% isolation. Scores are uncalibrated.
4. **Separate ranking from review.** Freeze both signed votes. Keep the [0.19 finite audit](limited.md) unchanged. Both votes must reach +70. Sample up to 32 candidate labels without replacement, allow one additional missed error and require a one-sided 95% upper error bound of at most 15% for the remaining group. Shared-failure warnings can veto release. There is no random background sample at budget 32, so the background dependence test has no power here. Audit labels never train the learner. The group bound does not apply to the top 20, any one flow or a future batch. No automatic block or clearance is possible.

[Training](../lab/rare_train.py) · [Inference](../hellix/rare.py) · [Session](../hellix/rare_session.py) · [Evaluation](../lab/rare_study.py) · [Model artifact](../bench/rare-encoder.json)

## What was unseen

The five target collections were excluded from encoder fitting, method selection and threshold selection. We inspected schemas and example fields before freezing the protocol. The study tests transfer to new collections with **local adaptation**. The labeled query half and evaluation half come from the same collection. Collection labels stand in for adjudication. No live organization, future time window or previously unknown attack family is certified by this design.

We processed 9,246,529 input rows after source-specific filtering. Collapse repeated measurement keys after rounding milliseconds to three decimals. Drop conflicting binary labels. Remove hashes already seen in the five 0.19 local pilot collections and in earlier targets. Exact matching cannot detect related sessions, near-duplicates, shared capture tools or common attack generators. A unique vector is the sampling unit. Neither sample estimates live traffic prevalence.

| Source | Distinct keys | Conflicts | Prior overlap after conflicts | Eligible keys | Positives among eligible |
|---|---:|---:|---:|---:|---:|
| [InSDN](https://www.kaggle.com/datasets/dhoogla/insdn-dataset) | 145,152 | 2,717 | 8,121 | 134,314 | 77,977 |
| [IoTID20](https://www.kaggle.com/datasets/kitapetoko/iotid20) | 59,917 | 1,312 | 11,733 | 46,872 | 38,271 |
| [LabFlow](https://www.kaggle.com/datasets/sulimankhan0056/labflow-nids-flow-based-network-intrusion-dataset) | 99,825 | 10 | 5 | 99,810 | 1,376 |
| [LUFlow 2022](https://www.kaggle.com/datasets/dhoogla/luflow) | 241,950 | 323 | 3,216 | 238,411 | 17,281 |
| [LITNET-2020](https://www.kaggle.com/datasets/dhoogla/litnet2020) | 5,921,637 | 18,530 | 1,291 | 5,901,816 | 15,617 |

[InSDN](https://doi.org/10.1109/ACCESS.2020.3022633) and IoTID20 use microsecond flow durations. LabFlow is a container simulation and supplies milliseconds. Lancaster's [LUFlow](https://doi.org/10.1109/TNSM.2021.3091517) uses benign and malicious rows only, excluding outliers. Its binary labels provide no family breakdown. The Lithuanian academic network [LITNET](https://doi.org/10.3390/electronics9050800) provides one byte direction in this derivative. We set the unavailable direction to zero, which conflates missing measurements with real zeros. Both use seconds in our mapping. Exporters count bytes differently. Several derivatives share a curator. Check original and derivative licenses, attribution and research restrictions before reuse, including noncommercial terms on InSDN. Data and trained weights need separate reuse review before commercial distribution.

[Archive pins](rare-sources.json) · [Development archive pins](limited-followup-sources.json) · [Prepared data fingerprints](rare-inputs.json) · [Extraction code](../lab/rare_data.py)

## Primary comparison

Use 40 positives and 3,960 negatives per collection. Each collection contributes 20 label trajectories on one fixed half split. Report equal-weight collection means. “Found” means at least one positive among the queried labels. AP is average precision on the separate 2,000 flows. Hits and false leads are expected counts in the first 20, averaging boundary ties. Rare recall averages recall at 20 within each named family with 1–20 held-out positives and then across eligible sites. Exclude mixed and untyped families. Extra labels are audit costs beyond the training budget.

| Method at 16 labels | Found | Positives labeled | AP | Hits | False leads | Recall at 20 | Rare recall | Extra labels |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.19 views, random labels | 7% | 0.07 | .0228 | 0.47 | 19.53 | 2.43% | 1.91% | 0.42 |
| New model, random labels | 7% | 0.07 | .1789 | 2.44 | 17.56 | 12.33% | 13.97% | 0.48 |
| Active without encoder | 55% | 1.62 | .2341 | 4.22 | 15.78 | 20.32% | 19.54% | 2.98 |
| Active without local scaling | 57% | 1.92 | .2674 | 4.23 | 15.77 | 21.00% | 18.19% | 4.68 |
| Full active | 57% | 1.67 | .2440 | 4.40 | 15.60 | 21.15% | 19.58% | 4.08 |

The baseline keeps the 0.19 three-neighbor rule with scaling fit only on the query half. The random-label comparison isolates selection while keeping the new features and scoring rule fixed. In the 100 paired runs the full method alone found a positive 54 times, random alone did so 4 times and the rest tied. Repeated label paths share test rows. Treat them as descriptive comparisons.

**Order sensitivity.** The frozen stable tie rule gave the baseline 5.97 hits. The class quotas truncated the hash order at different points. On attack-heavy sites this placed many positives near the start. A model predicting the same score for every row benefited. We kept the original fields in the primary JSON and added a post-score correction for every method. Each tied row gets the fraction of remaining slots divided by the number tied. Baseline hits fell to 0.47. Full model hits stayed at 4.40. Studio uses the corrected fields. AP and label discovery are independent of this display correction.

| Full method, 1% sample | Found | AP | Hits at 20 | Recall at 20 | Rare recall | Extra labels |
|---|---:|---:|---:|---:|---:|---:|
| 0 labels, isolation alone¹ | — | .1726 | 2.20 | — | — | 0 |
| 8 labels | 32% | .1771 | 2.96 | 14.44% | 16.02% | 0.97 |
| 16 labels | 57% | .2440 | 4.40 | 21.15% | 19.58% | 4.08 |
| 32 labels | 77% | .3138 | 5.94 | 27.82% | 27.43% | 4.71 |

¹ Additional [isolation-only control](../lab/rare_unlabeled.py) after scoring. It uses the same split and encoder with zero local outcomes and supplies no review votes.

| Fixed split at 16 labels | Pool / test positives | Found random → active | Active AP | Hits random → active | Active rare recall |
|---|---:|---:|---:|---:|---:|
| InSDN | 17 / 23 | 5% → 25% | .1198 | 0.15 → 1.25 | 4.56% |
| IoTID20 | 20 / 20 | 10% → 100% | .2230 | 3.90 → 4.30 | 26.17% |
| LabFlow | 17 / 23 | 5% → 100% | .5633 | 3.50 → 10.75 | 42.89% |
| LUFlow | 22 / 18 | 5% → 55% | .2762 | 3.35 → 4.50 | — |
| LITNET | 23 / 17 | 10% → 5% | .0375 | 1.30 → 1.20 | 4.69% |

The rare slices include InSDN DoS 9 and Probe 14, IoTID20 Mirai 15, DoS 2 and Scan 2, LabFlow SSH 7, SYN 4, FTP 9, web scan 1 and ICMP 1, and LITNET TCP 6, ICMP 8, UDP 2 and HTTP 1. Single-case slices have high variance. Exact tags and sizes for both populations are in the primary results.

## Ten additional splits

After observing the ordering problem we independently shuffled each population and repeated the split ten times with five new query paths each. These 250 runs per method reuse the same five 1% samples. Each run has 16 local labels.

| Method | Found | AP | Hits at 20 | Rare recall | Extra labels |
|---|---:|---:|---:|---:|---:|
| 0.19 views | 16% | .0367 | 0.74 | 3.49% | 0.84 |
| Random labels | 16% | .1831 | 3.07 | 13.51% | 1.06 |
| No encoder | 60.8% | .2236 | 4.00 | 19.93% | 2.88 |
| No local scaling | 68.4% | .2597 | 4.30 | 19.46% | 4.11 |
| Full active | 56.8% | .2177 | 3.81 | 18.46% | 3.07 |

The most repeatable gain came from which examples we labeled. The learned features and percentile scaling did **not** consistently improve results. Keeping source scaling still uses local neighbors and local isolation. The simpler alternatives remain selectable. We did not choose a different method per target after seeing outcomes.

## Original class mix among distinct flows

A separate 4,096-row sample per site keeps the distinct-flow class mix. The samples overlap the stress analysis. The following results use the full model at 16 labels.

| Collection | Test positives / 2,048 | AP | Hits at 20 | Extra labels | Runs with reviews | Reviews / run | False reviews / run |
|---|---:|---:|---:|---:|---:|---:|---:|
| InSDN | 1,202 | .8845 | 17.15 | 32 | 20% | 139.15 | 3.90 |
| IoTID20 | 1,684 | .8780 | 18.03 | 32 | 0% | 0 | 0 |
| LabFlow | 39 | .6213 | 15.05 | 11.70 | 0% | 0 | 0 |
| LUFlow | 156 | .7065 | 17.10 | 28.70 | 0% | 0 | 0 |
| LITNET | 4 | .0064 | 0 | 0.05 | 0% | 0 | 0 |
| Mean | — | .6193 | 13.47 | 20.89 | 4% | 27.83 | 0.78 |

All four releases came from InSDN. LITNET missed all four held-out attacks in the top 20. Zero false reviews in the 1% study came with zero releases. The audit is conservative and the manual costs are real. No live incident outcomes or analyst minutes were measured. The next validation needs independently adjudicated prospective flows, separate devices and time windows, explicit missing-direction support and a budget for false leads. Retire these five collections from future claims of new transfer.

## Research behind the choices

- [Self-Supervised Open-Set Network Intrusion Detection with Hybrid Masked Spatio-Temporal Transformers](https://arxiv.org/abs/2612.25874), December 2026, motivates masked training and separate reporting of ranking and threshold results. The small tabular encoder here makes no temporal-transformer claim.
- [Generalizing Across Networks](https://arxiv.org/abs/2612.17143), December 2026, motivates checking exporter differences and reporting site failures.
- [An Empirical Evaluation of Validation Practices](https://arxiv.org/abs/2611.36399), November 2026, informs the separation of query flows, test flows and audit outcomes.
- [Evaluating Tabular Representation Learning for Network Intrusion Detection](https://arxiv.org/abs/2605.02519), May 2026, motivates comparing learned and direct features under the same budget.
- [Positive-First Most Ambiguous](https://arxiv.org/abs/2603.24480), March 2026, explores rare-category retrieval. We borrow the idea of separate relevance and ambiguity priorities.
- [DQS](https://arxiv.org/abs/2509.05663), September 2025, motivates coverage in low-budget anomaly labeling. These papers informed the design. All numbers above come from the local runs.

## Reproduction

Use the locked environment from [installation](../INSTALLATION.md). Review dataset terms before running the optional research steps. They download missing pinned archives into the ignored workstation cache. Training uses deterministic CPU operations. A different platform may change floating-point output. A mismatched retraining run preserves the supplied model.

```powershell
$env:OPENBLAS_NUM_THREADS=1
$env:OMP_NUM_THREADS=1
uv sync --locked --group research --group training
.venv\Scripts\python -m lab.rare_data
.venv\Scripts\python -m lab.rare_train
.venv\Scripts\python -m lab.rare_study
.venv\Scripts\python -m lab.rare_sensitivity
.venv\Scripts\python -m lab.rare_unlabeled
.venv\Scripts\python -m pytest -q
npm --prefix studio run build
```

With Studio running at port 8731 and Playwright Chromium installed, run `python -m lab.rare_smoke`. Only the compact model, code, manifests and results belong in the checkout.
