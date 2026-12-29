# Cerberus Hellix 0.8 · Domain transfer and verifier reliability

**Decision — keep all 0.8 outputs in shadow mode.** The frozen joint model missed every marked first login in the only new publication with such marks. It also exceeded 1% background alerts on every full stream. Independent audit history limited damage from a simulated verifier failure. With healthy verification the same protection reduced recall.

Open **Research lab → Domain shift** for the comparison, intervention controls, two additional holdouts, verifier simulation and JSON export. **Inspect signed example** shows what happens with a fully signed conflict and no audit history. The system sends no challenges and leaves the investigation verdict unchanged.

## Research translated into tests

* Use entire new publications to test transfer. [Generalizing Across Networks, December 2026](https://arxiv.org/abs/2612.17143) considers transfer across intrusion datasets. We test authentication streams with different labels and collection processes. [Sagawa et al.](https://arxiv.org/abs/1911.08731) motivate the group DRO comparison and attention to the worst group.
* Make the intervention explicit. [Cao et al., December 2026](https://arxiv.org/abs/2612.07642) study same-unit intervention pairs. [Ng et al., April 2026](https://arxiv.org/abs/2604.23800) study identification across environments. We specify two known measurement interventions. The experiments do not establish the true latent causes of compromise. These are independent implementations inspired by the papers.
* Keep missing outcomes visible. [Hidden Tails, November 2026](https://arxiv.org/abs/2611.12713) explains the uncertainty that selective labels leave unresolved. Our local audit compiler requires independent adjudication of the supplied stream, including unselected logins. The response model estimates quality within recommended requests only. It cannot establish quality for unrequested checks.

## What was frozen

The [protocol](domain-protocol.md) records the primary comparison, a development-only amendment, and the subsequent two-publication follow-up. All five target publications are now spent. No target label fitting, target normalization over future events, network calls or live enforcement occurs in the scorer. The first three datasets were inspected for schema and binary encodings before scoring. No claim of third-party preregistration.

The training sources were [enterprise](inductive-sources.json), [sessions](cold-context.json), [AnomX and FinnGen](select-sources.json). Brady had zero marked events in its chronological training prefix, so it contributed only to threshold calibration. Site scores use local history up to the previous whole second. An account with several events in its first second contributes several first observations. Place means subnet, city or country. Device means host, profile, device token or absent, depending on telemetry. Absolute IDs, dates, success, post-login outcomes, optional verifiers and scenario fields are excluded. These proxies have different measurement quality.

[Feature and inference code](../hellix/domain.py) uses 14 features for prior counts, gap, local frequency, personal novelty, time and device visibility. Clock and device outputs are children of the measurement process in the assumed causal model. Changing display offset or suppressing the device channel leaves event order, canonical hour frequency, weekend and label unchanged. If device visibility depends on the incident, hiding it can discard genuine evidence.

[Training](../lab/domain_eval.py) compares relative place rarity with four 16-unit tanh encoders. Each neural model averages seeds 17, 29 and 43. Each of 400 AdamW steps samples 48 observations per class per training site. Group DRO updates log site weights by 0.08 times site loss before softmax. Paired training averages the factual and altered binary losses and adds five times the mean squared latent displacement. The twin shifts the display by eight hours and suppresses device telemetry. The joint model combines both. Each fitted network is checked against portable NumPy inference. The [frozen cards](domain-models.json) include thresholds and site weights.

Training stops before the 80% timestamp boundary. Each cutoff is the maximum site-specific 99th percentile of background scores in the chronological calibration tails. Threshold comparisons are strict. Class balancing means a sigmoid score cannot be interpreted as the probability of an incident. The release screen requires 80% recall and at most 1% background flags, separately for all and first logins at each site. Undefined recall cannot pass. A background flag is measured against the publisher's label. These labels need not identify confirmed compromise.

## Primary external results

| Synthetic publication | Logins | Joint hits / marked | Recall | Background flags | Background rate |
|---|---:|---:|---:|---:|---:|
| [Identity Risk](https://github.com/Drakeion2532/identity-risk-engine) | 18,457 | 176 / 701 | 25.11% | 640 | 3.60% |
| [ATO Risk Scoring](https://github.com/Addin2nd/ato-risk-scoring) | 332,869 | 321 / 651 | 49.31% | 67,719 | 20.38% |
| [IntruX](https://github.com/IshikaBanga26/IntruX) | 3,179 | 54 / 173 | 31.21% | 818 | 27.21% |

[Input hashes](domain-sources.json) and [all model results](domain-results.json) include the data needed to inspect the comparison. These are different generators. We did not establish statistical independence or validate production users. Identity Risk and IntruX use publisher attack flags. ATO uses account takeover. City and device are the only categorical inputs after actor grouping.

**Consistency improved while detection failed.** On ATO, hiding device telemetry and shifting the display by −5 hours reduced average absolute score movement from 0.3271 under balanced ERM to 0.0387 for the joint model. Flips fell from 117,456 to 42,692. Yet balanced ERM flagged only 4,303 background logins. Place rarity alone exceeded the joint model's average precision on all three publications. Its frozen threshold produced zero hits. A better ranking does not ensure a usable operating point.

No first observation was marked among 400, 2,500 and 50 respectively. [Reset replay](domain-reset.json) was designed after that finding. We discarded all history at each stream's midpoint, retaining ties, then re-encoded the suffix from empty. All five methods missed 9, 3 and 2 marked first observations respectively. This is an exploratory installation simulation on reused streams.

## Two additional unseen publications

We locked the same cards again before testing [game administration](https://www.kaggle.com/datasets/prajwalnayakat/ueba-insider-threat-and-attack-detection) and the English portion of the [SOC sample](https://www.kaggle.com/datasets/mtmnq2025/cybersecurity-soc-siem-attack-logs-100k-sample). See [pinned source versions and code](../lab/domain_extra.py) and [per-site results](domain-extra.json). Only login actions enter from the game data. We separate SOC histories by site. Its 25 synthetic site IDs share one generator. Translations are excluded.

| Publication and scope | Logins | Joint hits / marked | False alerts | Online rank hits | Online rank false alerts |
|---|---:|---:|---:|---:|---:|
| Game administrators | 577 | 14 / 439 | 9 | 3 | 0 |
| SOC, all | 35,000 | 212 / 1,200 | 11,713 | 23 | 154 |
| SOC, first | 12,522 | 0 / 69 | 0 | 0 | 4 |

All 25 SOC sites had at least one marked first event. The highest first score was 0.6232 against a cutoff of 0.7100. First-event average precision was 1.33%, with 0.55% marked. The SOC label denotes attack-chain membership. The online rank policy uses the upper 1% of a site's earlier scores within the same first/returning stratum, counting ties conservatively and including the current observation in the rank. It cannot alert until 99 prior observations exist. It reduced full-stream SOC background load to 0.46% at 1.92% recall. None of the methods passed.

[Exploratory specialist](../lab/domain_history.py) retrained only on the same development sources, stripping account history from every example while keeping population features. The [diagnostic](domain-history.json) found 0 of 69 again with 25 background alerts. Designing this variant after observing the holdouts prevents a fresh-test claim. The next experiment should collect independent device enrollment and identity evidence at first contact, including legitimate new accounts. Further tuning on these five publications cannot validate generalization.

## Reliability-aware verification

[Runtime](../hellix/reliability.py) accepts only the [0.7 authenticated response path](selective.md). A separate local ledger binds each audit to service, verification issuer, method, trust domain and key. An audit may contribute only after its outcome became available and for 30 days after login. Read at most the last 400 available observations. Exclude the same event, reject duplicate adjudications and isolate demo traffic. Uploading evidence cannot enroll an issuer or train a verifier.

Require 30 background and 10 positive audits, with a Wilson lower bound of at least 50% on availability. Veto a rise in conflicts when the last 40 audited background events have a lower bound above the preceding background upper bound with at least 40 older examples. Estimate each reply's frequency separately by class, including unavailable outcomes in the denominators. A conflict can raise odds only if the positive lower bound exceeds the background upper bound. A consistent result can lower them only under the reverse inequality. Multiply prior odds by the likelihood ratio closest to one and propagate the corner ratios through the prior range. A missing, invalid, inconclusive or unavailable response retains the original estimate. These marginal Wilson intervals are sensitivity checks. Dependencies, repeated testing and changing populations prevent a joint coverage guarantee.

[Signed simulation](../lab/domain_verify.py) uses one matched stream of 4,800 synthetic first logins per condition, four ephemeral signing domains, a 50-event adjudication delay and 94% availability except during the outage. The conditional conflict rates for marked/background events are 96%/1% when healthy and 6%/83% after reversal. Each method issues the same recommendations. The gate controls whether a reply can update the estimate. This does not save the cost of requesting evidence.

| Second half, 2,400 logins and 199 marks | Used | Hits | False alerts | Undecided | Brier loss |
|---|---:|---:|---:|---:|---:|
| No check | 0 | 72 | 2 | 864 | 0.02784 |
| Healthy, fixed | 644 | 164 | 5 | 314 | 0.00820 |
| Healthy, audited | 644 | 144 | 3 | 336 | 0.00877 |
| Reversed, fixed | 644 | 75 | 442 | 316 | 0.21490 |
| Reversed, audited | 34 | 72 | 4 | 853 | 0.03178 |

[Complete results](domain-verification.json) include the initial half and the first 50 events after midpoint. Brier loss uses 2,225 scored second-half cases. Recall counts all marked logins, including those without complete context. During reversal the audited policy was worse than ignoring checks entirely. During total outage it matched the prior. Three [additional paired runs](domain-repeat.json) with seeds 805–807 saw 1–9 false alerts after reversal versus 424–445 under fixed assumptions. These simulations cannot measure real issuer reliability or human response costs.

## Reproduction

Use a separate environment if Studio is running. Fitting replaces the local model card. Rebuild Studio and restart after refreshing reports. Model hashes cover the exact serialized bytes. Library, platform or line ending differences can change bytes.

```powershell
uv sync --locked --group research --group training
$env:OPENBLAS_NUM_THREADS=1
$env:OMP_NUM_THREADS=3
.venv\Scripts\python -m lab.domain_data --development
.venv\Scripts\python -m lab.domain_eval fit
.venv\Scripts\python -m lab.domain_data
.venv\Scripts\python -m lab.domain_eval test
.venv\Scripts\python -m lab.domain_reset
.venv\Scripts\python -m lab.domain_extra
.venv\Scripts\python -m lab.domain_history
.venv\Scripts\python -m lab.domain_verify
.venv\Scripts\python -m lab.domain_repeat
.venv\Scripts\python -m pytest -q
npm --prefix studio run build
```

For native evaluation and audit setup see [installation](../INSTALLATION.md#domain-transfer-and-verifier-audits). Run `python -m lab.domain_smoke` with Playwright, Chromium and the built Studio on port 8731.
