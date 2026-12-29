# 0.19 | How many labels buy a useful review?

**Conclusion.** A small, separate audit supported some review decisions in a locked batch. It failed to provide useful coverage across all sites. Keep the feature advisory and opt-in. A deferred flow might still be malicious. This policy never clears a payment, blocks traffic or asserts that an attack succeeded.

[Protocol and amendments](limited-protocol.md) · [Signed simulation](limited-signed.json) · [Network transfer](limited-public.json) · [Local pilots](limited-followup.json) · [Local flow command](../INSTALLATION.md#few-label-flow-audit) · [Signed setup](../INSTALLATION.md#signed-batch-review)

## How to see it

Open **Research lab → Few labels**. Compare 16 and 32 training examples, then change the source behavior to **Copy scores**. The frozen models section includes the transfer failure on CSE-CIC-IDS2018. In the signed simulation, compare different audit budgets and witnesses that copy directions but change their confidence.

Choose **Replay batch audit → Verify evidence** for the separate teaching example. Of 263 simulated entries, 131 initially qualified. The 16 random background audits included ten candidates. Another 48 targeted audits found zero errors. The remaining 73 have an upper limit of eight errors (10.96%) after a one-error allowance. The two matching signed reports for STEP-Y-3-1 therefore support sending it to review. STEP-Y-2-1 falls outside the candidate group. The receipt identifies the snapshot and report digests. The demonstration uses seven delivered authorizations and 256 simulated background summaries. Its 64-label budget was chosen to demonstrate a qualifying group after the 32-label example deferred. It is excluded from all performance estimates.

## Why change the question?

In [0.18](resolution.md), 64 random labels enabled neither review nor support on any message collection. Even excellent decisions can be statistically difficult to certify on a small sample. [Safe but Not Certified, December 2026](https://arxiv.org/abs/2612.26192). Transferring a risk bound using score strata can rely on a stable relationship between scores and errors across sites. [Score-Stratified Risk Control, December 2026](https://arxiv.org/abs/2612.33482). Rather than assume that relationship for network traffic, the new procedure audits just the decisions it proposes in a fixed population. It has no extrapolation step.

The research on correlated ensemble failures and on calibration of human aggregators motivated separate tests for agreement, measured errors and provenance. [Hidden Clones](https://arxiv.org/abs/2603.17111), [On the Calibration of Crowdsourcing Aggregators](https://arxiv.org/abs/2610.16815), [Provenance-Isolated Epistemic Quorums](https://arxiv.org/abs/2611.32032). These preprints describe other settings. The diagnostics below are local design choices.

## One locked decision group

1. Freeze the population and rule. A candidate needs both positive scores at least 70 out of 100. For a payment the witness graphs must also match exactly. Scores rank observations. They are not probability estimates.
2. Choose a label budget in advance. At 48 or 64 audit labels, take 16 random background cases first. At smaller budgets use only targeted audits. Remove background cases, then sample the remaining candidate group uniformly without replacement. Exclude every labeled case from automatic review counts. The network pilot experiments use their own separate training examples and then a 32-label targeted audit.
3. Let N be the remaining candidate population before the targeted audit, n the sample size and k the smaller of n and observed errors plus one. For a proposed count m of errors in the unaudited remainder, evaluate the probability of k or fewer sampled errors under a hypergeometric population with k + m errors. The upper count is the largest m whose probability exceeds 0.05. [Integer implementation](../hellix/limited.py). The method uses a single fixed draw. For related sequential sampling theory see [Waudby-Smith and Ramdas](https://arxiv.org/abs/2006.04347).
4. Require a nonempty remainder, upper count at most 15% of that remainder and no warning. With fewer than 32 labels the protocol generally has too little information. Even 32 perfect audits can fail for small groups. For 115 candidates they leave 83 and allow up to 13 errors, exceeding the ceiling.
5. [Signed verification](../hellix/batch.py) requires a locally pinned pre-draw cohort digest, seed, draw time and final dual-signed snapshot. It checks scope, service, collector roster, time order, authority separation, unique reports, exact draws and the two original signed maps on the requested payment. It retains the earlier inventory and legitimacy gates. Input files cannot set trust through a trace upload.

The 95% one-sided procedure applies to a fixed group under uniform sampling, fixed outcomes and at most one understated targeted error. It does not require independent model errors. It gives no 95% conditional promise after passing, no per-case guarantee, no guarantee for an arbitrarily selected subset that survives later evidence checks and no simultaneous guarantee over repeated draws. The system relies on independent custody of the initial commitment, a genuinely random later seed, truthful adjudicators and retention of all draws. Duplicate or substituted assignments fail validation. A dishonest custodian can still omit cases or shop for a seed. The isolated flow CLI checks consistency and does not authenticate the reviewers.

## Looking for shared failures

- Compare exact signed scores. Subtract expected matches from marginal frequencies and normalize by the possible excess. Flag at 0.85 or higher with at least 32 cases and three distinct values per stream. Withhold identical low-diversity streams as uninformative.
- Test coincident mistakes within each true class on the random background sample only. Use one-sided Fisher tests with a 0.025 cutoff per class and at least two joint errors. Hard cases can create dependence. Targeted audits are selected on agreement and cannot support this test. Two wrong targeted reviews trigger a separate warning.
- **Exploratory change.** After testing copying with altered scores, add a veto for exact directional agreement across at least 32 cases with at least eight of each sign. It can suppress honest witnesses. Report the earlier rule in `pre_direction`. The low-diversity check had already been added after seeing the first IoT-23 results. The earlier score-only comparison is retained in `initial`.

These signals cannot identify intent or prove common administration. Independently signed wrong reports can still agree. The two local predictors deliberately share training examples. A quiet diagnostic is weak evidence, especially with few random background labels.

## Signed control maps

The [generator](../lab/limited_signed.py) creates 256 synthetic payments, half with control conflicts. It perturbs two witnesses independently at nominal rates of 4% and 7%, then tests common flips, reversal and different forms of duplication. Fixed snapshots actually sign the maps and reverify the requested reports. The 100 additional draws resample the same scores. They do not represent 100 independent organizations.

At 32 labels the original noisy pair produced no reviews. At 64 the fixed snapshot issued 61 reviews with zero observed errors. Over 100 draws the policy issued reviews in 85, averaging 51.06 reviews and 0.48 errors per draw. The uniform 0.18 review screen issued none at the same budget. The old policy also checked other thresholds and support, so this comparison measures the effect of narrowing the decision as well as targeting the sample.

At 64 labels no draw passed for exact copies, constant scores, full reversal or the imposed 20% common flips. The background test alone flagged only 17 of 100 common-flip draws. Direction-only copying originally passed 28 draws. The exploratory veto stopped all 28. It needs independent testing.

## External study 1 · Frozen models

The [transfer script](../lab/limited_public.py) uses the [University of Queensland NetFlow datasets](https://staff.itee.uq.edu.au/marius/NIDS_datasets/) and the [Sarhan et al. dataset paper](https://link.springer.com/chapter/10.1007/978-3-030-72802-1_9). Shared exporters make features easier to align and limit the independence of measurement systems. [Generalizing Across Networks, December 2026](https://arxiv.org/abs/2612.17143). The [pinned files](limited-sources.json) come from the dhoogla Parquet derivatives of [UNSW-NB15](https://www.kaggle.com/datasets/dhoogla/nfunswnb15), [BoT-IoT](https://www.kaggle.com/datasets/dhoogla/nfbotiot), [ToN-IoT](https://www.kaggle.com/datasets/dhoogla/nftoniot) and [CSE-CIC-IDS2018](https://www.kaggle.com/datasets/dhoogla/nf-cse-cic-ids2018).

Train a random forest and histogram gradient booster on disjoint halves of 60,000 class-balanced UNSW vectors. Use nine flow measurements, excluding addresses, source port, labels and attack names. Deduplicate by vector, retain the first label, remove matches with any prior collection and take the first 4,096 by hash per test source. No local fitting. The labels here denote labeled attack traffic.

| New collection | Positive flows | Agreed alerts | Wrong alerts | Draws issuing reviews at 32 labels |
|---|---:|---:|---:|---:|
| BoT-IoT | 3,874 | 544 | 126 | 0 / 100 |
| ToN-IoT | 2,829 | 481 | 158 | 0 / 100 |
| CSE-CIC-IDS2018 | 184 | 1,237 | 1,224 | 0 / 100 |

Both the prior screen and the new policy withheld all natural groups even at 64 labels. Deferral is not detection. When outputs were artificially reversed, some BoT-IoT draws passed because almost 95% of the evaluated vectors were positive. Low false-review risk cannot establish detector skill or witness integrity.

## External study 2 · Small local pilots

After seeing that failure, freeze an alternative on separate collections. The [local model](../hellix/flow_audit.py) uses two views of duration, directional byte counts and total packets. Log-transform and standardize within each unlabeled batch. Use inverse-distance weighting of three locally labeled neighbors, with Euclidean and Manhattan distances on different representations. Freeze the group before drawing independent audit labels. No historical weights or target evaluation labels enter fitting. The [experiment](../lab/limited_followup.py) compares both pilots over 100 deterministic draws with independent pilot and audit sampling streams.

Each row has 4,096 distinct vectors. The following means include draws in which no reviews were issued. Pilot and audit cases count as labels, never as correct reviews.

| Collection | Positive | Mean labels used | Draws issuing reviews | Reviews | False reviews | Deferred |
|---|---:|---:|---:|---:|---:|---:|
| CTU-13 | 2,398 | 48 | 1 / 100 | 7.72 | 0.30 | 4,040.28 |
| IoT-23 | 3,848 | 48 | 32 / 100 | 1,111.80 | 24.82 | 2,936.20 |
| CICIDS2017 | 720 | 45.03 | 41 / 100 | 109.60 | 0.45 | 3,941.37 |
| HIKARI-2021 | 154 | 24.77 | 0 / 100 | 0 | 0 | 4,071.23 |
| BCCC Cloud 2024 | 1,121 | 47.63 | 1 / 100 | 3.58 | 0.16 | 4,044.79 |

With 16 pilot and at most 32 audit labels, the five rows total 1,232.70 mean reviews with 25.73 wrong and 19,033.87 deferred. IoT-23 contributes 90% of the reviews. Its high prevalence makes an all-candidate control competitive at 445.28 reviews and 27.21 errors. No issued group in these natural draws exceeded 15% mistakes. That is compatible with serious undercoverage. For example, the calculated upper count itself fell below the realized number of errors on two HIKARI draws. Neither passed. With 32 pilot examples, the five mean review counts in table order were 42.75, 1,416.92, 183.60, 0 and 6.48.

**Order of evidence.** HIKARI and BCCC were new holdouts after the low-diversity correction. At 16 pilot examples the frozen rule passed zero and two draws respectively. The later direction check reduced BCCC to one and IoT-23 from 34 to 32. Exact score copies were withheld in all five collections after the low-diversity correction. Shared 20% flips still passed 23 of 100 IoT-23 draws. A systematic shared failure can go unnoticed when the positive class dominates. Only a prospective evaluation can validate the latest rule.

The [source manifest](limited-followup-sources.json) pins data from [CTU-13](https://www.kaggle.com/datasets/dhoogla/ctu13), [IoT-23](https://www.kaggle.com/datasets/srifqi/iot-23-cleaned-data), [CICIDS2017](https://www.kaggle.com/datasets/dhoogla/cicids2017), [HIKARI-2021](https://www.kaggle.com/datasets/kk0105/allflowmeter-hikari2021) and [BCCC-cPacket Cloud DDoS 2024](https://www.kaggle.com/datasets/dhoogla/bccc-cpacket-cloud-ddos-2024). Original publications include [García et al.](https://doi.org/10.1016/j.cose.2014.05.011), [IoT-23](https://doi.org/10.5281/zenodo.4743746), [Sharafaldin et al.](https://www.scitepress.org/papers/2018/66398/66398.pdf) and [Ferriyan et al.](https://doi.org/10.3390/app11177868). Check original and derivative terms before reuse, including BCCC's noncommercial restriction. No raw datasets ship with the repository.

Exclude unknown CTU background and BCCC suspicious rows. Duration is treated as seconds except CIC microseconds, converted to milliseconds. Directional totals can represent payload or IP bytes by exporter. Collapse repeated measurement vectors and remove earlier matches within each study by hash. Conflicting labels retain the first observation. HIKARI alone had 34,456 mixed-label keys before sampling. The reported rates describe distinct vector samples, not normal traffic prevalence. The eight held-out collections are not eight independent companies. CTU and IoT-23 share institutional origins, CIC benchmarks are related and several files share a curator. These are retrospective benchmarks with synthetic and captured traffic, not field payment ground truth.

## Reproduce

```powershell
$env:OPENBLAS_NUM_THREADS=1
$env:OMP_NUM_THREADS=3
uv run --locked --group research python -m lab.limited_data
uv run --locked --group research python -m lab.limited_public
uv run --locked --group research python -m lab.limited_followup
uv run --locked --group research python -m lab.limited_signed
uv run --locked --group research python -m pytest -q
npm --prefix studio run build
```

Run `python -m lab.limited_smoke` with Playwright Chromium and Studio on port 8731. All downloaded tables stay under the ignored workspace. Freeze the study before adding further targets. The next deployment test needs independently adjudicated low-prevalence environments, precommitted sampling, measured review costs, repeated-batch error accounting and realistic failures in evidence custody.
