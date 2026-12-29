# 0.16 | Finding a payment the archive never saw

The 0.15 log records what arrived for registration. A perfectly consistent log can still omit an entire payment. This release adds independent event lists, selective retrieval of signed copies and a separate, read-only assessment. It does not authorize payments or establish fraud.

**Try it in Studio.** Open Research lab → Recovery → Replay recovery. Keep three reads and click **Verify evidence**. Two missing reports reappear from the archive. Two new observations agree on a shared controller and the verifier requests review. Select **Y-A-Y-6-1 · outside both records**. Its signed authorization can be recovered from backup even though neither the delivery nor the log mentions it. Execution remains unknown. **Y-A-Y-7-1** has a single source and stays unconfirmed. The case list still shows only delivered transactions.

[Protocol written before scoring](recovery-protocol.md) · [Source hashes](recovery-sources.json) · [Signed trials](recovery-signed.json) · [External results](recovery-public.json) · [Installation and field audit](../INSTALLATION.md#independent-event-recovery)

## Research decisions

Four recent preprints informed the experiments. These are design choices for Hellix, without a learned acquisition policy or statistical guarantee.

- Measure the value of acquiring evidence under varying quality. A hard case can receive bad information. [Yang et al., December 2026](https://arxiv.org/abs/2612.09562)
- Test fixed-order early stopping against opening every available record. [Rashid et al., November 2026](https://arxiv.org/abs/2611.21695)
- Distinguish a missing input, a missing source and a positively misleading source. Our targeted removals violate a random-loss assumption. [Rezvan et al., September 2026](https://arxiv.org/abs/2609.32325)
- Report outcomes at different stopping budgets and under source failure. A pooled success rate can hide groups with very different risks. No conditional calibration is claimed here. [Baghi, revised October 2026](https://arxiv.org/abs/2608.15520)

## How the verifier works

1. Verify the local pins, domains and declared upstream roots. Authenticate signed inventories from dispatch, settlement and a control registry. Require the same service, roster and bounded time window. Each manifest commits to its observation files by digest. The trace cannot supply keys, file paths or heads.
2. Reconcile the union of delivered signed payments, witnessed checkpoints and index entries. A candidate requires dispatch and settlement to agree on the authorization, scope and time. Distinguish missing delivery, apparent absence from the verified archive, absence from both, unconfirmed leads and inconsistent bindings. The separate window status matters when the log itself fails verification. Discovery reads no external observation bodies.
3. Recheck archived lineage statements against the original payment and login. Record exactly which absent statements verify. A report that never reached registration has no archive copy. For an absent action read only entries advertising an original. Validate its own signature, operation, service, timestamp and scope. Conflicting signed versions observed in the budget prevent export. A single recovered version cannot rule out an unseen conflicting version.
4. For a delivered action, check earlier legitimacy, then read committed observations in dispatch, settlement, registry order. Recompute graph conflicts from the raw control edges. Failed file reads cost a read. A conflict needs the same party pairs and controlling roots from two sources by default or all three in strict mode. Support needs three matching clear maps, the same map in the purchase and all five clean archived reports, a complete 0.15 window, an intact or recoverable delivery, matching receipt and no unresolved coordination or history issue. Otherwise defer.
5. Stop once a review threshold is met or the remaining budget cannot supply the required agreement after a read. A one-read run exposes one observation even if a verdict is impossible. Inventory checks and normal archive verification are baseline costs excluded from the extra read count. The policy measures local object reads, with no claim about network latency or provider price.

The assessment applies to one action. A complete 0.15 window means the delivered and logged actions agree. Additional inventory leads can still exist. Studio always verifies the full uploaded trace independently of visual source-removal experiments. The field command can start from an empty delivery. A check uses a closed window with information that can arrive after authorization. Keep it retrospective.

## Signed simulation

The original 256 paired conditions vary both underlying control relationships, all 32 subsets of five misleading reporting authorities and four delivery stages. Each method sees the same conditions. They are repeated counterfactuals of one payment. The three additional sources are generated from the simulated control relationship, with explicit reversals for stress tests. They supply strong extra information by construction. These counts measure policy behavior.

| Policy | Correct | Wrong support | False review | Deferred | Extra reads |
|---|---:|---:|---:|---:|---:|
| 0.15 | 2 | 4 | 4 | 246 | 0 |
| 0.16, zero reads | 0 | 0 | 0 | 256 | 0 |
| Up to one | 0 | 0 | 0 | 256 | 256 |
| Up to two | 128 | 0 | 0 | 128 | 384 |
| Up to three | 130 | 0 | 0 | 126 | 514 |
| Read three every time | 130 | 0 | 0 | 126 | 768 |
| Require unanimous review | 130 | 0 | 0 | 126 | 516 |

With accurate sources, stopping saved 254 of 768 reads (33.1%). The 130 correct decisions comprise 128 reviews and only two supported payments. The archive returned 160 missing statements across repeated trials. An uncertain record rarely met the support conditions.

| Source fault, budget three | Correct | Wrong support | False review | Deferred |
|---|---:|---:|---:|---:|
| Dispatch reverses the relationship | 128 | 0 | 0 | 128 |
| First two reverse it | 0 | 0 | 128 | 128 |
| All three reverse it | 0 | 4 | 128 | 124 |
| Last observation unavailable | 128 | 0 | 0 | 128 |
| Dispatch index omits the entry | 0 | 0 | 0 | 256 |

After observing the two-source failure, we added an exploratory unanimous review option. Under one or two reversals it deferred every case. Under three reversals it made the same errors as the default. Declared administrative separation cannot establish truth or prevent hidden common control. An event absent from every channel remains invisible.

## Previously unused public environments

The following tests use new records without target training. Schemas, examples and publisher summaries were visible during design. The municipal answer keys enter only after primary predictions, then supply the deletion intervention. Treat these windows as used for future work. Neither public dataset contains the signed control observations, incident labels or field adjudications needed to score the full policy.

### Municipal invoice recovery

[MoteML](https://huggingface.co/datasets/moteml/match-payment-bench) supplies two municipal registers with invoice answers and rendered bank descriptions and dates from [Baton Rouge](https://data.brla.gov/d/7qhq-wwsg) and [Urbana](https://illinois-edp.data.socrata.com/d/p34w-i7rn). The registers share a preparation pipeline. The blind rule ignores the rendered payee. A modeled lookup reveals the registered payee and posting date via the supplied payment ID. Use eligible invoice dates and exact cents including credits, search one to five invoices, defer on ambiguity or over 100,000 possible combinations. There is no greedy allocation of invoices between payments. The evaluator computes all branches together and reports what each policy would read.

| Window and method | Exact vendor and invoice set | Wrong | Deferred | Modeled reads |
|---|---:|---:|---:|---:|
| Baton Rouge, always check | 1,384 | 1 | 731 | 2,116 |
| Urbana, always check | 343 | 1 | 26 | 370 |
| Pooled, amount only | 1,273 | 13 | 1,200 | 0 |
| Pooled, check ambiguous amounts | 1,891 | 15 | 580 | 1,200 |
| Pooled, always check | 1,727 | 2 | 757 | 2,486 |
| First payment per vendor, always check | 1,029 | 0 | 93 | 1,122 |

Always checking can turn a unique single-invoice sum into several plausible bundles. The gated rule saves reads and makes more decisions, including 13 extra mistakes. Removing a true invoice per payment makes exact recovery impossible. The always-check rule still proposed 121 wrong matches and the gated rule proposed 257. A unique match is a lead. Hellix never creates a signed original from a guessed invoice set.

### Independent committee reports

The 2022 US Federal Election Commission file includes reports filed by different committees, distributed through one publisher. See the [file layout](https://www.fec.gov/campaign-finance-data/any-transaction-one-committee-another-file-description/) and [transaction codes](https://www.fec.gov/campaign-finance-data/transaction-type-code-descriptions/). We used 684,559 positive outgoing 24K and 47,067 incoming 18K rows meeting the filters. Their definitions are asymmetric. There is no requirement that both sides exist in this extract.

Equal amount, ordered committee IDs, a 14-day tolerance and uniqueness in both directions gave 26,189 pairs. A deterministic holdout removed 5,238 outgoing rows. The other side revealed 25,262 leads, including 20,024 already unmatched before masking. Searching a retained copy restored all 5,238 selected rows with zero wrong IDs. This is a controlled recovery check on preselected unique pairs. It does not establish why other filings lack counterparts, whether the inferred transfers are true or how well ambiguous cases recover. Only aggregate results are exported.

## Reproduce

Run from the repository root. The first command downloads approximately 148 MB of pinned data to the ignored local cache. The experiments write aggregate JSON under docs. Rebuild Studio after changing the reports.

```powershell
uv run --locked --group research python -m lab.recovery_data
uv run --locked --group research python -m lab.recovery_public
uv run --locked --group research python -m lab.recovery_signed
uv run --locked --group research python -m pytest tests/test_recovery.py -q
```

For the next evaluation, obtain new independently adjudicated service windows with natural outages, multiple evidence custodians, timestamps of actual availability and measured verification costs. Compare the policies before selecting thresholds for that population. Keep enforcement disabled.
