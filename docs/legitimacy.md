# Cerberus Hellix 0.12 | Is the purchase legitimate?

**Release decision: keep the verifier in shadow mode.** A confirmed order can direct money to the correct account for a purchase nobody needs. Three additional sources let Hellix detect specific contradictions without a customer's transaction history. In controlled trials it identified 96 of 102 marked first payments under standard conditions and 16 of 90 under coordinated deception. No available field dataset combined the three signed checks with independent incident outcomes.

[Evaluation protocol](legitimacy-protocol.md) · [Signed results](legitimacy-signed.json) · [External results](legitimacy-public.json) · [Source manifest](legitimacy-sources.json) · [Field setup](../INSTALLATION.md#purchase-legitimacy-replay)

## Try the replay

Open **Research lab → Legitimacy → Replay purchases**. On the first purchase the order, approval, recipient and execution receipt match. A known contact denies that payment. Hide Audit to see the execution finding disappear while the earlier contradiction remains. The example is local and signed with demo keys.

| Transaction suffix | Evidence | 0.12 finding |
| --- | --- | --- |
| 1 | Known contact denies the purchase | Review |
| 2 | Three independent sources agree | Supported |
| 3 | A different amount was requested internally | Review |
| 4 | Supplier suspended | Review |
| 5 | Demand and callback rely on the same source | Undecided |
| 6 | Language discourages verification under time pressure | Undecided |
| 7 | Requisition cancelled | Review |
| 8 | No callback record | Undecided |

## Research and design

Literature reviewed in December 2026. The preprints motivate tests. Their reported performance is separate from all Hellix measurements.

- Wang et al., [SCAMBRIDGE](https://arxiv.org/abs/2612.26774). Psychological tactics can support human explanations. The [local extractor](../hellix/deception.py) reports six named categories using English rules. It does not reproduce the paper's language model or user study.
- Adjei et al., [Semantic Superiority vs. Forensic Efficiency](https://arxiv.org/abs/2511.20944). Compare lexical features and structural cues at an explicit false-alert budget. Carry the same source-calibrated model into another language and domain.
- Bastos et al., [Structural asymmetry as a fraud signature](https://arxiv.org/abs/2511.10957), and [Tender-Level Classifiers Miss What Co-Bidding Networks Reveal](https://doi.org/10.5281/zenodo.22850237). Relationships between sources may reveal dependence hidden by individual observations. We check shared upstream evidence and actors. No claim of reconstructing a bidder cartel or implementing the papers' network statistics.
- Bai et al., [Automatic Procurement Fraud Detection with Machine Learning](https://arxiv.org/abs/2304.10105). Test whether a small set of tender-level attributes travels across procurement systems before considering operational use.
- [NIST SP 800-161 Rev. 1 Update 1](https://csrc.nist.gov/pubs/sp/800/161/r1/upd1/final) provides supply-chain risk management context. Our supplier check consumes a standing assertion from an enrolled authority. It is not a certification or a live sanctions search.

## What the signed verifier establishes

The [verifier](../hellix/legitimacy.py) preserves earlier action and order results. It checks new evidence only when 0.11 supports the payment. Every fresh assertion must verify under its service and role and bind the exact order digest, request, checkpoint, login and signed confirmation. Three sources report the following facts.

1. **Demand.** An independent requisition existed before the purchase order. Its current status, supplier and exact requested terms must agree. A cancellation, dispute, term difference or repeated requisition ID warrants review.
2. **Standing.** An authority separately reports when this supplier was enrolled and whether it is active. Suspended and closed suppliers warrant review. An assertion about a different supplier is unusable.
3. **Callback.** A separately administered collector reports the response obtained through an established channel predating the order. Denial warrants review. No answer defers support. Hellix never contacts a person itself.

The three historical timestamps must predate the original order observation. The assertions themselves are fresh signed attestations to those records. Hellix relies on collectors for correct historical timestamps. It cannot detect a trusted provider backdating an invented record. Each authority must have an independent configured trust domain. A payer acting as their own witness, references to the order or approval as independent roots, or two witnesses sharing an actor or any declared upstream root cannot supply independent corroboration. Overlapping witnesses are withheld together. A separate valid negative can still warrant review.

The optional communications authority signs only cue categories. Two distinct cues including secrecy, changed payment instructions, bypass pressure or a promised reward can withhold otherwise positive support. An absent optional communication record has no effect. An invalid one defers support. Cues never establish fraud. The fitted external models are excluded from the signed decision path.

A requisition identifier consumed by a checked payment cannot support another payment in the same service window. Simultaneous reuse is checked as a batch. The ledger is local to the supplied snapshot. Earlier actions outside the window, missing sources, undisclosed common control, fabricated provenance and dishonest authorities remain limitations. A signed receipt is strictly downstream and gives no assurance of actual goods or services received.

## Controlled cold-start trials

Four profiles × three seeds × 300 new principals × two purchases = **7,200 signed payments**, including 3,600 first payments. All pass 0.11 by construction. The generator samples a 10% incident probability and conditions the evidence on the scenario and label. Honest processing discrepancies can also trigger review. All trials use the same [generator](../lab/legitimacy_signed.py). We did not compare these percentages directly to 0.11's different incident mix.

### First purchases pooled within each profile

| Scenario | Detected / marked | Recall | Ordinary flagged | Undecided / 900 | Marked but supported |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | 96/102 | 94.12% | 0/798 | 38 | 1 |
| Onboarding | 63/76 | 82.89% | 15/824 | 237 | 2 |
| Shared sources | 51/93 | 54.84% | 1/807 | 573 | 1 |
| Coordinated deception | 16/90 | 17.78% | 4/810 | 121 | 30 |

The first standard run found 23/39 with the independently checked requisition alone and 39/39 with all three checks. The favorable single run overstates the pooled result. Demand-only comparisons still respect the provenance checks against other supplied records.

### All purchases pooled within each profile

| Scenario | Detected / marked | Recall | Ordinary flagged | Undecided / 1,800 | Runs passing both populations |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | 188/202 | 93.07% | 3/1,598 | 82 | 3/3 |
| Onboarding | 136/170 | 80.00% | 25/1,630 | 470 | 0/3 |
| Shared sources | 92/186 | 49.46% | 2/1,614 | 1,142 | 0/3 |
| Coordinated deception | 32/175 | 18.29% | 8/1,625 | 252 | 0/3 |

Each run needs at least 80% recall and at most 1% ordinary alerts on both populations. An undecided payment remains in the denominator. A low alert count can mask severe operational burden. In the shared-source case, 63.7% of first purchases still needed evidence. The coordinated profile simulates matching assertions even on 80% of marked payments. It does not measure real-world collusion prevalence.

For coordinated deception, communication cues reduced supported marked first payments from 65 to 30, increasing unresolved decisions from 78 to 121. No additional detection was credited. The simulator deliberately associates cues with 55% of incidents and 2% of ordinary purchases. The following external tests give no basis for assuming those rates in the field.

## External generalization

Six previously unused public sources were evaluated. The two source datasets were split by hash into fit, calibration and held-out subsets. The four external targets supplied no model fitting or threshold calibration. Each task uses balanced logistic regression with a strict cutoff above the higher 99th percentile among calibration negatives. No identifier, case history or transaction label enters the features. These tests measure transfer of particular signals, not native signed-payment detection.

### Procurement

Use the logarithm of one plus participant count, visible minimum and maximum prices relative to the estimate, and relative spread. Restrict to positive prices. Ukraine provides real-bid extrema, Korea provides a ranked bidder subset, and Brazil provides bid columns. These definitions and targets differ.

| Source | Population | Found | Ordinary flagged | Average precision |
| --- | ---: | ---: | ---: | ---: |
| [Ukraine, ProZorro](https://doi.org/10.5281/zenodo.22850237) | 229 held out | 0/13 | 3/216 | 12.90% |
| [South Korea, procurement notices](https://github.com/gwiman/BAR-based-Hybrid-Deep-Learning-Framework-for-Bid-Rigging-Detection) | 1,384 | 101/483 | 622/901 | 24.01% |
| [Brazil, paving tenders](https://doi.org/10.6084/m9.figshare.31113532.v1) | 50 | No row labels | 47 total flags | Unavailable |

The Ukrainian data has 1,007 notices, with 593 training and 185 calibration examples. Its target is involvement of a bidder linked to a sanction. It does not prove collusion in that tender. Korea's publisher provides bid-rigging labels. Group rows by notice and exclude one of 1,385 notices under the input consistency and eligibility checks. The target prevalence of 34.90% exceeds model average precision. The Korean source specifies academic and non-commercial research use. It was used solely for research evaluation. No trained parameters, supplier records or raw data are bundled. Brazil measures flag volume only. A model that flags 47 of 50 notices would require substantial investigation capacity.

### Communications

Fit on [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection). Normalize Unicode and case, deduplicate normalized texts, exclude conflicting duplicate labels and exact source overlaps. Of 5,574 input rows, 3,085 trained the classifiers, 1,000 calibrated thresholds and 1,044 tested source performance. Word features use TF-IDF unigrams and bigrams. The structure comparison uses length, token count, digit fraction, unique-token fraction, longest digit run and average token length. It was specified after the initial job-transfer result and before scoring the Mozambique holdout. Its job-offer results are exploratory.

| Dataset | Word model hits | Word false alerts | Structure hits | Structure false alerts |
| --- | ---: | ---: | ---: | ---: |
| UCI holdout | 119/128 | 8/916 | 111/128 | 7/916 |
| [Job advertisements](https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction) | 200/657 | 3,728/14,785 | 632/657 | 14,413/14,785 |
| [Mozambique mobile-money SMS](https://huggingface.co/datasets/MOZNLP/MOZ-Smishing) | 9/545 | 67/2,004 | 543/545 | 978/2,004 |

The job collection retained 15,442 of 17,880 title-description pairs. The Mozambique collection retained 2,549 of 2,561 crowdsourced, predominantly Portuguese messages. The structure model's 99.63% recall in Mozambique came with a 48.80% false alert rate. Its average precision was 38.15% against 21.38% prevalence. The English rule surfaced one fraudulent job and 227 ordinary ads, and no Mozambique messages. The rule is unvalidated for payment-fraud detection. Job fraud, SMS spam and mobile-money phishing have different labels and populations.

## Reproduce and extend

Review publisher terms first. The [fetcher](../lab/legitimacy_data.py) checks pinned hashes, keeps raw inputs in the ignored local cache and reads only the necessary tables. The [analysis](../lab/legitimacy_public.py) exports aggregates. A changed source requires a new versioned study.

```powershell
uv sync --locked --group research
$env:OPENBLAS_NUM_THREADS=1
$env:OMP_NUM_THREADS=3
.venv\Scripts\python -m lab.legitimacy_data
.venv\Scripts\python -m lab.legitimacy_public
.venv\Scripts\python -m lab.legitimacy_signed
.venv\Scripts\python -m pytest -q tests/test_legitimacy.py
npm --prefix studio ci
npm --prefix studio run build
```

With Playwright and Chromium available, run `python -m lab.legitimacy_smoke` against Studio on loopback port 8731. For a new site follow the [field guide](../INSTALLATION.md#purchase-legitimacy-replay). Reserve organizations with independent procurement and call records, time-of-arrival logs, first-time legitimate vendors, measured review costs and delayed loss or delivery labels. Keep downstream outcomes for adjudication alone. Retire these six public datasets from future unseen tests.
