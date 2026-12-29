# 0.18 | Recovering deferred decisions

**Recommendation.** For a service with trusted audits, try **Balanced + review recheck** in shadow mode to measure extra analyst work. For a case where the primary decision itself is suspect, inspect **Reserve · Calibrated** separately. Keep both opt-in. Neither route executes or authorizes payments.

[Protocol and amendments](resolution-protocol.md) · [Signed replay](resolution-signed.json) · [Public replay](resolution-public.json) · [Source hashes](resolution-sources.json) · [Field setup](../INSTALLATION.md#calibrated-decision-recovery)

## What changed

The [0.17 policy](adaptive.md) could reasonably stop reading after two of three sources began giving misleading answers. Once those votes lose credibility, agreement among the same sources supplies little new evidence. This experiment pays for two separate sources to describe who controls each party. The unit of agreement is the complete set of directed relationships.

- **Reserve** bypasses the primary control votes. Two matching signed maps can justify review or, subject to the older gates, support. It can withdraw an earlier correct classification as well as correct a mistake.
- **Recheck** first runs 0.17 Balanced unchanged. Only a deferred assessment with two spare reads can request additional evidence. It can add review only. A reached decision stays unchanged, including any mistake. Three total reads is the ceiling. Requiring three matching conflicts disables two-source recovery.
- In the UI, **prior** refers to the archived assessment. The separate primary assessment in the recheck receipt shows the intermediate Balanced result. Select **Research lab → Decision recovery → Replay decision recovery**. On STEP-Y-3-1, Balanced defers after one read. Recheck uses the remaining two and recommends review. Compare STEP-Y-2-1 with a two-read budget, then STEP-Y-8-1 with disagreeing maps. Export the receipt to inspect the evidence hashes.

## Research basis

The design separates a fixed set of candidate thresholds from their evaluation. It tracks errors among decisions actually issued in each direction. These choices draw on [Learn then Test](https://arxiv.org/abs/2110.01052) and [Bai and Jin, Conformal Selective Prediction with General Risk Control, March 2026](https://arxiv.org/abs/2603.24704). Hellix uses a binomial screen. It does not implement SCoRE or inherit its guarantees.

A December 2026 benchmark examines how overall coverage can hide class-specific failures under shift. We report both kinds of error and the number of unanswered cases in each environment. The outcome here is directional selective error, distinct from prediction-set coverage. [Han and Qu, pcpbench](https://arxiv.org/abs/2612.00905). Small calibration budgets motivated an explicit 64-label comparison. [Balaji, Certified by Abstention](https://arxiv.org/abs/2610.09541).

Corrupted feedback and changing sources motivate separate adjudication and delayed stress tests. [Wang, Zecchin and Simeone, Online Conformal Prediction with Corrupted Feedback](https://arxiv.org/abs/2605.20515). The monitor mixes likelihood ratios starting at successive possible change times, inspired by [E-detectors](https://arxiv.org/abs/2203.03532). These are design references. None establishes safety for this application.

## Evidence and calibration

The [verifier](../hellix/resolution.py) requires a service-specific snapshot signed by two additional assessors, pinned separately from the trace. Both assessors and both new witnesses must have distinct keys, domains and declared roots from each other, the original reviewers and the collectors. The snapshot commits to a roster, revision, witness keys, earlier outcomes and later monitoring observations. It expires after 30 days. Duplicate and overlapping identifiers, future history and records outside its 90-day window fail closed. Monitoring rows follow calibration rows.

Each observation binds the witness slot, service, payment ID, 0.15 scope, snapshot head, timestamp, integer score, completeness and graph. The scope excludes the outer signature and the replaceable lineage set. Each signed report must be within 24 hours of the payment. Both control graphs must pass validation, have no disqualifying dependencies and match as edge sets. The weaker score governs. Verification still needs a signed payment, dispatch and settlement inventory membership, matching bindings and earlier business legitimacy. Missing deliveries only support retrieval of signed originals. Support also requires the verified complete log window, five clean matching archived reports, matched receipt, supported coordination, intact lineage and matching current and archived control maps. A valid conflict can warrant review despite a disputed archive.

[Calibration](../hellix/calibration.py) tries 50, 70, 85 and 95 separately for each direction. For each threshold count the agreeing predictions at or above it and their errors. Add one hypothetical error, capped at the sample size. Use a one-sided exact binomial upper limit with tail probability 0.05/8. Choose the lowest qualifying score. The research ceilings are 5% for wrong support among supported cases and 15% for false review among reviewed cases. Zero qualifying samples disable that direction. Scores are ranking inputs, not verified probabilities.

The eight-way adjustment covers this fixed grid within one stable calibration population under the binomial assumptions. It does not extend to repeated snapshots, routing by primary deferral, post-filtering by archive quality or changes in population. Adding one error is a sensitivity check. Coordinated false labels, suppression of audits, hidden common ownership and shared data sources remain threats. Signatures authenticate assertions. The assessors must independently verify historical labels and scores. The verifier does not reconstruct the underlying historical judgments.

For each enabled direction, after calibration, let p be the ceiling. At each eligible audited case update three alternative error rates q = p + s(1 − p) for s in {0.1, 0.4, 0.8}. Multiply each running sum plus 1/(n(n+1)) by q/p on error or (1 − q)/(1 − p) on success. Average the sums and add 1/(n+1) for future change times. A value of at least 40 stops that direction for the snapshot. There is no automatic reopening. A statistical interpretation requires a conditional error bound on the audited stream. Audit selection, dependence and bad feedback can invalidate it. A quiet alarm does not mean healthy sources.

The simulations reveal every fourth assignment four positions later, including independent checks on skipped reports. In the field only signed, pinned monitoring rows can change behavior. An unchanged book will never learn about a new failure. Updating the head requires matching reports. Protect against rollback, keep historical versions, and investigate before resetting a stopped direction.

## Controlled majority failures

The [signed experiment](../lab/resolution_signed.py) reuses 256 conditions from 0.17, with the identical permutation, omission and fabrication cases, five-authority subsets and four evidence stages. The script checks baseline metrics for all seven primary regimes against the old report. The new witnesses get 512 simulated earlier outcomes with alternating labels. Each witness independently flips the simulated truth at a nominal 4% or 7%, with score 90. The policy sees signed maps. Only the generator and the delayed evaluator use the simulated truth. These cases are a controlled stress test with known dependencies.

With **two of three primary answers reversed** the results were as follows. Errors include wrong support and false review.

| Route | Correct | Wrong support | False review | Deferred | Reads | Modeled loss |
|---|---:|---:|---:|---:|---:|---:|
| 0.17 sparse | 0 | 0 | 0 | 256 | 14 | 512.63 |
| Reserve | 120 | 0 | 0 | 136 | 512 | 323.20 |
| Review recheck | 119 | 0 | 0 | 137 | 520 | 325.23 |
| One reserve reversed, monitored reserve | 5 | 1 | 11 | 239 | 512 | 657.20 |
| Both reversed, frozen reserve | 0 | 3 | 112 | 141 | 512 | 1,349.20 |
| Both reversed, monitored reserve | 0 | 0 | 16 | 240 | 72 | 615.20 |
| Both reversed, review recheck | 0 | 0 | 13 | 243 | 80 | 597.23 |
| Both switch halfway, monitored reserve | 52 | 1 | 26 | 177 | 384 | 640.40 |
| Adverse reserve reports missing, monitored reserve | 1 | 0 | 0 | 255 | 512 | 561.20 |

Availability and trust matter. The single reversed source generated little qualifying audit feedback and never tripped the monitor. After the halfway reversal the frozen route made 52 errors. The monitored one made 27. When both sources reversed from the start, even monitored decisions cost more than deferring everything (512). With accurate primary reports the baseline got 130 correct. Recheck kept all 130 but spent 252 more reads. With three misleading primary sources and wrong primary audits, recheck preserved four wrong supports and 128 false reviews. The full reserve results stay constant across primary regimes because only the primary votes and audit labels change. Primary inventories remain available and bound. This test cannot establish recovery against an adversary controlling every source.

## External transfer

The [message experiment](../lab/resolution_public.py) uses real labeled content from [the Zenodo email collection](https://doi.org/10.5281/zenodo.8339691) and the separately collected [UCI YouTube Spam Collection](https://archive.ics.uci.edu/dataset/380/youtube+spam+collection). It tests evidence fusion on unsolicited or malicious messages. Support means predicting non-spam, so wrong support is missed spam. There are no verified payment outcomes, enterprise takeovers or real signed control maps in these datasets. Interventions reverse model outputs in replay. The classifiers can share biases.

Normalize body text and deduplicate by the leading 180 normalized characters across sources before splitting by hash. This reduces exact overlap and cannot remove every related thread. Exclude 63 malformed TREC 2006 rows. Freeze three TF-IDF logistic classifiers on disjoint 4,000-message Enron slices and two more on separate 12,000-message Enron and TREC 2006 slices. Use the first 1,000 records of each training source as pooled calibration. No sender identity, URL flag, target text or target label enters model training. For each target reserve 40% capped at 2,048 for local calibration and evaluate up to 10,000 different records. The hash order simulates delayed feedback. It is not a chronological deployment. The local route requires target labels. Only pooled calibration has zero local labels before evaluation.

| Target | Local labels | Test | Support / review minimum | 0.17 deferred | Recheck deferred | Added correct reviews | Added false reviews |
|---|---:|---:|---|---:|---:|---:|---:|
| Ling | 1,099 | 1,650 | 50 / off | 958 | 958 | 0 | 0 |
| SpamAssassin | 1,966 | 2,950 | 50 / 85 | 2,539 | 2,393 | 137 | 9 |
| CEAS 2008 | 2,048 | 10,000 | 50 / 50 | 6,396 | 4,070 | 2,220 | 106 |
| YouTube | 434 | 653 | off / off | 647 | 647 | 0 | 0 |
| TREC 2007 | 2,048 | 10,000 | off / 50 | 8,396 | 5,591 | 2,493 | 312 |

**Study order matters.** Ling, SpamAssassin and CEAS were unused for model development. The monitor was added after the first reversal experiment there. On these 14,600 messages, local reserve reduced deferrals from 9,893 to 5,132 but raised misses from 17 to 39. It recovered 5,815 prior deferrals correctly and 154 incorrectly, while giving up 607 earlier correct calls. Pooled reserve and plain agreement both made 403 false reviews. Local reserve made 203. With both reserve directions reversed, delayed monitoring cut 7,783 errors to 62, leaving 14,532 cases deferred. That mitigation is exploratory.

**YouTube** was held back until after monitoring was frozen. Of 1,956 comments, 672 were too short and 197 repeated a key. Neither direction qualified on the 434 local examples. The standalone local route deferred all 653 tests. Pooled calibration made 188 errors. This independent channel exposes the unsolved cold start. The 64-label local screen also enabled neither direction in every collection.

**TREC 2007** was held back until the review-only rule was frozen. The first four recheck comparisons are exploratory. TREC 2007 is a new collection in the same benchmark family as TREC 2006, with 232 prior keys removed. All four email tests share a curator. The follow-up reduced deferrals by 33.4% on this fifth test while preserving 17 missed spam cases. Of 2,805 added reviews, 312 were wrong. Only review qualified locally. Independent reserve thus gave up all support and missed no spam, leaving 6,236 unanswered.

The next table pools the four mail collections for workload accounting only. It mixes exploratory and later results. It excludes YouTube.

| Route, original signals | Correct | Missed spam | False review | Deferred | Reads | Modeled loss |
|---|---:|---:|---:|---:|---:|---:|
| Always defer | 0 | 0 | 0 | 24,600 | 0 | 49,200.00 |
| 0.17 sparse | 5,182 | 34 | 1,095 | 18,289 | 24,863 | 47,964.03 |
| Review recheck | 10,032 | 34 | 1,522 | 13,012 | 55,933 | 43,933.03 |
| Pooled reserve | 15,616 | 214 | 802 | 7,968 | 49,200 | 35,832.00 |
| Local reserve | 12,591 | 39 | 602 | 11,368 | 49,200 | 34,032.00 |

The review-only improvement is 4,850 correct and 427 incorrect new reviews. Deferrals fall 28.9%. Unchanged misses follow from the rule itself. With two reversed primary signals, recheck reduced 24,597 deferrals to 16,348 and raised false reviews from 3 to 605. It depends on reserve quality. With both reserves reversed and normal primary signals the monitored recheck made 43 additional false reviews and only two additional correct reviews.

Assumed costs are 40 per wrong support, 8 per false review, 2 per deferral, 0.10 per reserve read and the 0.17 prices of 0.03, 0.05 and 0.08 per primary read. Each route is compared on the same cases with at most three reads. Access to labels and source counts differ. The totals exclude commissioning, data collection and independent audits. On SpamAssassin recheck raised modeled loss from 6,342.59 to 6,580.39. The pooled recheck saving of 4,031 units over 0.17 would disappear at about 0.56 extra units per local calibration example across 7,161 mail examples, even before ongoing audit work. This is a sensitivity calculation, not a measured operational saving.

## Reproduce

From the repository root with the locked research dependencies, run the following. The downloader caches pinned files under the ignored local workspace. A [versioned mirror](https://huggingface.co/datasets/kudzaiprichard/aura-phishing-email-corpus/tree/539567cee21d03c83bd2fb1b142c18a80904eb72) is accepted only with the recorded hash. The public script reads message bodies as data and never follows embedded links. Keep raw mail local.

```powershell
$env:OPENBLAS_NUM_THREADS=1
$env:OMP_NUM_THREADS=3
uv run --locked --group research python -m lab.resolution_data
uv run --locked --group research python -m lab.resolution_public
uv run --locked --group research python -m lab.resolution_signed
uv run --locked --group research python -m pytest -q
npm --prefix studio run build
```

Run `python -m lab.resolution_smoke` with Playwright Chromium installed and Studio on port 8731. The dashboard embeds the reports at build time. The sample fixtures are already signed. No private keys are necessary to inspect them.

Next, freeze the rule before recruiting new organizations. Obtain independently adjudicated control maps, external ownership checks, timestamps and measured review costs. Include normally skipped cases in audits and report error by routed subgroup. Test correlated reserve errors, stale pins, audit outages, natural source changes and the impact of real investigation delay. Keep enforcement disabled.
