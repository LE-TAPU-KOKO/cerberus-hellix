# Cerberus Hellix 0.10 | What did the user authorize?

**Keep this feature in shadow mode.** In the primary simulation, checking the first payment against explicit confirmation found 22 of 51 marked actions. Adding action scope raised this to 36. Continuous checks raised it to 45. When a user confirmed misleading instructions, the same process found just 5 of 41 marked first actions. The signed messages establish what the sources asserted. They cannot establish understanding.

Open **Research lab → Action intent** to compare results, export the evidence study or replay seven transactions. In STEP-T-1-2 the user confirmed team-7, the application requested team-9 and execution matched team-9. In STEP-T-1-3 the confirmation and request agree but the receipt shows team-12. Hide Audit to remove just the later finding.

[Protocol](intent-protocol.md) · [Input pins](intent-sources.json) · [Public findings](intent-public.json) · [Signed trials](intent-signed.json) · [Collector setup](../INSTALLATION.md#transaction-intent-replay)

## Research basis

Recent preprints reviewed in December 2026 informed the engineering choices. They provide design arguments and examples. The measurements below come from the local experiments.

- Wei et al., [Taps Are Not Tasks](https://arxiv.org/abs/2612.33814). An interface action can obscure a different business effect. Compare recipient, resource, purpose and exact quantity across the independently reported approval, request and effect.
- Lourenço et al., [Securing Agentic AI with OS-Level Intent-Driven Capabilities](https://arxiv.org/abs/2612.38895). Bound authority to the task. The workstation evaluates a narrow permission and a session allowance, with no operating-system enforcement.
- Du et al., [From Vague to Precise](https://arxiv.org/abs/2612.31243). Ambiguity in natural-language policies matters. Require typed enumerations and canonical identifiers. A model cannot fill in an absent approval.
- [RFC 9396](https://www.rfc-editor.org/rfc/rfc9396.html) informed structured authorization details. [W3C Secure Payment Confirmation](https://www.w3.org/TR/secure-payment-confirmation/) informed the display and confirmation boundary. [OpenID CAEP 1.0](https://openid.net/specs/openid-caep-1_0.html) informed revocation and credential-change handling. Hellix uses its own signed event format. No standards conformance, browser payment ceremony or live CAEP subscription is claimed.

## Evidence contract

The [verifier](../hellix/intent.py) replays a bounded observation window by event time. The input is assumed to contain the records available for each decision. Historical event timestamps cannot prove real-time arrival. Where possible, retain ingestion times separately and measure late records before deployment.

1. Require an allowed [0.9 login](contact.md) with accepted device appraisal, valid possession proof, active enrollment and an independently established direct or team relationship. Bind the action to the exact signed login by ID and digest. Require the same Authorization issuer, service, principal and origin. Use a later UTC second because login conflicts resolve in one-second groups. End the session at ten minutes.
2. Verify a Continuity checkpoint before each action. Require a matching transaction, trace, checkpoint ID and login reference. The checkpoint must be at most 60 seconds old. Verify the sequence against earlier signals and action count. Missing history, ambiguous ordering and stale signals cannot support an action. Revocation, device replacement or credential change invalidates the session even if a later signal says active.
3. Verify independent Confirmation and Permission claims against locally pinned keys. Each must have been observed after login, issued before the action, still valid and at most five minutes old by observation time. Bind both signatures to one action and session. Require a fresh service-wide approval ID. Check exact verb, resource, recipient, purpose, unit and positive integer quantity. Pay uses minor currency units, export uses rows and grant uses permissions. Require an exact target and compare quantity to the separate policy maximum.
4. Compare prior allowed quantities plus this request against the current signed session limit for that verb and unit. Prior observed allows count even if Hellix would have flagged them. Denials consume no budget. This is authorized volume, with no currency conversion, settlement, refund or durable reservation. Duplicate approval checks and running totals apply only inside the supplied window.
5. Output **review** for observed conflicts, **undecided** for unresolved checks and **supported** for aligned evidence. An independently verified negative can justify review despite other missing signals. None changes the impact verdict, executes an action or grants access.
6. Separately compare a uniquely linked Audit receipt against the requested terms. Require an independent domain, matching authorization ID, service, actor, session, trace and transaction, plus execution within five minutes after authorization. Missing, ambiguous or unverified evidence cannot prove execution. A matched receipt can still describe an unauthorized action.

## Previously unused external records

Four real historical publications were reserved for separate tests of the component assumptions. Schemas and event names were inspected before scoring. Each has a different target. None supplies the combination of signed login, independent transaction confirmation, live policy, continuity, execution and adjudicated compromise. They cannot establish end-to-end detection accuracy. The [analysis](../lab/intent_public.py) never converts public rows into signed approvals.

| Source | Test | Finding |
| --- | --- | --- |
| [Amazon employee access](https://www.kaggle.com/c/amazon-employee-access-challenge) · [OpenML](https://www.openml.org/d/4135) | Predict historical denials under manager and resource shift | On 6,435 requests from 875 held-out managers, roles caught 16/366 denials. Adding resource ID caught 32/366 at the same 69 false alerts. Both missed all 59 denials among 1,108 requests for resources absent from training and calibration. |
| [BPI Challenge 2017](https://doi.org/10.4121/uuid:5f3067df-f10b-45da-b98b-86ae4c7a310b) | Resolve a loan acceptance to its earlier active offer | All 17,228 acceptances across a corpus of 31,509 applications linked uniquely by ID. 5,050 had multiple earlier creations. Taking the latest creation would be wrong 1,191 times. Accepted amounts differed from initial requests 5,458 times. |
| [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1) | Check earlier order, goods and invoice values at first clearance | Of 251,734 items, 236,192 required three-way matching. 153,306 matched, 29,757 were ambiguous, 52,818 had no clearance, 97 lacked required evidence and 214 had value differences. Three company codes come from one group. |
| [Olist Brazilian commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) | Compare item and shipping totals with recorded payments | Across 99,441 orders, 776 lacked complete rows. Counting all payments reduced mismatches from 3,486 to 576. Among 96,374 first observed orders, 713 lacked complete rows and mismatches fell from 3,341 to 553. |

Amazon used SHA-256 manager partitions of 2,512 training, 856 calibration and 875 test managers. The split sizes were 20,072, 6,262 and 6,435 rows. Fit one-hot encoders and logistic models on training only. Flag scores strictly above the higher 99th percentile of calibration approvals. Held-out average precision rose from 5.69% with a constant prior to 12.45% with roles and 15.95% with roles and resource ID. The latter still flagged 14 approvals on unseen resources without catching any denials. Employee identities and reliable chronology are unavailable.

For loans, omit selected and accepted flags at creation. Exclude earlier refusals and cancellations from active links. The naive comparator uses the most recently created offer. For procurement, withhold on changes, splits, reversals and relevant timestamp ties. For orders, retain tied earliest purchase timestamps per customer token, compare exact cents and count all 2,936 split-payment orders. Payment sequencing lacks decision times. All payment checks are retrospective. Renegotiation, denials and reconciliation discrepancies are distinct from verified misuse.

## Controlled signed study

Four profiles × three seeds × 600 new sessions × four actions = **28,800 actions**. Fresh service keys and device keys exercise the full verifier. The profiles share one [simulator](../lab/intent_signed.py) and its assumptions. Each session has a 32% chance of one marked action in a random position. Ordinary actions can contain conflicts. Misled approvers generate ordinary-looking signed evidence for a fraction of marked actions. The simulated issue probabilities and seeds are fixed in code. No detector is fitted to these trials.

### First actions in the primary run

| Profile | Login alone | + Confirmation | + Permission | Continuous | Recall, 95% Wilson interval | Ordinary flagged | Undecided | Marked yet supported |
| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Payments | 0 | 22 | 36 | 45/51 | 88.24% (76.62–94.50%) | 3 (0.55%) | 9 | 6 |
| Team exports | 0 | 22 | 41 | 52/58 | 89.66% (79.21–95.17%) | 4 (0.74%) | 35 | 5 |
| Disrupted evidence | 0 | 16 | 28 | 35/46 | 76.09% (62.06–86.09%) | 4 (0.72%) | 286 | 0 |
| Misled approver | 0 | 2 | 4 | 5/41 | 12.20% (5.32–25.54%) | 3 (0.54%) | 22 | 33 |

Each row includes 600 first actions. The first three numeric columns count marked actions found. Every login has a valid grant by construction. The first-action recall on the two repeats was 91.67% and 93.48% for payments, 86.84% and 81.82% for exports, 76.00% and 83.33% with disrupted evidence and 17.65% and 23.40% for misled approvers. These intervals describe finite synthetic samples within each profile. They exclude uncertainty about transfer to a real population.

### Whole sessions in the primary run

| Profile | Continuous hits | Recall | Ordinary flagged | Undecided | Marked yet supported |
| --- | ---: | ---: | ---: | ---: | ---: |
| Payments | 166/181 | 91.71% | 75 (3.38%) | 72 | 13 |
| Team exports | 175/201 | 87.06% | 104 (4.73%) | 248 | 20 |
| Disrupted evidence | 151/203 | 74.38% | 56 (2.55%) | 1,466 | 5 |
| Misled approver | 29/173 | 16.76% | 37 (1.66%) | 112 | 132 |

All marked actions count toward recall, including undecided cases. The denominator for ordinary alerts includes all unmarked actions. Only the originally selected incident is labeled. Subsequent attempts in an invalidated session can legitimately conflict with policy. They still count against the action-level budget. In payments, 45 of 75 false alerts involved invalidated sessions and another 16 exceeded the cumulative limit. In exports the counts were 68 and 21 of 104. Repeated actions within a session are correlated.

A separate receipt trial identified all 1,197 injected recipient changes across the twelve runs. Every simulation supplied a clean independent receipt. Exact equality makes this a functional check. It says nothing about missing audit infrastructure, capture delays or the honesty of the authority.

### Release decision

The predeclared target required at least 80% recall and at most 1% of ordinary actions flagged on first and all actions in every profile. **No profile met both tests in the primary run.** After the first run, missing-action sequence validation and audit-domain isolation were tightened. A rerun preserved decisions and changed some missing-history reason labels. The false-alert breakdown was added as a diagnostic. No cutoff was chosen from the test results.

The next prospective trial should collect independently authorized business instructions created before the session, a verified recipient directory and outcomes adjudicated without these scores. Include legitimate amendments and cases where the approver was misled. Measure the burden per person and per session alongside the frozen action metrics. Hold out entire new organizations and preserve first-observation windows, outages and reporting delays. Retire these four public sources from future unseen evaluations.

## Reproduction

Run in the project root with Python 3.12 and uv. Review publisher terms before downloading. The [download script](../lab/intent_data.py) uses versioned Kaggle copies under the ignored local data directory and checks SHA-256 against the manifest. Derived reports contain aggregates. Rebuild Studio after regenerating them.

```powershell
uv sync --locked --group research
$env:OPENBLAS_NUM_THREADS=1
$env:OMP_NUM_THREADS=3
.venv\Scripts\python -m lab.intent_data
.venv\Scripts\python -m lab.intent_public
.venv\Scripts\python -m lab.intent_signed
.venv\Scripts\python -m pytest -q tests/test_intent.py
npm --prefix studio ci
npm --prefix studio run build
```

Run `python -m lab.intent_smoke` with Playwright and Chromium installed while Studio is listening on loopback port 8731. The [field evaluator](../INSTALLATION.md#transaction-intent-replay) uses local registry pins and external labels. Keep prospective results separate from simulated outcomes.
