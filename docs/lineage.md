# 0.14 | Independent provenance and approval cycles

**Cold start remains open.** A new payer can have externally documented affiliations. The simulated verifier found 38 of 39 marked payments involving a person with no previous payment role, entirely through ownership records. The other incident left no observable difference. No field dataset available for this release contains signed ownership maps, individual witness histories, payment approvals and independently verified outcomes together.

[Protocol recorded before scoring](lineage-protocol.md) · [Public inputs](lineage-sources.json) · [Transfer results](lineage-public.json) · [Signed trials](lineage-signed.json) · [Local field evaluator](../INSTALLATION.md#independent-provenance)

## Replay in Studio

Choose **Research lab → Provenance → Replay provenance**. The demonstration contains eight focal payments and eight earlier steps. Open any numbered link in a cycle to inspect the earlier evidence.

| Case | What to inspect |
| --- | --- |
| STEP-N-0-1 | The original map omits a parent. Three registries report the same supplier and callback affiliation. Two others report a clear map. |
| STEP-N-12-1 and STEP-N-24-1 | Three and five participants complete chains with corroborated adverse history for the returning approver. |
| STEP-N-32-1 | A closed cycle without adverse history stays unresolved. |
| STEP-N-40-1 | Three misleading reports conceal a conflict. Dissent prevents support. |
| STEP-N-50-1 | Two reports cannot establish a quorum. |
| STEP-N-60-1 | A single fabricated affiliation prevents support but cannot trigger review. |
| STEP-N-70-1 | Five sources agree on the declared ownership and reliability. |

Receipt reconciliation, prior decisions and the impact finding remain visible. This release has no enforcement path.

## What changed

The [policy](../hellix/lineage.py) compares up to five signed statements about one action. Each contains a declared control graph, upstream identifiers and pre-login audit summaries for the actual three witnesses. The signature includes the action, mandate digest, approval and exact witness signatures. The local registry supplies each issuer's service, role, administrative domain, public key and expected origins. Inputs cannot configure the registry.

- Treat overlapping domains or upstream sources as a single group, including transitive overlaps through absent and suspended issuers. Reject a roster with origins shared by earlier collectors. The registry must identify upstream dependencies correctly. A signature authenticates the assertion and cannot establish that every affiliation was disclosed.
- Require complete, acyclic control maps. Exclude wrong-scope, unpinned, suspended, stale or inconsistent reports. Reject repeated issuers. If members of one group disagree about the links or audit grades, exclude their group's vote and withhold support.
- Three groups identifying the same supplier conflict, including the same controller and pair of parties, warrant review. Three favorable reports never erase a valid dissenting conflict. Support requires matching clear maps from at least three groups, reliable grades across witnesses, no valid disagreement, no cycle, a complete search and earlier support.
- For each prior 0.12-supported payment, remember payer-to-witness links within a service and supplier. Starting from the current witness, follow strictly increasing timestamps for at most four earlier links in 30 days. A path back to the current payer closes a two- to five-person cycle. Reject repeated participants. Tied events cannot provide history for one another. Return the first shortest qualifying path per role. Stop after 4,096 candidate edges per search and withhold support on truncation.
- A cycle prompts review only when at least three origin groups independently grade the returning witness adverse for the current role. The [0.13 audit thresholds](coordination.md) still apply. Older 0.12 decisions carry through. The new independent assessment can leave an uncorroborated 0.13 review unresolved. The original review remains in the record.

## Research behind the choices

The following 2026 preprints informed the design. Hellix implements a deterministic, auditable policy. The experiments here do not replicate the authors' models.

- Gao et al. study how repeated reports of a common measurement influence aggregation. We tested controlled duplication with the underlying opinions held fixed. [LLM Aggregators Count Copies Where They Should Count Sources](https://arxiv.org/abs/2612.15557)
- Berti-Equille examines dependence and the limits of discounting correlated groups. We use registered relationships instead of inferring independence from agreement. [Where Is the Truth When AI Agents Disagree?](https://arxiv.org/abs/2611.04805)
- Zhang evaluates investigators with conflicting machine evidence. We separate review, support and missing evidence and test both fabrications and omissions. [When AI Investigators Cannot Trust Their Tools](https://arxiv.org/abs/2610.41191)
- Tonekaboni and Yamauchi study sparse temporal rings and broken paths. Our controls include incomplete chains and benign closed cycles. [Sparse-ring fraud detection](https://arxiv.org/abs/2607.09704)
- Sajja et al. separate whole simulated rings for evaluation. Our cases use separate participant groups, then replay matched groups across conditions. [TravelFraudBench](https://arxiv.org/abs/2604.21093)

## External transfer

### Bidding coalitions

We used Imhof and Wallimann's [research on three-firm coalitions](https://doi.org/10.1016/j.irle.2021.106016) and [Wallimann's archive, version 1](https://data.mendeley.com/datasets/x8jwmbcpgn/1). The [evaluator](../lab/lineage_public.py) split Swiss coalition IDs into 913 training rows, 341 calibration rows and 288 holdout rows. Japanese and Italian environments were new to Hellix and excluded from fitting, scaling, imputation and threshold selection. The three markets share an academic preprocessing pipeline. The label describes a cartel period. These aggregates cannot establish individual liability or reconstruct payment approval cycles.

Compare logistic regression on mean bid dispersion, logistic regression on 36 common screens and a 300-tree balanced random forest. Model inputs exclude country, IDs, outcome and project count. Apply strict exceedance of each model's higher 99th percentile on ordinary Swiss calibration rows. One Italian row lacked a usable outcome. In Italy the identifier column has only ten distinct values among retained rows, including a common value for all ordinary records. Do not interpret row counts as independent actors.

| Market | Model | Marked rows flagged | Ordinary rows flagged | Average precision |
| --- | --- | ---: | ---: | ---: |
| Swiss holdout | Dispersion | 78 / 169 | 0 / 119 | 94.29% |
| Swiss holdout | Linear | 102 / 169 | 1 / 119 | 96.84% |
| Swiss holdout | Forest | 140 / 169 | 5 / 119 | 97.38% |
| Japan | Dispersion | 138 / 207 | 831 / 1,793 | 41.21% |
| Japan | Linear | 180 / 207 | 919 / 1,793 | 16.54% |
| Japan | Forest | 187 / 207 | 1,022 / 1,793 | 13.59% |
| Italy | Dispersion | 260 / 1,474 | 144 / 18,777 | 43.67% |
| Italy | Linear | 1,094 / 1,474 | 7,738 / 18,777 | 11.79% |
| Italy | Forest | 701 / 1,474 | 381 / 18,777 | 48.58% |

The forest flagged 57.00% of ordinary rows in Japan and 2.03% in Italy. With at most five projects the rates were 56.50% and 1.89%. Even this stratum has historical data. No frozen model met 80% recall and 1% ordinary reviews on either external market. The models remain offline.

### Repeated judgments and compromised votes

We used [Toloka Crowd-Kit's relevance-2 archive](https://github.com/Toloka/crowd-kit/blob/main/crowdkit/datasets/_loaders.py). Of 10,079 reference tasks, 8,826 had five distinct workers with consistent individual answers. The original majority missed 1,963 reference answers. Repeating each individual answer five extra times in turn changed 9,293 of 44,130 majorities. Counting each worker once preserved all original decisions, including the original errors. Worker identities are known here. This exercise provides no evidence that undeclared dependencies can be discovered.

Artificially reversing one distinct vote changed 9,249 of 44,130 decisions. Reversing two changed 28,011 of 88,260. None of the 2,416 originally unanimous and correct groups failed under either intervention. These are repeated perturbations of the same tasks. They illustrate how disagreement among accurate sources can erode fault tolerance. The perturbations imply no actual worker misconduct.

## Matched signed simulations

The [generator](../lab/lineage_signed.py) uses three seeds and 120 groups per seed. It replays the same 360 focal cases and 388 earlier payments across five conditions for 3,740 signed payment evaluations. Only the focal reports experience omissions or random loss. The copied profile declares a shared origin for the first three issuers across the service. Keys and signatures are generated locally. The earlier map and audit panel are designed to miss these cases, so 0.13 has zero hits by construction. Simulated incident labels determine whether observable evidence exists. The following results measure policy behavior under those assumptions.

| Conditions | Map hits | Full hits | False alerts | Unresolved, both classes | Marked supported | Runs passing |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Independent | 38 | 66 / 67 | 2 / 293 | 12 | 1 | 2 / 3 |
| Two false reassurances | 38 | 66 / 67 | 2 / 293 | 12 | 1 | 2 / 3 |
| Three false reassurances | 0 | 0 / 67 | 0 / 293 | 80 | 1 | 0 / 3 |
| Three share an origin | 38 | 66 / 67 | 2 / 293 | 12 | 1 | 2 / 3 |
| 30% independent report loss | 33 | 58 / 67 | 1 / 293 | 64 | 1 | 1 / 3 |

With intact reports the extra 28 detections came from completed chains with adverse history. One run missed the 1% ordinary-review target with one alert among 99 ordinary cases. The other targets require at least 80% recall and decisions on at least 80% of cases. A deferral never counts as a detection. Under three false reassurances 66 marked cases deferred and one was supported.

**No prior role.** Across all 748 payments per condition, 448 payers had previously appeared in neither a payment nor a witness role within the window. This includes earlier chain members. With intact reports there were 38 hits among 39 incidents and one false alert among 409 ordinary cases. Every hit came from the ownership checks. Cycles cannot identify an entirely new participant in this graph. The subgroup still assumes access to independent prior organizational data.

**Matched stress.** All 52 placements of zero through three misleading issuers were evaluated for concealed and invented affiliations. Three independent fabrications triggered false review in all ten placements. Three omissions left each visible conflict unresolved. In a supplementary check, declaring the three fabricators' shared source reduced their vote count to one and prevented the false review. Locally suspending one of three fabricators also prevented review. Both checks depend on external knowledge.

**Remaining failure.** Three misleading registries combined with loss of the two dissenting reports can produce false support. Five registries making the same omission can do so as well. The test suite preserves both counterexamples. A compromised trust configuration, selective reporting, aliases, longer cycles, old ownership records or connections beyond this window can defeat the checks. Keep deployment in observational mode. Obtain dated registers and independently adjudicated approval histories from new organizations before changing any operating policy.

## Reproduction

Run from the repository root after installing the [Studio dependencies](../README.md#run-studio). The first command group verifies the pinned archive hashes and generates aggregate results. The signed experiment does not require public data.

```powershell
uv sync --locked --group research --group browser
.venv\Scripts\python -m lab.lineage_data
.venv\Scripts\python -m lab.lineage_public
.venv\Scripts\python -m lab.lineage_signed
.venv\Scripts\python -m pytest -q
npm --prefix studio run build
```

With local Studio running and Playwright Chromium installed, use `.venv\Scripts\python -m lab.lineage_smoke`. The demo keys are isolated from field input. The archived public targets have now been examined and should be retired from future unseen tests.
