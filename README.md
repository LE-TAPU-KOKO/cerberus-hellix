# Cerberus Hellix

**Setting up a second Windows laptop?** Sign in to GitHub with repository access, open [the Windows release](https://github.com/LE-TAPU-KOKO/cerberus-hellix/releases/tag/v0.25-review.1) and download **Hellix-Review-Kit.zip** under Assets. Extract the whole ZIP to a new folder. Open **Hellix-0.25 → Protect.cmd** and keep its console open. Choose **Intrusion detection lab** for the local portal. The kit includes the Python runtime, compiled interface, four model bundles, slides, both captioned films and the updated [seven-page report](review/Final/Hellix-Review-I-ML.pdf). GitHub's automatic source ZIP is for development and requires a separate build.

Local investigation and replay for web security evidence. Start with one transaction, inspect the records behind a decision and rerun it with a source removed.

**Workstation preview 0.25** • [Presentation and offline setup](docs/review.md) • [Hellix Range](docs/range.md) • [Hellix Protect](docs/protect.md) • [Security tool integrations](docs/ecosystem.md) • [Unified investigation pipeline](docs/pipeline.md) • [Rare attack discovery](docs/rare.md) • [Few-label batch audits](docs/limited.md) • [Calibrated decision recovery](docs/resolution.md) • [Adaptive evidence trust](docs/adaptive.md) • [Independent discovery and evidence recovery](docs/recovery.md) • [Evidence completeness](docs/transparency.md) • [Independent provenance](docs/lineage.md) • [Organizational trust](docs/coordination.md) • [Purchase legitimacy](docs/legitimacy.md) • [Business intent](docs/business.md) • [Action intent](docs/intent.md) • [First contact](docs/contact.md) • [Domain shift and verifier reliability](docs/domain.md) • [Selective verification](docs/selective.md) • [Verified context](docs/context.md) • [Cold-start study](docs/inductive.md) • [Implementation plan](docs/plans/2026-12-27-cerberus-hellix.md) • [Install and formats](INSTALLATION.md) • [Identity behavior](docs/behavior.md) • [HTTP transfer study](docs/generalization.md) • [Experiments](docs/research.md) • [Original AEGIS-Ω project](docs/legacy/README.md)

**Review I** | [PowerPoint](review/Final/Hellix-IDS.pptx), [recorded browser demo](review/Final/Hellix-IDS.mp4), [speaker notes](review/Final/Start-Here.pdf), [viva guide](review/Final/Viva-Guide.pdf) and [practice](review/Final/Practise.html). Open Protect and select **Intrusion detection lab**. The local portal monitors its own access responses. The device monitor checks traffic metadata separately. See [verification and limits](review/Final/Verification.txt) and the [original report](review/Hellix-Review-I-Reference.pdf).

**Range in 0.24** · Double-click [Range.cmd](Range.cmd) on a prepared Windows workstation or [start the guided tour](http://127.0.0.1:8731/?v=0.24#range/bank/tour). Choose from six fictional apps and 26 variations. Make a transfer, predict the outcome, withhold the ledger entry and ask Protect what the remaining records prove. Studio can rerun the same investigation and open the related study. Everything in Range runs locally with simulated evidence. [Guide and test results](docs/range.md)

**Protect in 0.23** · [Open Protect](http://127.0.0.1:8731/?v=0.23) and choose **Start protection → Stop & investigate** on your own computer. Use **Try a demo** to inspect a signed simulated refund without starting a sensor. Ask a question, inspect the cited events and open that session in Studio. Live monitoring is passive and limited to network metadata. [Setup, privacy and walkthrough](docs/protect.md)

**Tool integrations in 0.22** · Choose **AI desk → Run tool demo** in the initial sample. Inspect eight rule matches, compare the refund with a missing ledger entry and export a review draft. **Pipeline map** shows the measured work at each step. Import an approved HAR file or link local tool evidence to a transaction. [All 19 integration decisions and tests](docs/ecosystem.md) · [Setup](INSTALLATION.md#tool-evidence-and-reports)

**Unified investigations in 0.21** · Open **AI desk → Run pipeline**. Select the transaction to verify, trace the sources that support it, inspect related activity and try a smaller source budget. Save a receipt locally or export the full report. The offline planner is the default. Optional local and hosted planners choose from approved checks. [How it works](docs/pipeline.md) · [Run via API or CLI](INSTALLATION.md#unified-investigations)

**Rare attack discovery in 0.20** · Open **Research lab → Rare attacks → Start practice**. Reveal four labels at a time, inspect the held-out ranking and run a separate audit. On ten additional splits of five new 1% benchmark samples, 16 active labels found a positive in 56.8% of runs versus 16% with random selection. No rare-event group passed the review audit. [Results and limitations](docs/rare.md) · [Run on local flows](INSTALLATION.md#active-flow-labeling)

**Few-label audits in 0.19** · Open **Research lab → Few labels → Replay batch audit → Verify evidence**. Try copying a witness or cutting the label budget. Inspect the audit sample size, evidence behind a review and the upper error bound on the eligible group. Eight external flow collections show where this worked and where the system deferred. [Study and limitations](docs/limited.md) · [Try a local flow audit](INSTALLATION.md#few-label-flow-audit) · [Provision a signed batch](INSTALLATION.md#signed-batch-review)

**Decision recovery in 0.18** · Open **Research lab → Decision recovery → Replay decision recovery → Verify evidence**. Switch between **Adaptive · Balanced**, **Balanced + review recheck** and **Reserve · Calibrated** on the same payment. Compare the signed evidence, read budget and past error counts. Try reversing both reserve sources in the lab. These are opt-in investigation tools. No funds move. [Study and trade-offs](docs/resolution.md) · [Local setup](INSTALLATION.md#calibrated-decision-recovery)

**Adaptive trust in 0.17** · Open **Research lab → Adaptive trust → Replay adaptive trust**. Compare delayed feedback, misleading verification sources and the price of deferring a decision. The full study includes seven signed failure regimes and five external streams. Adaptive policies remain opt-in. [Findings and limitations](docs/adaptive.md) · [Configure independent adjudicators](INSTALLATION.md#adaptive-evidence-trust)

**Evidence recovery in 0.16** · Open **Research lab → Recovery → Replay recovery**. Verify the first payment to find two missing reports. Then select the lead marked **outside both records** and recover its signed authorization. The read budget, review threshold and prior decision are visible. Compare 256 signed simulations with separate reconciliation studies on municipal payments and federal filings. [Results and limits](docs/recovery.md) · [Field audit](INSTALLATION.md#independent-event-recovery)

## Run Studio

From the repository root with uv, Python 3.12 and Node 22.12+ installed, run the following commands. Dependencies need internet access on first install. The built app runs offline.

```powershell
uv sync --locked --group research
npm --prefix studio ci
npm --prefix studio run build
uv run --locked python -m uvicorn hellix.api:app --host 127.0.0.1 --port 8731 --no-access-log
```

Open [Protect](http://127.0.0.1:8731/) or [Studio](http://127.0.0.1:8731/#studio). On Windows, [start.ps1](start.ps1) performs setup and launch. For subsequent offline starts, double-click [Protect.cmd](Protect.cmd). Stop monitoring in Protect before stopping the server with Ctrl+C.

To explore the original Studio sample, follow these steps.

1. Select **payments.api** in the synthetic sample. Open Verification and inspect E-100, E-103 and E-105.
2. Disable **Audit**. The policy retracts the impact finding and shows the detection as an attempt. Reset the replay and step backward with the slider.
3. Select **Research lab** to rerun the policy across the entire dataset. Compare changed and absent cases. Use **Evidence** to search by trace, service or event.
4. Run **Investigator**. Decrease the source budget and observe how the report changes. Open **Services** to see which systems have coverage.
5. Import a scoped JSON Lines file. Loading replaces the tab's current dataset. Export saves the selected evidence view. Refresh clears the imported file and returns to the sample.

6. Under **Research lab → Transfer study**, switch between WordPress and ECML. Compare frozen and recalibrated results on matched rows. Expand the label breakdown.
7. Open **Investigator → Save investigation** to store a snapshot. In **Workspace** search your notes, reopen the case or connect a [local feed](INSTALLATION.md#live-feeds-and-investigation-memory).

8. Choose **Import evidence → Identity sample**. Open the prior denials at station-4, then follow the earlier origin link. **Research lab → Behavior** compares LANL and RBA by account history. See the [study and reproduction guide](docs/behavior.md).

9. Choose **Research lab → Cold start**. Compare new and returning accounts, inspect the forgetting guard, then **Replay cold start** to see the same signed login with its account history withheld. The published tables work without local model weights. See the [cold-start study](docs/inductive.md) for training and limitations.

10. In **Research lab → Verified context**, compare external data with the separate signed simulations. Select **Replay signed login**. LOGIN-4 shows a device mismatch on a new account. LOGIN-2 shows why stale evidence prevents a score. See the [collector contract and evaluation](docs/context.md).

11. Open **Research lab → Selective verification**. Compare the two organization holdouts, switch to first observations and test the degraded or unavailable verifier in **Signed simulations**. Select **Replay verification** to compare CHECK-4 and CHECK-3. All responses are local fixtures. No external challenge is sent.

12. Open **Research lab → Domain shift**. Compare frozen model cutoffs, first observations and the midpoint reset. Inspect the 25-site simulation, switch between stable and reversed verifier quality and open the signed example. All 0.8 scores remain in shadow mode. The joint detector missed all 69 marked first observations in the SOC sample. See the [study and limitations](docs/domain.md) and [local field evaluator](INSTALLATION.md#domain-transfer-and-verifier-audits).

13. Choose **Research lab → First contact**. Compare the four signed environments with unverified public proxies. Select **Replay first contact** and inspect CONTACT-5 for a revocation, CONTACT-3 for recovery and CONTACT-2 for a shared workstation. The [study](docs/contact.md) and [collector guide](INSTALLATION.md#first-contact-replay) explain why the feature stays in shadow mode.

14. Open **Research lab → Action intent**. Compare first actions and all actions. Select **Replay actions**. STEP-T-1-2 shows a different recipient from the one confirmed. STEP-T-1-3 shows a change after authorization. Hide Audit to check which evidence survives. Read the [study](docs/intent.md) and [collector guide](INSTALLATION.md#transaction-intent-replay).

15. Choose **Research lab → Business intent → Replay payments**. In STEP-B-1-1 the user confirmed a payment to a different account from the one in the prior order. Compare STEP-B-1-5 with STEP-B-1-6 for superseded and updated instructions. The [study](docs/business.md) covers 9,600 signed simulations and separate public data checks. See [field setup](INSTALLATION.md#business-intent-replay).

16. Choose **Research lab → Legitimacy → Replay purchases**. STEP-L-1-1 has a matching order, recipient and receipt. The known contact disputes the payment. Compare STEP-L-1-5 for two checks using the same evidence and STEP-L-1-6 for language cues alone. See the [results and limitations](docs/legitimacy.md) and [collector setup](INSTALLATION.md#purchase-legitimacy-replay).

17. Open **Research lab → Coordination → Replay approvals**. Follow the common parent in STEP-O-1-1. In STEP-O-1-2 inspect the audit votes and select **Open earlier payment**. Compare STEP-O-1-6 to see the effect of a misleading majority. The [study](docs/coordination.md) separates simulated payments from three external network tests. See [field setup](INSTALLATION.md#coordination-replay).

18. Choose **Research lab → Provenance → Replay provenance**. Inspect the conflicting sources on STEP-N-0-1 and follow the five-person chain on STEP-N-24-1. Compare STEP-N-40-1 when a majority conceals the affiliation. Read the [research report](docs/lineage.md) and [field setup](INSTALLATION.md#independent-provenance).

19. Select **Research lab → Transparency → Replay transparency**. In STEP-Z-0-1, compare five logged reports with three delivered reports. Inspect the witnessed checkpoint. STEP-Z-3-1 has five reports but two differ from the archive. Compare STEP-Z-6-1 and STEP-Z-7-1 to see the limit of a complete log. Read the [results and limitations](docs/transparency.md) and [field setup](INSTALLATION.md#witnessed-evidence-logs).

## What works today

| Component | Preview | Subsequent milestones |
| --- | --- | --- |
| Protect | Windows packet metadata, TCP sampling, history, offline assistant, review draft and Studio handoff | Additional platform coverage and guided simulations |
| Core | Signed denial, application and audit checks, bounded transaction replay, Zeek and EVE JSON subsets, offline HTTP/1 PCAP conversion, local file following and bounded SQLite feeds | Authenticated collector deployment and rotation |
| AI desk | Snapshot and live-feed investigation, evidence checks, scoped memory, optional flow and recovery checks, ranked follow-up queue | Prospective review, deployment hardening and provider qualification |
| Studio | Evidence inspection, multi-file imports, service coverage, related-case links, investigation trace, saved reviews, signed identity graph, repeated denials and source removal | Assignment, adjudication and retention automation |
| Lab | Byte CNN and LightGBM stack, numeric query model, drift diagnostics, HTTP transfer tests, causal GRU, Markov, temporal graph neural network, delayed adaptation, signed identity and device context, pooled logistic regression, uncertainty estimates, class-conditional conformal sets and selective evidence retrieval | Prospective external validation on new sites |
| Purchase legitimacy | Requisition, vendor status, known-contact response, shared evidence checks and message cautions | Cross-organization validation with independent outcomes and arrival times |
| Business intent | Independent purchase instructions, revision checks, account ownership and possible payment deception in shadow mode | Live independently administered authorities and outcome adjudication |
| Action verification | Signed confirmation, action scope, session status, cumulative limits and receipt comparison in shadow mode | Prospective signed trials on independent services, with outcomes and user friction measured separately |
| Bench | Source ablations and 1,320 additional synthetic stress trials across 22 fixtures | Independent adjudication and analyst comparisons |

**Impact confirmed** requires a denial, action and committed effect, signed by independently pinned sources and linked to the same operation. These checks depend on instrumented producers and correctly provisioned trust. The demo has its own isolated public keys. See the [collector and investigator guide](docs/verification.md).

**The models failed transfer checks.** Local inference runs in shadow mode. Scores cannot establish impact. AI desk uses advisory signals to prioritize its separate review queue. See [model reports and training commands](docs/research.md). The offline planner works without API keys. The optional planners can select sources and follow-up checks. Feeds, receipts and explicitly saved cases persist in local, unencrypted SQLite. This preview has no authentication, tenant isolation or automatic response. Use it only on a trusted single-user machine.

## Verification

```powershell
uv run --locked --group research python -m pytest -q
uv run --locked ruff check hellix lab tests
uv run --locked python -m lab.evaluate
uv run --locked python -m lab.agents
uv run --locked python -m lab.robustness
```

For browser checks start Studio in a second terminal. Run `uv run --group browser playwright install chromium` once and then `uv run --group browser python -m lab.browser_smoke`. For the live feed, memory and transfer workflows run `uv run --group browser python -m lab.workstation_smoke`. For signed context run `uv run --group browser python -m lab.context_smoke`. For evidence allocation run `uv run --group browser python -m lab.select_smoke`. These tests use synthetic data and store screenshots under ignored .hellix/. Use separate environments when running uv sync concurrently with a server.

## Lineage

Cerberus Hellix continues the SIH 2025 NTRO problem 25229 project by Ajay Bharathi, Suman, Sridhar, Rahul, Ramaswamy and Abinandhidha. The historical code and weights remain in backend/, Frontend/, pcap_to_csv/ and benchmark/. The original documentation is archived in [docs/legacy](docs/legacy/README.md) at baseline revision 8952a2c. Historical performance figures need independent reproduction. Keep the legacy environment isolated.

[License](LICENSE)
