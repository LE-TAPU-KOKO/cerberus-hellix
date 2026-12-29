# 0.7 selective verification • design recorded before evaluation

Treat all 0.6 sources as development only. Freeze three tracks. Inspect schemas, categorical formats and missing fields for parsing. The public master login file has only one label value, so retain it as a workload control. Never turn missing replies into confirmation. Additional evidence is a retrospective read on a fixed queue, never an automated prompt or an enforcement action.

## Organization holdout

Use the labeled Microsoft GUIDE v2 Test file as a fresh corpus. Repartition exclusively by anonymized OrgId modulo ten. Residues 0–5 fit, 6–7 calibrate, 8–9 evaluate. Exclude missing or conflicting incident grades. TruePositive is positive. BenignPositive and FalsePositive form the background. Group by organization and incident. Take only the first alert by released timestamp and alert ID, with all evidence rows for that alert. The source perturbs timestamps. This is static alert triage.

Observe Category alone. Spend at most one evidence request to read either DetectorId or the entity mix (account, IP, device, other). These fields are masked for an offline acquisition experiment. IDs for incident, organization, account, device or network never enter the predictive features. Exclude verdicts, suspicion fields, actions and future alerts. Train smoothed conditional frequencies. For each category choose the channel with largest modeled reduction in expected equal-cost error. Compare no reads, seeded random, largest binary entropy, highest risk and expected value under a per-organization 20% floor-rounded budget. Compare value at 5%, full reads and unavailable responses. All policies except no reads use the same channel choice. The whole unlabeled site queue is available for allocation. No target labels or withheld fields inform selection. Prespecify ranking ties with seeded random numbers.

For each policy calibrate a strict upper 99th percentile background threshold and a class-conditional conformal prediction set at 10% error on calibration organizations. Report coverage, singleton decision rate and error, calibration, pooled and site-level detection metrics and first incident per organization. Report separately how often both release requirements hold. These are empirical results under shift, with no target guarantee.

## Previously unseen login publications

Replay four separate external streams using first timestamp per user and all rows. Scope AnomX to login rows. Use the provided suspicion or anomaly flags as proxies. No label tuning. Score from a fixed 2% initial risk assumption. Multiply odds by three outside 06:00–21:59 and by four for a previously unseen place after three earlier observations of this account. Tied seconds cannot inform each other. No graph or personal history required. Score as a review at 50%. Compare the same acquisition methods and budgets per stream. Also report no response and a 50% deterministic outage. No hypothetical example is scored from its label.

- FSLAD-2025. Location is IP country. Read challenge status only if selected. Denial or incorrect answer is a conflict. Passed is consistent. Other statuses are unavailable.
- Brady. City, with optional typing speed outside 20–100 WPM treated as a conflict. An observational behavioral proxy only.
- Master. City, with optional mismatch to the listed trusted devices. Only workload is interpretable.
- AnomX. Country, with optional recorded login failure as a weak check of the attempt. This is retrospective, after the decision.

Use assumed conflict rates given positive/background of .80/.005 for challenge, .50/.03 for typing, .70/.05 for device, .60/.10 for outcome. The request mechanism cannot see the result before allocation. No conversion of public fields to trusted assertions.

## Native signed logins

Use 0.6 simulations only to estimate risk bands for the frozen pooled score. Require fresh, scope-bound context. Select a supplementary independent verifier on expected reduction of equal-cost error. Replay signed evidence only when the method, identity, service, trace, time and independence checks hold. Withhold ambiguous or unsupported decisions. For signed stress testing use new generator parameters and seeds and separately simulate accurate, degraded and missing replies. This is a mechanism test, not a new organization. The release screen remains at least 80% recall, no more than 1% background flags, prospective verification and independently adjudicated support. Neither incident triage nor a proxy can qualify a login detector.

## Second organization holdout • frozen after primary results

The initial category-only model had low recall and higher Brier loss with full evidence. Use the entire initial corpus as development. Test only GUIDE_Train organizations with zero rows in GUIDE_Test, checked before grade filtering. Keep the incident definition. No customer outcome is available to a test feature.

Try two LightGBM classifiers. Observe category, detector and released time-of-day. Optionally retrieve a single bundle of first-alert evidence composition including number of rows, entity types and roles. Fit both classifiers on development residues 0–5 with square-root inverse site-size weights. Estimate the expected reduction in squared probability error by detector and prior risk decile on development residues 6–7 with shrinkage to the global gain. Calibrate each policy on residues 8–9. Keep the same budgets, thresholds, metrics and baselines. Also include unexpected outages using unchanged 20% value thresholds. All evaluated organizations will be spent after this run. This is a new comparison and cannot replace the original result.
