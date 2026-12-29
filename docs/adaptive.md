# 0.17 | Can the evidence sources be trusted?

**Decision.** Keep adaptive verification opt-in and read-only. It can stop spending on verifiers with a history of misleading answers. It cannot establish the truth of a disputed payment when all credible channels are missing. In the two-source failure it avoided the previous 128 false reviews by deferring every case. The previous unanimous policy also avoided all those errors. The improvement over unanimity was the number of reads, 14 versus 520.

[Evaluation protocol and amendments](adaptive-protocol.md) · [Signed replay](adaptive-signed.json) · [External replay](adaptive-public.json) · [Input fingerprints](adaptive-sources.json) · [Field setup](../INSTALLATION.md#adaptive-evidence-trust)

## Demo

Open **Research lab → Adaptive trust**. Change the source integrity setting, inspect the final 128 cases and move the cost-per-audit slider. Open **Replay adaptive trust → Verify evidence**. Two lost lineage reports are recovered. The three control checks cost 0.16 units and agree on a conflict. Changing the policy to **Costly reads** defers before any new read. **Joint patterns** shows the 22 matching audit outcomes in a simulated history of 48. The receipt download includes the trace digest, audit commitment, source observations and the sequence of checks. A signed original recovered without a delivered payment remains a separate retrieval operation.

## What informed the implementation

- [Ghasemi and Crowley, Learning When to Trust in Contextual Social Bandits](https://arxiv.org/abs/2603.13356) motivated testing a majority that becomes unreliable only on positive cases, along with a separate delayed audit channel. This implementation uses class-specific rolling counts and does not inherit their theoretical guarantee.
- [Tenali et al., Reliable Fusion of Conflicting Experts](https://arxiv.org/abs/2609.27913) motivated varying credibility across inputs. The optional joint approach uses empirical answer combinations.
- [Singer et al., On the Calibration of Crowdsourcing Aggregators](https://arxiv.org/abs/2610.16815) motivates reporting actual mistakes and deferrals alongside model estimates. The range in Studio is a sensitivity check. It has no calibrated coverage guarantee.
- [Rashid et al., Stop Early, Stay Simple](https://arxiv.org/abs/2611.21695) and [Yang et al., Uncertainty Is Not Always the Value of Computation](https://arxiv.org/abs/2612.09562) motivated comparing fixed rules with sequential acquisition under variable evidence quality. [Alves et al., Cost-Sensitive Learning to Defer](https://arxiv.org/abs/2403.06906) informed the separate error and delay costs. Capacity constraints and queue times remain outside this experiment.

## Mechanism

**Independent feedback.** A local ledger records the three historical binary graph assessments and the adjudicated presence of a supplier control conflict. Two distinct reviewers sign the same ordered ledger. The service, roster and ledger commitment are pinned. Keys, administrative domains and declared roots must be distinct from each other and from collectors. Reject duplicate authorization IDs or scopes, reuse of the target, noncausal timestamps and checkpoints older than 30 days at the payment. Use outcomes resolved within the preceding 90 days. Invalid history causes deferral. A valid empty ledger starts the prior. The ledger is a joint attestation of historical reports and outcomes. Its contents still depend on honest adjudication and local protection against rollback.

**Marginal trust.** Keep up to 32 adjudicated outcomes per class and source. Estimate sensitivity and specificity separately using (correct + 3) / (observations + 4). Two errors among the last three outcomes of either class trigger a temporary suspension. Later independent audits can reinstate the source, including while the verifier skips it. Neither consensus nor the verifier's own decision supplies a training label.

**Action selection.** Begin at reference odds of one. For each acquired report multiply by the corresponding likelihood ratio clipped to [1/12, 12]. Compute the risk with all acquired reports and with each one removed in turn. Score a review at 8 times one minus the lowest conflict estimate. Score support at 40 times the highest estimate. Compare with delay at 2. The decision tree enumerates the expected continuation loss for every available next read and both answers, within the chosen budget. Stop on ties. Read prices are 0.03, 0.05 and 0.08 in dispatch, settlement, control order. Expensive reads use 0.90, 1 and 1.20. Urgent mode prices delay at 5. These are relative research costs, unrelated to measured money, workload or prevalence. The action model assumes conditionally independent reports. Missing or failed observations defer. A failed read is charged.

The marginal policy requires agreement from every eligible source and at least two matching control conflicts for review. Support requires all three clear maps, matching archival evidence, earlier legitimacy and coordination checks, and the matching receipt. Tightening the review threshold to three remains possible. Missing observations, different controllers or conflicting copies can veto the modeled proposal. The outer decision in the downloaded receipt is authoritative.

**Exploratory joint policy.** After the first four external runs exposed poor coverage, we added a table over the last 256 audits of the same ordered panel. For answer patterns with at least 12 examples, charge one additional pessimistic error and require the last two audit labels to agree with the proposal. Estimate branch frequencies with one extra count per pattern. The policy uses pattern rejection in place of per-source suspension once sufficient history exists. It may ask a flagged source to evaluate a pattern. It still requires matching conflict evidence or three clean maps. Until any pattern has enough data, it uses the marginal rule. This variant is exploratory and should remain separate from the default.

## Signed stress grid

Seven regimes each replay 256 matched simulated conditions from the previous study in stable hash order. Each condition carries a signed action, log, earlier checks and three observations authenticated through pinned inventories. The simulator supplies delayed audit labels directly to the policy history. Separate field and demo tests verify actual ledger signatures. The audit feed includes every fourth case starting with the first, delayed by four positions, so 63 outcomes arrive in time. A dense run delivers 252. Audit selection is independent of verifier reads. Full JSON includes the second half, cold, dense, strict, joint, high price and high delay policies.

| Source regime | Correct | Wrong support | False review | Deferred | Reads | Adaptive loss | 0.16 two-vote loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| Accurate | 130 | 0 | 0 | 126 | 516 | 276.58 | 272.64 |
| One misleading | 120 | 0 | 0 | 136 | 384 | 294.48 | 296.96 |
| Two misleading | 0 | 0 | 0 | 256 | 14 | 512.63 | 1,300.80 |
| Two change halfway | 59 | 0 | 0 | 197 | 258 | 406.01 | 762.64 |
| Two conceal conflicts | 0 | 0 | 0 | 256 | 16 | 512.48 | 528.96 |
| All misleading | 0 | 0 | 3 | 253 | 14 | 530.63 | 1,452.80 |
| All misleading and audit labels inverted | 0 | 4 | 128 | 124 | 520 | 1,456.84 | 1,452.80 |

Correct decisions combine supported ordinary payments and appropriate reviews. Always deferring costs 512. With one misleading source the original rule correctly decided 128 cases using 768 reads. Adaptation saved 384 reads while losing eight correct decisions. Its 2.48-unit cost advantage disappears above 2.48 / 63 ≈ 0.0394 per delivered audit. With two switching sources, all 59 correct adaptive decisions occurred before the switch. Afterward the verifier deferred every case. With all three sources wrong, three false reviews occurred before suspension. If both adjudicators endorse misleading reports, there is no remaining independent basis for correction.

## Previously unused data

The target order is a deterministic hash permutation. All histories reset between datasets. The original-signal runs use no injected failures. The second run reverses the first two panel positions after the midpoint. Actual timestamps and audit labor were unavailable. Public runs share the decision kernel with the signed system, with the earlier payment-specific eligibility gate held open. They test evidence fusion only. The time order, audits and prices are modeled.

| Original reports | Cases | 0.16 two votes | Unanimous | No feedback | Sparse audits | Joint patterns |
|---|---:|---:|---:|---:|---:|---:|
| Phishing Websites | 5,721 | 2.500 | 1.300 | 1.385 | 1.984 | 1.443 |
| PhiUSIIL | 10,000 | 0.787 | 0.943 | 1.642 | 1.372 | 0.881 |
| HITspam | 100 | 11.833 | 11.840 | 2.342 | 2.359 | 2.359 |
| Bluebirds | 108 | 7.419 | 7.487 | 2.042 | 1.998 | 1.998 |
| Website Phishing, subsequent holdout | 587 | 10.450 | 9.323 | 3.137 | 2.000 | 2.000 |

Values are mean realized loss per case at the base prices, with audit price zero. Always deferring costs 2. The slider adds the chosen unit price for each outcome delivered during the interval. It reprices the replay without changing the acquisition decisions. The external cases are observational proxies from different collections. Sources within each panel need not be independent. No claim about protection at a previously unseen customer follows from this table.

- [UCI 327 Phishing Websites](https://archive.ics.uci.edu/dataset/327/phishing+websites). Use the training file, collapse identical predictor vectors and discard 64 conflicting groups from 5,785 unique vectors. Three indicators stand in for reports. The sparse policy made 61 correct decisions and deferred 5,660. Joint patterns made 2,189 correct decisions, 121 false reviews and 3,411 deferrals. Unanimity had lower mean loss.
- [UCI 967 PhiUSIIL](https://archive.ics.uci.edu/dataset/967/phiusil-phishing-url-dataset). Use the first 10,000 domains in hash order from 220,086 normalized domains. Use only precomputed HTTPS, social and copyright indicators. No sites are visited. On the original reports, two votes had the lowest cost among the displayed rules. With two signals reversed halfway, the joint policy cost 1.453 per case versus 2.934 for two votes. This reversal is an intervention.
- [Ipeirotis, HITspam CrowdFlower](https://github.com/ipeirotis/Get-Another-Label/tree/master/data/HITspam-UsingCrowdflower) and [Welinder, Bluebirds](https://github.com/welinder/cubam/tree/public/demo/bluebirds), found via [TrentoCrowdAI](https://github.com/TrentoCrowdAI/crowdsourced-datasets). Select three distinct workers per reference item by hashed identifier. The 100 usable spam panels were unanimous, including 34 incorrect answers. Do not interpret identical votes as independent corroboration. Only three workers populate the selected Bluebirds panels. Sparse feedback left 92 spam and 107 bird cases undecided.
- [UCI 379 Website Phishing](https://archive.ics.uci.edu/dataset/379/website+phishing). Reserved after the joint variant was designed. The published class frequencies match the file. Exclude 103 suspicious outcomes and 38 inconsistent groups from 625 distinct binary-target predictor groups. The frozen indicator rule performed poorly. Both adaptive variants deferred all 587 original cases after five reads in total. Their actual loss slightly exceeds always deferring, hidden by rounding. This holdout is a failed transfer. The two UCI website collections can share upstream feeds. No native website identifiers are available in those ARFF files to rule out overlap.

## Reproduce and extend

```powershell
uv run --locked --group research python -m lab.adaptive_data
uv run --locked --group research python -m lab.adaptive_public
uv run --locked --group research python -m lab.adaptive_signed
uv run --locked --group research python -m pytest tests/test_adaptive.py -q
npm --prefix studio run build
```

The first step fetches only the [pinned public archives and label files](adaptive-sources.json) to the ignored local cache. Results contain aggregate counts. The new streams are now used and must be excluded from future unseen evaluations. The next test needs independently adjudicated, time-ordered recordings from new organizations, including true audit delays, shared infrastructure and actual manual investigation costs. Measure the net utility of obtaining those audits before changing deployment defaults.

