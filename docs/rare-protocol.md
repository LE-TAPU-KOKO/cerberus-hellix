# 0.20 | Frozen network transfer and rare-event protocol

Written before scoring new environments. We inspected archive schemas, source documentation, class names and example values to map fields. We have seen no model performance on the five collections.

## Question

Can masked representation learning, adaptation on unlabeled query flows and iterative selection find more positives for a fixed labeling budget? Keep ranking, finding a positive during labeling and recommending an audited review separate. The first two can improve without a single review passing the existing 0.19 safety screen.

## Development and holdouts

Train one small masked denoising encoder from scratch on prior CTU-13, IoT-23 and CICIDS2017 measurements with equal rows per collection. No class labels enter pretraining. Leave all five targets outside model selection. Use the 0.19 four-measurement contract. Filter invalid values. Collapse exact duplicates after rounding milliseconds to three decimal places. Remove every feature key already seen in the five 0.19 pilot collections or an earlier new target. Exclude conflicting labels within the new collections and record exclusions. Select by deterministic feature hash. Never include a filename, date, address, port, identity, label, family, protocol or exporter name as a feature.

Use these sources in order. InSDN uses CIC flow totals, microseconds, Normal as negative. IoTID20 uses flow totals, microseconds, Anomaly as positive. Pool LabFlow days with millisecond duration and numeric labels. Hold Lancaster LUFlow 2022 and LITNET-2020 to the same frozen rule. LUFlow uses seconds, outgoing then incoming bytes, packet sum and malicious versus benign with outlier excluded. LITNET uses seconds, bytes, packets, Benign as negative and an explicit zero for missing reverse bytes. This is a one-direction stress test. Flow labels describe benchmarks, not verified harm. Some sources share exporters or curators.

## Evaluation

Per site take up to 4,096 natural unique flows. Separately draw up to 4,096 with approximately 1% positives, at most 40 positives and at most 99 negatives per positive. Preserve each class's hash order and interleave by original key before splitting. Require at least 10 positives and 990 negatives for this stress sample. These overlapping populations are separate analyses. Use a deterministic random half for querying and the other half for scoring, fixed across methods and rounds. No test labels for training, query selection or feature scaling. Scores on the evaluation half cannot update the model. Compute rare-family slices with 1 through 20 positive evaluation examples per published family when family tags exist. Report family sizes. Do not claim previously unseen attack families from rare counts.

Use 20 repeated labeling runs with fixed starting seeds, an initial random four and four-case rounds through 32 labels. Record checkpoints at 8, 16 and 32. Compare the old random local three-neighbor views on the same split, the new representation with random queries, active queries without the learned embedding, active queries without local distribution alignment and the full method. Select for positive likelihood, uncertainty, sparse neighborhoods and feature coverage. Rank remaining test examples by the frozen score. Measure probability of finding an attack in the labeled pool, number of labeled positives, average precision, true and false alerts among the top 20 test suggestions, recall at 20 and rare-family recall. Scores break ties in stable held-out order. Budget 16 on the 1% sample is the primary comparison. Report per-site and unweighted summaries. Repeated runs share one fixed test set.

Apply the unchanged 0.19 two-view threshold, shared-failure checks, one extra error allowance, 15% group limit and independent audit of up to 32 additional labels on the fixed review candidates. Audit outcomes must never return to the learner. Report withheld reviews and audit costs separately from unverified rankings. Keep all operation offline and advisory. Do not relax the audit to obtain nonzero coverage.
