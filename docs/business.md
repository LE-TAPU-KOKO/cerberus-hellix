# Cerberus Hellix 0.11 | When a valid approval hides a misleading instruction

**Decision: shadow mode only.** The new check catches conflicts between a confirmed payment, an earlier business instruction and an independently reported account holder. Across three controlled runs it flagged 125 of 129 marked first payments in the routine scenario. It flagged only 21 of 125 in the scenario where most deception also appeared in the original paperwork. Evidence that a supplier owns an account cannot establish that the buyer needed the purchase or that the supplier will deliver.

[Local evaluation protocol](business-protocol.md) · [Controlled results](business-signed.json) · [Public linkage](business-public.json) · [Source pins](business-sources.json) · [UK rate check](business-psr.json) · [Collector guide](../INSTALLATION.md#business-intent-replay)

## Replay the evidence

Open **Research lab → Business intent → Replay payments**. STEP-B-1-1 has a valid login, user confirmation, action permission and matching execution receipt. The original instruction names team-2. The payment went to team-7, whose independently reported holder is supplier-8. The declared and expected supplier is supplier-7. Studio displays the earlier action result and the business conflict separately. Hide Audit and the execution evidence disappears while the business finding remains.

The remaining examples cover a clean payment, holder mismatch alone, a changed amount, a superseded instruction, a current amendment, a close match and a withdrawn mandate. These are signed fixtures. The original attack-outcome policy stays unchanged.

## Research translated into checks

Reviewed December 2026. These papers informed design choices. The project reports its own measurements.

- You et al., [SoK: Trust Boundaries Between Agent Commerce Protocols and Crypto Wallets](https://arxiv.org/abs/2612.03456). Trace each payment fact to the authority that can establish it. Keep the legal supplier and destination account distinct. An independently signed holder check addresses a gap between merchant identity and payment destination.
- Huang et al., [Beyond Payment Verification](https://arxiv.org/abs/2612.20927). A locally valid authorization may still violate the wider lifecycle. Bind checks to the same order, actor and payment. Track consumption across sessions and require a fresh status for the signed revision.
- Chen et al., [The Price of Autonomy](https://arxiv.org/abs/2612.36511). The study examines defects across agent-payment implementations. This release tests the joints between evidence producers, including wrong roles, stale answers, swapped assertions and mismatched identifiers.
- Zeimarani, [PixSim](https://arxiv.org/abs/2609.30684). Review capacity matters before irreversible settlement. We report ordinary alerts and unresolved actions separately, including the effect of degraded coverage. No settlement or recovery simulator is claimed here.
- The [European Payments Council verification scheme](https://www.europeanpaymentscouncil.eu/what-we-do/other-schemes/verification-payee) distinguishes matches, close matches, mismatches and unavailable checks. Hellix requires an additional stable legal holder ID for positive support. This custom format has no live bank connection or scheme certification.

## Evidence and decision order

1. [0.10](intent.md) verifies device and login, authorization, confirmation, action scope, continuity and limits. Preserve existing alerts or deferrals. Evaluate new business conflicts only on supported payments.
2. The buyer's independent system signs the order before login. Its service, principal, order ID, revision, exact terms, legal supplier and expiry are bound together. A new signed status from the same issuer identifies the exact document digest. Current revisions are compared field by field. A superseded order defers the comparison. A withdrawal, consumed order or observed repeated use warrants review.
3. Another authority resolves the exact account. The signed answer must bind the service, trace, payment, supplier, order, session, request and checkpoint. Recheck the resolved holder ID against the declared supplier. Mismatch or closure warrants review. Missing, stale, close and unavailable responses cannot establish ownership. A verified conflict on one side can still trigger review when the other side is missing.
4. Both fresh checks must follow confirmation issuance or share its timestamp and be at most 60 seconds old when authorized. The original order must predate login. The verifier relies on independently trustworthy clocks, key custody and collector processes. It cannot prove a source did not backdate a record.
5. Only two affirmative checks can support a payment. A possible misled approval means the action was confirmed and conflicting evidence was found. Clerical errors and legitimate changes can produce the same finding. The verifier never infers a person's mental state or initiates a transfer.

The [implementation](../hellix/business.py) uses signed allow records to reserve an order ID within the service for the observed window, including concurrent uses. This is conservative even if a previous allow later proves erroneous. No durable ledger, global uniqueness, atomic reservation, or live vendor callback is provided. Keep these controls upstream. No receipt, future transaction or incident label is used to establish prior business intent. A replay assumes records were available at event time.

## Previously unused public environments

The [public diagnostic](../lab/business_public.py) applies one comparison to three jurisdictions without tuning. Restrict prior records to 2018–2023 and compare distinct 2024 reference and payee pairs. Ignore null join fields at source. Treat disagreement between prior normalized names on a reference as ambiguous. Normalize with Unicode NFKC, case folding and alphanumeric filtering for a formatting diagnostic only. Names are never substituted for signed ownership in the verifier.

| Jurisdiction | Distinct pairs | Literal | Formatting only | Different | Ambiguous | No usable link |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chicago | 3,984 | 2,465 | 76 | 400 | 102 | 941 |
| Baton Rouge | 10,126 | 1,393 | 0 | 0 | 0 | 8,733 |
| Cook County | 7,321 | 205 | 13 | 17 | 8 | 7,078 |

- [Chicago approvals](https://data.cityofchicago.org/d/rsxa-ify5) and [payments](https://data.cityofchicago.org/d/s4vu-giwb) join on contract number. The annual check date prevents finer timing. Four hundred differences remain after simple normalization. Assignments, amendments and stale data need independent review.
- [Baton Rouge purchase orders](https://data.brla.gov/d/2ung-w7t4) and [payments](https://data.brla.gov/d/7qhq-wwsg) join on source document. The comparison uses the first listed vendor field. Only 13.76% of pairs linked to this prior window, so agreement among linked pairs says little about the rest.
- [Cook County awards](https://datacatalog.cookcountyil.gov/d/qh8j-6k63) and [checks](https://datacatalog.cookcountyil.gov/d/4h27-5s9x) join on vendor number. This tests directory consistency, not a payment-to-order link. Eight normalized names mapped to multiple vendor IDs among the earlier contracts. These may include duplicate registrations of one entity.

These 21,431 pairs are distinct within each source. They are neither signed mandates nor labeled incidents. Prior rows exclude contracts created during 2024 by design, including legitimate new suppliers. Publication revisions can change the past. The local caches are pinned, and future downloads can differ. The study cannot identify which payment was a customer's first ever.

### Real authorized push payment scam rates

The UK regulator's [accessible 2023 tables, Metric C by volume](https://www.psr.org.uk/information-for-consumers/app-fraud-performance-data/app-fraud-performance-data-2023-tables/) report 2022 and 2023 scam receipts per million transactions. We used the table years explicitly. The [landing page](https://www.psr.org.uk/information-for-consumers/app-fraud-performance-data/) also lists newer reporting periods. The linked 2024 PDF was inaccessible during this review.

For this exploratory calculation compare each paired provider's prior rate with the paired group's prior-year median as a forecast for 2023. For ten of eleven directed providers with prior data, the historical estimate reduced mean absolute error from 24.3 to 12.8 per million. Among six of nine non-directed providers it increased error from 785.3 to 834.5. Four providers lacked a prior value. The selected groups are small and composition differs. The calculation provides no individual recipient risk label. No provider identity or rate enters the signed screen.

## Signed experiments

The [generator and evaluator](../lab/business_signed.py) use 400 new principals × two payments × four profiles × three seeds = **9,600 payments**. Each run creates fresh keys. Profiles share a simulator. Every action intentionally passes 0.10. The zero baseline applies to this selected stress test only. Approximately 10% of payments are marked independently of the policy. The generator then samples evidence conditional on that label, including affirmative evidence indistinguishable from ordinary approvals. This measures the specified conflict mix and evidence availability. It cannot estimate their real prevalence.

### Primary run, first payments

| Profile | Order alone | Holder alone | Combined hits | Recall (95% Wilson) | Ordinary flagged | Undecided | Marked yet supported |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| Routine | 31 | 21 | 41/41 | 100% (91.4–100%) | 1 (0.28%) | 14 | 0 |
| Frequent amendments | 28 | 12 | 36/37 | 97.3% (86.2–99.5%) | 3 (0.83%) | 84 | 0 |
| Disrupted feeds | 28 | 8 | 34/41 | 82.9% (68.7–91.5%) | 3 (0.84%) | 191 | 2 |
| Deceptive paperwork | 11 | 1 | 11/45 | 24.4% (14.2–38.7%) | 1 (0.28%) | 13 | 34 |

The first two columns count detected marked payments. Each row covers 400 first payments. Recall includes unresolved positives. The false-alert denominator includes every unmarked payment. Intervals reflect sampling under the generator alone.

### All three runs within each profile

| Profile | First hits | First ordinary alerts | First undecided | All hits | All ordinary alerts | All undecided | Runs meeting both targets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Routine | 125/129 | 4/1,071 | 41 | 236/247 | 9/2,153 | 78 | 3/3 |
| Frequent amendments | 111/124 | 15/1,076 | 237 | 219/244 | 27/2,156 | 458 | 1/3 |
| Disrupted feeds | 101/129 | 4/1,071 | 568 | 192/245 | 10/2,155 | 1,155 | 1/3 |
| Deceptive paperwork | 21/125 | 1/1,075 | 52 | 46/241 | 3/2,159 | 96 | 0/3 |

The release gate applies to individual runs in each environment, on both first and all payments. It requires recall of at least 80% and at most 1% ordinary alerts. Only the routine profile cleared it consistently. In disrupted runs, 568 of 1,200 first payments remained undecided. With deceptive paperwork, 103 of 125 marked first payments received support and one remained undecided. This is the hardest unresolved case.

**Review burden depends on incidence.** As a sensitivity calculation, hold routine first-payment recall (125/129) and ordinary alert probability (4/1,071) fixed. At one incident per thousand payments, 100,000 payments would produce about 97 true and 373 false alerts. Only about 21% of alerts would be true. This illustration excludes the additional cost of unresolved payments and should not be interpreted as a field forecast.

## Reproduction and next experiment

```powershell
uv sync --locked --group research
.venv\Scripts\python -m lab.business_data
.venv\Scripts\python -m lab.business_public
.venv\Scripts\python -m lab.business_psr
.venv\Scripts\python -m lab.business_signed
.venv\Scripts\python -m pytest -q tests/test_business.py
npm --prefix studio ci
npm --prefix studio run build
```

Public source downloads use publisher APIs. Keep raw data local and honor publisher terms. The [manifest](business-sources.json) pins exact requests and hashes. The regulator check retains only pairs of published aggregate rates, in source order. Run `python -m lab.business_smoke` with Playwright and Chromium and Studio running on port 8731.

No available public dataset combined signed pre-login instructions, independent account ownership and separately adjudicated misled approvals. The actual field test remains open. Hold out unseen organizations with complete capture windows. Collect purchase justification, a trusted contact established before the incident, supplier onboarding history and independently adjudicated outcomes. Separate changes to existing payments from fraudulent orders that were deceptive from inception. Keep fulfillment and loss evidence downstream for adjudication only. Measure missingness, lead time and the number of legitimate customers sent to review.
