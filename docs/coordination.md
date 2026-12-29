# 0.13 | Who stands behind each approval?

**Research preview. Cold start remains unresolved.** An approval, order, recipient, requisition, registry entry and callback can agree even when the parties coordinate. This release checks who controls each source and whether its prior record deserves trust. No finding authorizes, blocks or reverses a payment.

[Local protocol recorded before scoring](coordination-protocol.md) · [Source fingerprints](coordination-sources.json) · [Public results](coordination-public.json) · [Signed results](coordination-signed.json) · [Field setup](../INSTALLATION.md#coordination-replay)

## Replay the evidence

Open **Research lab → Coordination → Replay approvals**. Eight new purchases share one earlier reference payment. All nine pass the earlier purchase checks. The impact finding stays inconclusive even when the purchase warrants scrutiny.

- **STEP-O-1-1** shows the supplier and callback contact under a common parent. Follow both ownership paths.
- **STEP-O-1-2** has a returning approver. Open the earlier payment to inspect the reversed roles. Two auditors report five recent errors in ten cases for the requisition witness.
- **STEP-O-1-3** shares a provider. Cases 4 and 5 have thin histories and missing ownership data. All three defer.
- **STEP-O-1-6** has two misleading audit reports. The role reversal remains visible. Case 7 shows adverse history alone. Case 8 has full support.

## What informed the design

The following 2026 preprints informed the experiments. Hellix uses transparent graph features, independently signed records and a deterministic decision policy. The studies below have different objectives and do not validate the payment policy.

| Research | Design choice |
| --- | --- |
| Diaz-Diaz, [A primer on the mathematics of signed networks](https://arxiv.org/abs/2612.20267) | Preserve positive and negative edges. Keep ownership, dependency and prior approval as distinct relations. |
| Liu et al., [PREF-Gate](https://arxiv.org/abs/2607.11212) | Restrict feature provenance and keep evaluation labels out of the decision path. |
| Regier et al., [Dynamic Link Prediction with Temporally Enhanced Signed Graph Neural Networks](https://arxiv.org/abs/2605.26290) | Compare incoming history with a richer directed temporal graph, scoring before each timestamp update. |
| Xue et al., [TAS-GNN](https://arxiv.org/abs/2603.13290) | Treat negative ratings as fallible signals that can also reflect the rater. |
| Berriaud et al., [Breaking the Illusion of Artificial Consensus](https://arxiv.org/abs/2602.24024) | Require independently provisioned auditors and test duplicated votes and correlated reports. |

## Decision contract

The [verifier](../hellix/coordination.py) preserves earlier review and undecided outcomes. Only a supported 0.12 payment enters the new checks. **Review** means an analyst should inspect a conflict. **Undecided** withholds support. **Supported** means the supplied records meet this policy. A separate receipt describes execution.

1. Verify the signed organizational map against the payment, mandate, confirmation and exact three witness signatures. Follow directed control links from the five parties to all declared parents. A controller shared by the supplier and any other party triggers review, even if other branches are missing. Other overlaps, including shared infrastructure, defer support. Reject repeated edges and control cycles. Support requires a complete declaration and coverage of every party.
2. Within a replay, store payer-to-witness relationships for previous 0.12-supported authorizations. Look for reversed roles within 30 days on the same service and supplier. Tied authorizations cannot inform each other. A reversal alone defers. Review requires adverse history for the returning witness in the current role.
3. Verify each auditor separately. Three locally pinned domains supply up to one vote each per witness. A repeated issuer invalidates the panel. Two matching admissible votes establish each conclusion. A single adverse vote cannot establish wrongdoing. Require reliable history for all three witnesses before supporting the payment.
4. Use prior audit summaries dated within 30 days strictly before login. Require at least 40 adjudications. Compute a 95% Wilson lower bound with two successes removed and an upper bound with two failures reversed. Require a lower bound of 80% and at most one error in the last ten for reliable history. An upper bound below 80% or at least four recent errors means adverse history. Other cases defer. The recent-error test uses reported counts directly. These are policy choices and sensitivity checks, without a guarantee against fabricated counts.

## Public transfer with frozen models

The [public evaluator](../lab/coordination_public.py) used five previously unused graphs. We trained only on Bitcoin OTC and YelpChi. Alpha, Wikipedia and Amazon were held out from fitting, scaling, threshold selection and feature tuning. Each temporal replay starts empty with separate identifiers. Bitcoin communities can share real participants. Identity separation across publications cannot be established.

Fit balanced logistic regression on the first 21,355 [Bitcoin OTC](https://snap.stanford.edu/data/soc-sign-bitcoin-otc.html) ratings. Use the next 7,118 for a strict cutoff above the higher 99th percentile of ordinary scores. Reserve 7,119 for source testing. Forecast negative ratings or votes from prior incoming and outgoing behavior, reciprocity, repeated edges and signed two-hop paths. The standard run observes earlier vote signs after each timestamp. The masked run hides all previous target signs without changing the model. Self votes, neutral votes, missing participants and unreadable dates are excluded. No Bitcoin rows and 27,851 Wikipedia rows were excluded.

| Network | Recipient hits | Graph hits | Graph false alerts | First incoming hits | Both parties new |
| --- | ---: | ---: | ---: | ---: | ---: |
| OTC holdout | 125 / 1,095 | 495 / 1,095 | 165 (2.74%) | 61 / 225 | 0 / 1 |
| [Bitcoin Alpha](https://snap.stanford.edu/data/soc-sign-bitcoin-alpha.html) | 221 / 1,536 | 393 / 1,536 | 89 (0.39%) | 6 / 260 | 0 / 7 |
| [Wikipedia admin votes](https://snap.stanford.edu/data/wiki-RfA.html) | 22,859 / 38,331 | 29,772 / 38,331 | 41,362 (31.31%) | 198 / 1,120 | 0 / 29 |

The calibration target failed even on the later OTC period. On Alpha, 172 additional detections cost 74 additional false alerts. On Wikipedia the false alert burden rules out that operating point. With signs masked, false alert rates reach 57.16% and 94.71% respectively. No earlier interactions means identical graph features for every pair. With only 7 and 29 negative votes in the strict cold groups, the estimates are imprecise.

The separate [CARE-GNN graphs](https://github.com/YingtongDou/CARE-GNN/tree/master/data) use Yelp review filtering and Amazon reviewer helpfulness as proxies. We excluded the first 3,305 Amazon nodes from scoring following the [DGL loader](https://github.com/dmlc/dgl/blob/master/python/dgl/data/fraud.py). The full unlabeled topology is visible, including those nodes. The Yelp split has 27,660 training, 9,002 calibration and 9,292 test nodes. Adding neighbor degree, relation degrees and overlap improved Yelp holdout detections from 19 to 42 of 1,396. On Amazon the same change raised detections from 4 to 157 of 821 but false alerts rose from 6 to 649 of 7,818 (8.30%). This is a static transfer diagnostic. None of the public labels establishes coordinated payment deception. The fitted models remain isolated from Studio decisions.

## Signed experiments

The [generator and field evaluator](../lab/coordination_signed.py) simulate four profiles, three runs per profile and 240 payers with two purchases each. All 5,760 purchases were selected to pass 0.12. This tests incremental signals under controlled assumptions. The generator assigns ownership conflicts and deteriorating audit history conditional on incident status. Simulated counts can differ across events for the same witness. These trials cannot estimate real-world effectiveness.

Each row pools 720 first purchases. False alerts are divided by ordinary purchases. Undecided includes both classes and never counts as detection. The last column counts runs meeting the predeclared 80% recall and 1% false alert limits on both first and all purchases. Studio displays the primary run and exports the repeats.

| Profile | Ownership hits | Full hits | Recall | False alerts | Undecided | Marked supported | Passing runs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard | 42 | 68 / 74 | 91.89% | 2 / 646 | 59 | 4 | 3 / 3 |
| Outsourced | 47 | 58 / 76 | 76.32% | 4 / 644 | 471 | 0 | 0 / 3 |
| One dishonest auditor | 42 | 66 / 69 | 95.65% | 3 / 651 | 79 | 1 | 3 / 3 |
| Two dishonest auditors | 36 | 36 / 75 | 48.00% | 1 / 645 | 78 | 8 | 0 / 3 |

All-purchase detections were 137/145, 123/159, 125/138 and 76/144 respectively. Different profile seeds preclude causal conclusions from cross-row differences. In the matched stress exercise, all three single misleading reports preserved review when two accurate auditors agreed. Every two-report coalition overturned the panel. The reversal kept the decision undecided. Sparse histories and duplicate auditors also deferred.

**Exploratory subgroup added after scoring.** First payment can include a previous witness. We removed anyone previously named as payer or witness in a payment envelope, leaving 360 per profile. Hits were 31/33, 34/40, 28/29 and 29/31. Every hit came from ownership alone. The generator puts these payers first in each pair, so detectable incidents in this subgroup are designed to have common control. Independent organizational records already exist for them. This is an important limitation on any cold-start claim. The original scores and thresholds remain unchanged.

## What would invalidate a decision

- An issuer can sign an incomplete ownership tree and declare it complete. A regression test demonstrates false support after one affiliation is omitted. Shared governance behind separately pinned auditors can also go undisclosed. Signatures establish attribution only.
- The approval graph sees a single supplied window. Missing history, inconsistent identifiers, longer cycles and coordination outside the service can evade these checks. A common parent can be legitimate.
- A majority of misleading reports defeats the panel. Even one can be decisive if the other two disagree. The policy requires separate domains, but does not establish independent sampling or validate the underlying adjudications.
- Field evaluation still needs multiple untouched organizations with dated ownership snapshots, independently resolved outcomes and capture gaps. Freeze the policy before import. Measure flagged and unresolved workloads, ordinary corporate affiliations and errors at actual prevalence. Retire these public targets from future unseen tests. Keep enforcement disabled.

## Reproduce

Run from the repository root. The first data step downloads the five pinned public archives to the ignored local cache. Only aggregate results ship with Studio.

```powershell
uv sync --locked --group research --group browser
.venv\Scripts\python -m lab.coordination_data
.venv\Scripts\python -m lab.coordination_public
.venv\Scripts\python -m lab.coordination_signed
.venv\Scripts\python -m pytest -q
npm --prefix studio run build
```

With Studio running on the default port and Chromium installed for Playwright, run `.venv\Scripts\python -m lab.coordination_smoke`. The sample uses a separate registry. Never import sample keys into a local deployment.
