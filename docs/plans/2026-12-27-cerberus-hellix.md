# Cerberus Hellix Implementation Plan

**Goal** — Help an analyst distinguish a suspicious web request from an actual unauthorized effect, inspect the evidence and reproduce the decision locally.

**Architecture** — Core turns observations into transactions, findings and bounded decisions. Studio explores these decisions. Lab runs comparisons with a fixed policy and held-out truth. Bench owns the evaluation cases, scoring protocol and release gates. Inference and replay must work without any cloud account.

**Tech stack** — Python 3.12, FastAPI, Pydantic, TShark, React, TypeScript and Vite for the workstation. Use local files and immutable in-memory views first. Introduce a job queue, database or accelerator only after measuring a workload that needs it.

**Current checkpoint** | [0.25 Presentation and Windows kit](../review.md) | [0.24 Range](../range.md) | [0.23 Protect](../protect.md) | [0.22 ecosystem and validation](../ecosystem.md) | [0.21 unified investigations](#021-unified-ai-investigation-checkpoint) | [0.22-0.25 product and demonstration roadmap](#delivery-roadmap-after-021)

## Scope and baseline

Working name pending brand clearance. Ship in the cleaned repository. Freeze AEGIS-Ω at 8952a2cf7fc17291976264428cda65d8d45fb403. Keep backend/, Frontend/, pcap_to_csv/, benchmark/ and their artifacts available for comparison. Keep the SIH tree outside the repo, read-only. Do not publish raw captures, identifiers, logs, labels or models without provenance and redistribution review. Preserve team credit and the NTRO SIH 25229 context. No proprietary binary dependency has been identified. Integrate documented interfaces and independently implement behavior using licensed inputs.

| Historical observation | Decision | Regression or experiment |
|---|---|---|
| 117,900 original text rows, 26,924 unique raw URLs. Reconstructed seed 42 shuffle and stratified 70/15/15 split puts 14,317 of 17,685 test URLs in train. Of 13,252 test rows with an unambiguous train lookup, 13,251 agree. | Report lookup coverage separately. No inference about model performance from overlap alone. | Reconstruct counts with lab/audit.py. Group before fitting any tokenizer, scaler, selector or calibrator. |
| Saved extract 4ad39f18 contains 138,248 requests. 29,861 of 32,471 address/port groups contain multiple URLs. First-only merge retains 29,043 of 124,333 distinct URLs. | Keep every observed request. Response matching uses protocol identity, never first row per connection. | Assert two requests on a single connection survive independently. Count unmatched responses and ambiguous joins. |
| Request parser omits response status. Network heuristics can reach success with ordinary responses. | Separate attempt, intervention and verified effect. Missing evidence stays unknown. | Add large successful HTTP responses with no audit evidence, contradictory observations and missing sources. |
| December 7 training report shows signature FPR 1.0, BiLSTM F1 0.9711 and meta validation accuracy 1.0. | Audit label polarity, regex scope, preprocessing parity, feature shortcuts and fold independence. | Recompute confusion matrices from raw held-out predictions. Quarantine unverified weights. |
| Benchmark times prepared rows, CPU 1,334 rows/s at batch 1,000. The comparison paper describes early exits while inference calls all detectors. | Separate batch inference from end-to-end capture performance. Verify load path, predict_batch interface and missing input fixtures. | Record bytes, packets, requests, rows and cases separately. Instrument every stage and actual branch counts. |

The evidence here is archive-specific. The saved CSV contains no reliable independent ground truth for impact. Do not use historical success scores as labels.

## Delivery sequence and checkpoints

Each task starts with a failing fixture, adds the smallest contract that satisfies it, runs its negative controls and records the measured result. Each milestone gets an independent review and a reversible release. The current implementation boundary and exact commands are in the root README. This document describes the full program including work that has not shipped.

### M0 • Reproduction and experimental hygiene

1. **M0.1** Create lab/audit.py and tests/test_audit.py. Accept explicit local CSV paths, report SHA-256, counts, overlap and lookup agreement only. Reproduce the historical split with seed 42. Run the archive once, synthetic fixtures in CI. Fail closed on missing columns. No data copied into the repository.
2. **M0.2** Capture versioned file manifests, model lineage, feature order and model input/output schemas under lab/manifests/. Identify the correct tokenizer and Random Forest variants by reproducing saved outputs. Match training-time URL normalization and units. Reject missing inputs instead of silently padding with zeros. Inventory duplicated captures by digest.
3. **M0.3** Reconstruct an isolated legacy environment under lab/legacy/ with Python 3.9, TensorFlow 2.10 and pinned compatible dependencies, offline on a separate worker. Review serialized model origins before loading. Recreate training from reviewed source into a new output directory. Document unreproducible steps and hashes. Compare frozen inferences with a signed reference set.
4. **M0.4** Implement lab/measure.py to print machine, threads, accelerator, model load, warmup, cold/warm p50/p95/p99 and peak RSS, through capture parsing, normalization, detection, correlation, storage and UI readiness. Repeat identical captures at least five times, report variability and failures. Rebuild the paper's comparison table exclusively from run artifacts.

Exit when clean-room operators can reproduce either each baseline claim or a documented discrepancy. Never delay collection of better evidence while legacy reproduction is in progress.

### M1 • Evidence foundation

1. **M1.1** Define hellix/schema.py with strict event types, UTC timestamps, unique evidence IDs, source, service, transaction and optional trace. Keep true outcomes outside observed records. Reject partial batches on parse error and report the offending line without echoing secrets. Treat every string as data.
2. **M1.2** Build hellix/ingest.py for versioned JSONL, Zeek http.log JSON and Suricata EVE HTTP and alert events. Use sensor namespace, connection and HTTP transaction identity. No join by IP/time alone. Disambiguate reused transaction IDs and conflicting services. Record original source offsets or frame IDs. Exercise malformed, duplicate, reordered, unsupported and missing-identifier fixtures.
3. **M1.3** Build hellix/capture.py for local, bounded TShark conversion of HTTP/1 captures. Link responses by frame reference. Mask query values and avoid retaining bodies. Emit explicit coverage gaps for encryption, truncation and missing responses. Add HTTP/2 stream, HTTP/3, DNS and metadata-only adapters as separate protocol tests. Do not invent application plaintext from encrypted traces.
4. **M1.4** Add authenticated WAF, application, OpenTelemetry and database audit adapters under hellix/adapters/. Cross-check trace provenance at a trusted gateway, tenant, service, clock skew, correlation cardinality and source health. Isolate collectors, quarantine untrusted sources. Preserve raw evidence separately with access controls, retention policies, digest checks, redaction and deletion records. Keep trace IDs as correlation hints until provenance checks pass.
5. **M1.5** Add idempotent resumable jobs with bounded queues, cancellation, backpressure and progress. Add partitioned columnar evidence for Lab, Postgres for case/review metadata and local or S3-compatible storage for authorized artifacts. Evaluate DuckDB first, ClickHouse only under measured pressure. Split live sensors from offline replay. Test restart, duplicate ingestion, packet loss, malformed data, partial writes and disk exhaustion.

Exit when supported transactions survive ingestion exactly once with provenance, every dropped input is counted, and unsupported visibility is obvious in Studio.

### M2 • Detection science

1. Add lab/splits.py and tests/test_splits.py. Allocate independent test captures before tuning. Group by normalized URL/template and session. Hold out hosts, application, time period, data source and attack family in separate trials. Keep related captures and replay variants together. Fail any overlap test at its declared boundary. If a split has insufficient classes, publish that limitation.
2. Add lab/detectors/ with lookup, signature-only, logistic regression, Random Forest, LightGBM and CatBoost baselines. Compare character CNN, legacy BiLSTM, compact byte transformer, self-supervised flow encoder, AE, Isolation Forest, temporal CNN/LSTM and temporal graph models in that order. Compare on the same observations and hardware. Budget CPU, memory and latency. An anomaly is a review candidate.
3. Train meta learners with out-of-fold predictions only, fitting each transformer on train rows. Compare original fusion, voting, calibrated stack and learned gating. Remove one layer per trial. Test missing modalities, port/host shortcuts, feature-order changes and realistic benign prevalence. Tune thresholds on validation only. Compare temperature scaling, isotonic calibration and conformal prediction where assumptions permit.
4. Write immutable runs to lab/runs/ with manifest, code revision, environment lock, seeds, split IDs, hardware, per-case outputs and model cards. Add MLflow or file-backed equivalent, DVC or manifests and ONNX parity tests. Compare PR-AUC, per-class precision/recall/F1, false alerts per 100k transactions, Brier score, calibration error, risk vs coverage and throughput. Bootstrap by incident or capture, never treat duplicated rows as independent. Publish failures.
5. Add a champion/challenger registry with passive shadow testing. Monitor distribution shift, missingness, unknown clusters, detector disagreement, delayed calibration and analyst overturns. No auto-promotion. Revert by selecting the last validated manifest.

Exit when a candidate improves a pre-registered objective on untouched test data within the workstation latency budget. Keep simpler baselines if it does not.


### M3 • Investigation engine

1. Implement hellix/engine.py and tests/test_engine.py. Group observations by scoped transaction, then order by UTC and evidence ID. Separate signal, attempted action, intervention, application activity and corroborated unauthorized effect. A successful HTTP status, anomaly or alert cannot establish impact. Require an explicit unauthorized effect plus an independently linked application action, with no conflicting block or dismissal. In the workstation, all source claims are conditional on supplied records. Never assert authenticity of an imported log.
2. Record support, counterevidence, gaps, policy version and next useful observation per case. Return benign only with explicit reviewed clearance. Include contradictory, duplicate, missing and stale evidence fixtures. Keep transaction facts distinct from incident-level hypotheses. Expand to a temporal provenance graph with observed and inferred edges, time bounds, confidence and dependency traversal. Mark ambiguous links and prevent double-counting.
3. Add deterministic replay with inclusive time cutoff, source masking and model/policy versions. Compare old vs new, export the exact view, never mutate evidence. Record time-to-detection and time-to-sufficient-evidence. A hidden source must not contribute future facts or explanations.
4. Evaluate a next-evidence policy against fixed source order and analyst selection. Estimate reduction in uncertainty per unit query latency, privacy exposure and cost using held-out cases. Stop on insufficient permissions, low expected gain or exhausted budget. Never substitute missing results for contrary evidence.

Exit when every material conclusion can be replayed from cited evidence and contradictions force review.

### M4 • Constrained investigation harness

1. Build hellix/harness/ with typed tools for retrieving authorized observations, detector outputs, approved case history and versioned references. Return evidence IDs and query metadata. Start with deterministic planning and reporting. Add optional local and hosted providers through one adapter and least-privilege MCP only after authorization tests.
2. Assign logical roles for planner, network, application, behavior, correlation, evidence review, skeptic, business risk, reporting and evaluation. Compare one process with independent specialists before distributing. Bound retries, wall time, tokens and tool calls. Persist a factual tool trace, context version and costs. Keep executive and technical reports aligned.
3. Validate each generated claim against existing IDs and allowed predicates. Require independent support for impact, highlight conflicting observations and surface unresolved questions. Untrusted log text cannot become instructions. No arbitrary code, outbound connectors or response actions for the model. Test inert embedded instructions, fabricated citations, provider outage and access denial. Fail back to deterministic output.
4. Isolate working memory, reviewed case memory and curated retrieval by tenant, retention and provenance. Convert analyst corrections to quarantined fixtures reviewed by a second person. Compare deterministic, single-agent, multi-agent and validated variants on identical model/provider, tools and budgets. Measure citation sufficiency, unsupported claims, premature closure, empty-result handling and cost. Remove roles without measured benefit.

Exit when no unsupported confirmed impact survives the release suite and model outages preserve all deterministic workflows.

### M5 • Studio, operations and usability

1. Build studio/src/ in React and TypeScript. Default to the highest priority investigation, time-ordered evidence, relevant services, decision and explanatory citations. Support local import, search, filtering, source toggles, timestamp replay, inspection and export. Label sample data and loaded data distinctly. Never show fabricated production metrics.
2. Extend Studio to overview, incident work queue, evidence explorer, timeline, asset relationships, grounded investigator, research lab and model observatory. Add saved views, assignment, analyst notes, report redaction preview, retention controls, keyboard shortcuts, focus management, light and dark themes and low-motion mode. Keep analyst and research workflows separate. Test at 390, 768, 1280 and 1920 pixels.
3. Add workstation packaging first, then reproducible GPU runner and enterprise Compose. Consider Kubernetes only after multi-host load testing. Add RBAC, tenant isolation, signed releases, secrets isolation, TLS, explicit audit logs and restore drills before any shared deployment. No public binding by default. Instrument latency, queue health, errors, drift and storage without raw events in operational telemetry.
4. Measure time and accuracy for matched analyst tasks using counterbalanced legacy and Studio views. Report paired intervals and failure patterns. Target a 50% median time reduction with no deterioration in decision quality. This is a hypothesis.

### M6 • Hellix Bench, publication and release

1. Author sanitized fixtures under bench/ covering benign traffic, ambiguous outcomes, explicit interventions, independent effect verification, degraded sensors, conflicts and unrelated events. Store adjudicated truth separately. Two reviewers reconcile disagreements. Group variants by scenario. Test parser coverage separately from decision quality. No deployment or scientific claim from synthetic smoke cases alone.
2. Build lab/evaluate.py. Recompute each case with full telemetry, each source removed, network-only, time prefixes, metadata-only, clock errors and contradictions. Record supported vs recoverable vs cited evidence, false confirmations, inappropriate certainty, abstention, coverage, decision accuracy, retrieval count, CPU/memory and paired shifts. Include confidence intervals and a signed run manifest for release reports.
3. Package command line, local Studio, API contract, example captures with redistribution rights, reproducibility checklist, licenses, hardware matrix, changelog, rollback guide, limitations and threat model. CI runs unit tests, replay regression, browser smoke, dependency review, model parity and version checks. Human approval gates publication and external response.
4. Publish three independently scoped studies if results justify them. (A) Outcome verification under partial observability with evidence acquisition cost. (B) Cross-environment generalization and leakage of hybrid web IDS. (C) Reliability of constrained agent investigations. Pre-register metrics, failure conditions and negative controls. Release sanitized benchmark, truth protocol and ablations subject to rights review. Do not claim novelty from feature combinations alone.

## Dependencies and verification

M0.1 and M1.1 unlock prototype work. M1.2–3 feed M3.1–3 and M5.1. M2 requires independent splits and a reproducible baseline. M4 requires M3 policy invariants. M6 fixtures start with M3 and gate every later change. Multi-user deployment waits for M1.4–5 and M5.3. No dependency on a paid API.

Run from the repository root. Use uv sync --locked, uv run pytest, uv run python -m lab.evaluate, npm --prefix studio ci and npm --prefix studio run build. The release gate requires all tests passing, no unsupported confirmation and no private data in tracked files. Verify browser import, time replay, source removal, case switch, error recovery, keyboard navigation and report download. Restore the v1 experience with the legacy instructions in docs/legacy/ using an isolated environment.

## Reading and comparisons

- [Yang et al., USENIX 2024](https://www.usenix.org/conference/usenixsecurity24/presentation/yang-limin) motivates separating attempts, benign triggers and true impact.
- [Cantone et al.](https://arxiv.org/abs/2402.10974) motivates independent cross-dataset splits. [ORTHRUS](https://www.usenix.org/conference/usenixsecurity25/presentation/jiang-baoxiang) motivates measuring attribution workload.
- [FlowSH](https://arxiv.org/abs/2611.23669), [APTInvestBench](https://arxiv.org/abs/2609.38954) and [Alert-Bench](https://arxiv.org/abs/2612.08243) are prior work to compare on cross-source detection, missing evidence and agent trajectories. Treat preprints as provisional.
- [Context contamination](https://www.usenix.org/conference/usenixsecurity26/presentation/karanjai) informs isolation of instructions from observations.
- [Zeek HTTP](https://docs.zeek.org/en/v8.1.1/logs/http.html), [Suricata EVE](https://docs.suricata.io/en/latest/output/eve/eve-json-format.html) and [OpenTelemetry](https://opentelemetry.io/docs/concepts/context-propagation/) inform adapter contracts.
- Compare workflows against [Security Onion](https://docs.securityonion.net/en/2.4/pcap.html), [RevealX](https://www.extrahop.com/use-cases/network-forensics), [Datadog](https://docs.datadoghq.com/security/application_security/how-it-works/), [Google SecOps](https://docs.cloud.google.com/chronicle/docs/secops/triage-investigation-agent), [Dropzone](https://www.dropzone.ai/product/ai-soc-analyst) and [Elastic](https://www.elastic.co/security-labs/blog/alert-triage-agentic-soc-elastic-workflows). Compare publicly documented functionality separately from measured outcomes.

## 0.2 delivery checkpoint

| Area | Implemented and checked locally | Open release work |
| --- | --- | --- |
| M0 | Overlap and retention reproduction, run manifests, capture conversion | Full v1 weight lineage, cold and warm latency distributions |
| M1 | Frame references, scoped signed native records, numeric request summaries, multi-file intake | Managed collector rollout, authenticated live streaming, HTTP/2 and HTTP/3 support |
| M2 | Group-held-out byte CNN, LightGBM, separate fusion and threshold sets, ONNX parity, transfer tests and drift monitor | Both candidates failed transfer checks. Keep shadow-only. Collect new, independently labeled sites before promotion. |
| M3 | Signed three-role verification, replay, contradiction checks, cross-case leads and removal sensitivity | Trusted clock alignment, end-to-end provenance graph and evidence acquisition utility study |
| M4 | Adaptive case-local planner, bounded reads, signature reviewer, alternate-source checks, cited reports, optional loopback model ordering | Live provider evaluation, curated memory, role-based tools, human review workflow |
| M5 | Service coverage, model panels, exportable investigations, related-case pivots and desktop/mobile browser checks | User study, persistent assignments, accessibility audit, enterprise boundaries |
| M6 | Eight cases, 128 source masks, 62 unique nonempty per-case views, 186 completed harness trials and 41 budget stops | Separate independent truth collection, external replication, rights review and publication |

See [model experiments](../research.md) and [trust and harness design](../verification.md). Before expanding operational scope, prioritize external validity. Use a new collection site with adjudicated outcomes and a frozen comparison protocol. No shadow scores should enter a verdict, filter or queue rank without a separate evaluation and release decision.


## 0.3 delivery checkpoint

| Area | Implemented and checked | Remaining evidence for release |
| --- | --- | --- |
| M0 and M2 | [External study](../generalization.md), pinned data manifest, reproducible frozen report, two exploratory models, transfer and recalibration panels | No candidate meets both thresholds. Obtain fresh sites with temporal and independently adjudicated records before a new promotion attempt. |
| M1 | Local JSON Lines follower, retry-safe stream ingestion, per-stream revisions and bounded storage | Authenticated collectors, lifecycle and rotation, backpressure and measured sustained load |
| M3 | Repeated signed denials by principal and operation, supporting evidence pivot | Evaluate with real ordered authorization data and measure review burden |
| M4 | Required-source reads, missing-evidence stops, challenge metadata and bounded retrieval of prior case summaries | Live provider comparisons, independently adjudicated tasks and access control |
| M5 | [Workspace](../../INSTALLATION.md#live-feeds-and-investigation-memory), saved reviews, notes, replay under current keys, export, removal and live refresh | Retention policy enforcement, collaboration, encrypted storage and access audit |
| M6 | [22 additional scenarios](../verification.md#stress-study), synthetic forwarding and browser persistence tests | Prospective evaluation, reproducibility outside this machine, analyst comparisons and rights review |

The repository is a single-user preview. The core case policy stays at hellix/0.2 because its impact predicates have not changed.

## 0.4 behavioral generalization checkpoint

- M1 and M3 now support signed origins, service-local account histories, temporal entity links, tied-record suppression and bounded paths from allowances to earlier denials. Studio shows the cited events and separates inferred associations from signed fields.
- M2 adds a next-token GRU, Markov and marginal baselines, two graph statistics and causal local threshold updates. The [external study](../behavior.md) includes the frozen protocol, pinned data, annotation audit, per-environment reports and cold-start breakdowns. No detector met the release gate.
- M5 and M6 add a separately signed identity demonstration, history and graph exploration, exportable benchmark results and browser checks across five widths. Run `python -m lab.identity_smoke` against the preview with Playwright installed.
- The next gate requires fresh, adjudicated, multi-site histories and a prospective review budget. The LANL slice and RBA prefix now count as diagnostic sites. Neither graph links nor model scores are impact predicates.

## 0.5 cold-start checkpoint

- M2 adds an inductive temporal graph neural network, masked history comparison, self-supervised pretraining, delayed head updates and a retention experiment. [Study, sources and reproduction](../inductive.md) cover five primary streams and two additional first-account studies.
- M1 and M3 support a signed origin group as optional context on a separate graph. Missing groups never form a shared node. The preview isolates services and recomputes weights from a frozen starting point for every replay.
- M5 and M6 add **Research lab → Cold start**, per-cohort comparisons, an exportable retrospective cutoff diagnostic and a signed sample replay. Check with `python -m lab.cold_smoke`.
- The release gate remains closed. Group history increased coverage, while first-account detection was weak even with retrospective cutoff selection. Next compare verified context available before login against simple frequency and frozen graph baselines on fresh, adjudicated sites. Keep the seven inspected sources for development.

## 0.6 verified context checkpoint

- M1 and M3 add independent directory and device assertions bound to one authorization record. Service scope, signature, timing and issuer independence govern eligibility. Model scores have no authority over case dispositions.
- M2 compares peer frequency, temporal graph surprise, identity, device, joint and hybrid signals on four new public sources. Separate signed simulations test learned fusion, pooled calibration, domain shift, stale data and an uninformative negative control. See [results and limits](../context.md).
- M5 and M6 add interactive cohort results, a signed replay, explanatory scores, automated browser checks and a local evaluation harness with separate adjudications.
- Release remains blocked. All four external sources and six stress scenarios are now diagnostic. Obtain fresh independently adjudicated sites with native signed records, predeclare the review budget, evaluate a prospective interval including missing claims, and validate effects on legitimate shared-device users before giving the model operational influence.

## 0.7 uncertainty and selective verification checkpoint

- M1 and M3 accept an optional fourth collector under a separate verification domain. Invalid, stale, mistimed, missing or mismatched answers cannot narrow the uncertainty range. Research decisions stay separate from case dispositions.
- M2 includes value-of-information ranking, explicit abstention, fixed queue budgets, class-conditional conformal sets, two organization-disjoint GUIDE experiments, four external login sources and signed verifier sensitivity tests. See the [study and source manifest](../selective.md).
- M5 and M6 include interactive policy comparisons, first-incident and first-login slices, reply quality controls, local replay and export. Run `python -m lab.select_smoke` with Studio on port 8731 and Chromium installed.
- Keep deployment blocked. All inspected sites are now development data. Prospective validation needs separate adjudications for selected and unselected logins, actual response quality and nonresponse across independent new sites, and a review of the workload imposed on small sites.

## 0.8 domain transfer and verifier reliability checkpoint

- M1 and M3 add chronological service-local transfer scores and a conservative update for independently signed replies. The local audit ledger tracks service, issuer, method, trust domain and key. Demo imports never load it.
- M2 compares balanced training, group DRO, paired observation interventions, joint training and a place-rarity baseline on five previously unused synthetic publications. All five are now diagnostic data. See the [protocol](../domain-protocol.md), [findings](../domain.md) and [field evaluator](../../INSTALLATION.md#domain-transfer-and-verifier-audits).
- M5 and M6 add the **Domain shift** workspace, signed example, JSON export, transfer diagnostics, history reset and matched verifier stress trials. Reproduce the browser checks with `python -m lab.domain_smoke`.
- Release remains blocked. A prospective test needs independently adjudicated new services, genuine first observations with positive cases, separate verified identity and device-enrollment evidence, response coverage including outages and a fixed review budget. Keep first-contact and previously audited verifiers separate. Retain the 80% recall and 1% background screen for every site and cohort.

## 0.9 first contact checkpoint

- M1 and M3 verify device possession, signed appraisals, enrollment changes and current identity relationships. Missing claims, conflicting histories and replayed challenges defer the decision. Enrollment and team allocation remain independent of observed traffic.
- M2 adds six previously unused synthetic publications, four signed simulations with three further seeds each, WebAuthn fixture checks, a field evaluator and a diagnostic for indistinguishable observations. See the [protocol](../contact-protocol.md) and [study](../contact.md).
- M5 and M6 add the first-contact study, export, signed examples, grant paths and enrollment timelines. Run `python -m lab.contact_smoke` against the built Studio.
- Keep operational influence blocked. The next prospective evidence should independently establish user intent for a particular sensitive action on an otherwise valid device. Measure coverage, legitimate friction and errors on valid-grant incidents, legitimate onboarding, recovery and shared equipment. Keep these publications out of any new holdout.

## 0.10 transaction intent checkpoint

- M1 and M3 link the signed login to transaction confirmation, per-action permission and continuous session evidence. Evaluate scope, prior usage and session continuity at authorization time. Compare the separately signed receipt afterwards.
- M2 adds four previously unused historical publications, disjoint manager and resource tests, 28,800 controlled signed actions and a [field evaluator](../../INSTALLATION.md#transaction-intent-replay). See the [protocol](../intent-protocol.md) and [study](../intent.md). Mark these sources as seen for future evaluations.
- M5 and M6 add Studio comparisons, replay, receipt isolation, export and browser checks via `python -m lab.intent_smoke`.
- Keep enforcement blocked. A valid approval can still represent a misled user. Evaluate independent prior business instructions and trusted recipient verification prospectively, including changed instructions, legitimate corrections, incomplete evidence and repeated alerts. Use service-disjoint holdouts and independently adjudicated outcomes. Retain the first-action and all-action release criteria.

## 0.11 independent business intent checkpoint

- M1 and M3 add signed pre-login instructions, revision and consumption status, independent account ownership, and a possible-deception finding for previously supported payments. Keep action authorization, execution and impact findings separate.
- M2 evaluates 9,600 simulated payments across 12 runs, three previously unused procurement jurisdictions and UK provider-level scam data. See [protocol](../business-protocol.md), [results](../business.md) and [field evaluator](../../INSTALLATION.md#business-intent-replay). Reserve different sources for future tests.
- M5 and M6 add eight signed payment examples, prior-order comparison, repeat-run metrics, export and browser checks via `python -m lab.business_smoke`.
- Enforcement remains blocked. Seek independently adjudicated, service-disjoint recordings, including deceptive suppliers with accurate account details. Evaluate independent evidence of actual business need, known-channel contact verification, supplier onboarding and fulfillment. Measure legitimate amendments, availability and reviewer burden under realistic incidence before any operational use.

## 0.12 purchase legitimacy checkpoint

- M1 and M3 add independent requisition, supplier standing and previously established callback checks. Bind observations to one approval and order revision. Detect shared provenance and repeated requisition use. A signed language caution can withhold support without declaring fraud.
- M2 adds 7,200 controlled purchases, cross-publication price and message experiments using six previously unused datasets, and a service-scoped [field evaluator](../../INSTALLATION.md#purchase-legitimacy-replay). Retire these sources from future holdouts. See the [protocol](../legitimacy-protocol.md) and [study](../legitimacy.md).
- M5 and M6 add **Legitimacy** in Studio, eight signed examples, decision explanations, comparison tables and JSON export. Reproduce with `python -m lab.legitimacy_smoke`.
- Operational use remains blocked. Next test upstream provenance completeness, independently collected procurement history and real-world review burden. Capture losses and fulfillment for later adjudication. Avoid inferring fraud from any individual price pattern or language feature.

## 0.13 organizational trust checkpoint

- M1 and M3 add a signed organizational control map, shared-provider checks, service-scoped reciprocal approvals and historical witness reliability from a three-auditor panel. Keep impact and purchase outcomes separate.
- M2 adds 5,760 controlled payments, nine matched stress conditions, five public graphs and a [field evaluator](../../INSTALLATION.md#coordination-replay). Reserve new organizations and networks for future tests. See the [protocol](../coordination-protocol.md) and [results](../coordination.md).
- M5 and M6 add **Coordination**, ownership paths, earlier-payment navigation, audit votes, population comparisons, export and a browser test via `python -m lab.coordination_smoke`.
- Keep enforcement disabled. Next obtain independently maintained control registers and adjudicated service windows. Test omitted affiliations, common upstream auditors, multi-party approval cycles and operational review burden before any rollout.

## 0.14 independent provenance checkpoint

- M1 and M3 count groups of independently registered origins, permit local suspension, and trace time-ordered cycles involving two to five participants. Preserve prior findings.
- M2 adds matched signed trials across five conditions, held-out Japanese and Italian procurement data, and a worker-judgment duplication study. See the [protocol](../lineage-protocol.md), [research report](../lineage.md) and [field setup](../../INSTALLATION.md#independent-provenance). Retire these public environments from future unseen tests.
- M5 and M6 add **Provenance** in Studio, a five-source comparison, linked approval paths, reports and JSON export. Run `python -m lab.lineage_smoke`.
- Keep enforcement disabled. Next measure evidence completeness against independently maintained records. Prioritize selective loss of dissent, undeclared common control and missing links in signed history. Acquire independently adjudicated recordings from multiple organizations before changing deployment policy.

## 0.15 evidence completeness checkpoint

- M1 and M3 add a signed, append-only service log, four stateful witnesses, a separately pinned terminal head and a five-source comparison. Separate absent registrations, delivery gaps, selective loss and substitutions from payment findings.
- M2 adds 256 signed stress cases, ten paired loss controls and new PyPI, npm and Go checksum log experiments. The registries share Rekor. The Go log is independently operated. Retire these releases and ranges from future unseen tests. See the [protocol](../transparency-protocol.md), [study](../transparency.md) and [field setup](../../INSTALLATION.md#witnessed-evidence-logs).
- M5 and M6 add **Transparency** in Studio, nine signed payments, a source-by-source receipt display, checkpoint inspection, export and browser checks via `python -m lab.transparency_smoke`.
- Keep enforcement disabled. Evaluate an independently maintained inventory of expected events, naturally occurring delivery failures, witness outages and adjudicated outcomes across new organizations. Quantify the cost of deferral and test how to recover missing evidence without trusting a compromised majority.

## 0.16 independent event recovery checkpoint

- M1 and M3 reconcile separately pinned inventories, recover original signed artifacts, compare control graphs under a bounded read budget and keep the earlier assessment intact. The field command also supports an empty delivery.
- M2 repeats all 256 signed conditions and tests inaccurate sources, outages and a stricter review threshold. Retire Baton Rouge, Urbana and the 2022 FEC committee filing window from future unseen tests. See [protocol](../recovery-protocol.md), [results](../recovery.md) and [field instructions](../../INSTALLATION.md#independent-event-recovery).
- M5 and M6 add **Recovery** in Research lab, nine examples, verification receipts and export. Run `python -m lab.recovery_smoke` against Studio on port 8731.
- Keep enforcement disabled. The next milestone needs naturally incomplete records from new organizations, independent adjudication, temporal availability and realistic costs of delayed or wrong decisions. Measure unresolved cases and shared-source failures separately.

## 0.17 adaptive trust checkpoint

- M1 and M3 add a prior audit ledger with two separate signers, service-scoped source history, temporary suspensions, a leave-one-out sensitivity check and sequential acquisition with asymmetric losses. Keep the policy advisory and opt-in.
- M2 replays seven signed failure regimes and five new external streams. The exploratory joint policy failed to restore coverage on the subsequent holdout. Retire UCI 327, 379 and 967, HITspam CrowdFlower and Bluebirds from future unseen tests. See the [protocol](../adaptive-protocol.md), [results](../adaptive.md) and [local setup](../../INSTALLATION.md#adaptive-evidence-trust).
- M5 and M6 add **Adaptive trust**, signed sample history, audit pricing, read decisions and exports. Run `python -m lab.adaptive_smoke` against Studio on port 8731.
- Next, measure service-specific prevalence, time to detection after a source changes, real audit workload and independent resolution of deferred incidents. Evaluate policy selection prospectively on unseen organizations before enabling any automated response.
## 0.18 calibrated decision recovery checkpoint

- M1 and M3 add two separately signed reserve maps, a dual-attested service calibration snapshot, directional error screens and delayed audit alarms. The review-only recheck preserves Balanced decisions and its total read ceiling. Full reserve remains a separate optional assessment.
- M2 repeats the seven signed scenarios and five reserve conditions. Compare held-out spam classification across Ling, SpamAssassin, CEAS 2008, YouTube and TREC 2007. Retire all five and the Enron and TREC 2006 training inputs for future unseen claims. See the [protocol with amendments](../resolution-protocol.md), [results](../resolution.md) and [field setup](../../INSTALLATION.md#calibrated-decision-recovery).
- M5 and M6 add **Decision recovery** under Research lab, a replay, monitoring and error details, and study and receipt exports. Run `python -m lab.resolution_smoke` with Studio on port 8731.
- Keep enforcement disabled. Prioritize truly separate organizations with naturally missing evidence, verifiable administrative independence, delayed unbiased outcomes, and measured analyst effort. Evaluate a predeclared policy on the actual deferred population, including correlated reserve and auditor failures. Sixty-four labels enabled no direction, and the cross-channel reserve deferred every case.
## 0.19 few-label audit checkpoint

- M1 and M3 add a review-only batch route with a pinned pre-draw commitment, dual-attested outcomes, exact sampling without replacement and warnings for shared failures. The offline flow pilot accepts separate training and audit labels. [Flow procedure](../../INSTALLATION.md#few-label-flow-audit) · [Signed setup](../../INSTALLATION.md#signed-batch-review).
- M2 tests frozen transfer on BoT-IoT, ToN-IoT and CSE-CIC-IDS2018. A subsequent four-measurement pilot covers CTU-13, IoT-23, CICIDS2017, HIKARI-2021 and BCCC-cPacket Cloud DDoS 2024. Retire all eight and UNSW-NB15 from future unseen claims. [Study](../limited.md) · [Protocol and amendments](../limited-protocol.md).
- M5 and M6 add **Few labels** under Research lab, pilot and audit budgets, failure controls, signed replay and two exports. Run `python -m lab.limited_smoke` with Studio on port 8731.
- Keep enforcement disabled. The latest directional agreement check is exploratory. Freeze it before testing new independent low-prevalence sites. Obtain external custody of sampling commitments and real human labels, report per-site coverage and missed incidents, account for repeated audits and measure analyst capacity.

## 0.20 rare attack discovery checkpoint

- M1 and M3 add local four-flow query rounds, replayable transcript validation, separate audit draws and review-only output. [CLI and API](../../INSTALLATION.md#active-flow-labeling).
- M2 adds a masked denoising encoder, pool-only scaling, isolated-flow ranking, four comparison methods and a zero-label control. [Protocol](../rare-protocol.md) · [Order sensitivity](../rare-sensitivity.md) · [Study](../rare.md). Retire InSDN, IoTID20, LabFlow, LUFlow and LITNET from future unseen claims.
- M5 and M6 add **Rare attacks**, a synthetic practice session, per-collection budgets, ten additional partitions, exports and five-width checks in `lab.rare_smoke`.
- Keep automatic enforcement off. Active selection improved discovery, while the benefits of the encoder and local scaling varied across partitions. None of the 1% review groups passed. Production integration should preserve the distinction between a ranking, an audit and a verified outcome. Require new prospective data before changing defaults.

## 0.21 Unified AI investigation checkpoint

Delivered on the single-user workstation. [Integration report](../pipeline.md) · [Operator instructions](../../INSTALLATION.md#unified-investigations) · [Run results](../pipeline-results.json).

- M1 and M3 share one parser, scoped collector registry, immutable observation set and evidence policy across Studio, the API, CLI and feed snapshots. Verify stream revision and digest, reject crossed service namespaces, withhold incomplete runs and keep recovery decisions separate from impact.
- M2 and M4 route the applicable checks from 0.1–0.20 through the same run. The planner can select an evidence source or prioritize a follow-up. Network, application, identity, business, audit and other specialists produce bounded outputs. The final verifier checks the cited outcome against the original events. Contradictions and unavailable models stay visible. No autonomous remediation.
- M5 adds AI desk with source and recovery budgets, trace, coverage, queue, evidence inspection, optional 0.20 transcript, scoped recall, receipt management and export. Reports and journal entries remain separate from the observations.
- M6 exercises every stage across 12 replay collections and optional side inputs. All 140 focused runs matched the existing policy. The 71 intentionally underfunded multi-source runs withheld their conclusions. Test the specific configured local and hosted language models before enabling them for real analysts. Provider contract tests used simulated responses.
- Deployment boundary remains one trusted user on loopback. Before any shared deployment require authentication, tenant isolation, evidence access control, secure storage, explicit retention, independent operational review, realistic capacity tests, provider privacy approval and rollback. Preserve the offline experience and the unchanged SIH source tree.

## Delivery roadmap after 0.21

The product keeps three connected views. Simple mode explains a session to a beginner. Professional mode exposes investigations, evidence checks and analyst controls. Research Studio keeps the original studies, negative results and reproducibility instructions. All three must cite the same underlying run and display whether evidence is live, replayed or simulated. Research can continue without blocking the demonstration app.

### 0.22 · Security ecosystem

**Implemented in the local preview.** [Integration decisions, boundaries and reproducible checks](../ecosystem.md) · [Upstream fixtures](../ecosystem-results.json) · [Policy regression](../pipeline-022-results.json)

1. The ten requested projects and nine earlier additions now have recorded adoption decisions, revision links and trust boundaries. Only pySigma and YARA-X are new runtime libraries. Other work uses read-only format adapters, independent UI features, reference categories and isolated demonstrations.
2. Run tool demo combines seven example reports with the signed refund case. The live stage map, source-removal comparison, artifact and event citations, optional local decode steps and report draft use the same investigation. Workflow and rule tests cover unavailable engines, duplicates, binding errors, private fields and missing evidence. A matching rule may raise review priority. It cannot supply a signed observation.
3. Keep the matrix below as the original acceptance contract. Production follow-up includes more native export versions, independent endpoint provenance, measured clean-install resources, a concrete SysReptor project design round trip and operational privacy review. Preserve the six explicit sensor categories as interpretation aids. Detection recall for those classes is unmeasured.
4. Carry the working receipt, measured pipeline, report, offline sample and comparison forward into the one-click app. Keep 0.23 capture consent, 0.24 scenarios and 0.25 presenter materials as separate delivery gates. No real compromise, live device capture or academic contribution is implied by the simulated results.

Review all ten resources against a written integration contract. Record version, license, provenance, maintenance, data leaving the machine, storage, sandbox needs, resource cost, operating systems and an explicit adopt, reference or defer decision. Keep heavyweight tools optional. Prefer a documented read-only export over coupling the workstation to an external process. A reference-only decision needs a reason in the integration matrix.

| Resource | Planned use | Acceptance check |
|---|---|---|
| [Vulhub](https://github.com/vulhub/vulhub) | Assess isolated training fixtures and sanitized recorded observations | Offline replay works without exposing a vulnerable service |
| [capa](https://github.com/mandiant/capa) | Import static capability reports for authorized artifacts | Preserve digest and tool version, distinguish capabilities from execution |
| [CyberChef](https://github.com/gchq/CyberChef) | Evaluate local decoding recipes for selected evidence | Show original and transformed values with provenance and size limits |
| [mitmproxy](https://github.com/mitmproxy/mitmproxy) | Import consented, redacted HTTP session exports | No silent interception, certificate installation or secret retention |
| [TruffleHog](https://github.com/trufflesecurity/trufflehog) | Import masked secret findings from owned repositories | Never store or display working credentials or attempt credential verification |
| [PayloadsAllTheThings](https://github.com/swisskyrepo/PayloadsAllTheThings) | Defensive taxonomy and detection coverage reference | Map detection gaps to harmless fixtures with attribution |
| [Web Check](https://github.com/Lissy93/web-check) | Assess offline import of posture reports for owned services | Separate configuration observations from transaction outcomes |
| [Sigma](https://github.com/SigmaHQ/sigma) | Evaluate a licensed detection-rule subset with explicit field mappings | Track rule ID, version, source requirements, positive and negative controls |
| [SysReptor](https://github.com/Syslifters/sysreptor) | Evaluate compatible analyst report export | Verify redaction, citations, uncertainty and evidence links after export |
| [Exegol](https://github.com/ThePorgs/Exegol) | Evaluate reproducible research environment patterns | Keep specialist tooling isolated from the end-user installer |

First implement a common artifact envelope, schema validation, import size caps, secret redaction, immutable source hashes and per-adapter failure isolation. Prioritize detection rules, approved HTTP exports and report generation. Then evaluate static reports and local transformations. Gate each adapter with corrupt, duplicate, oversized, missing-field and unavailable-dependency tests. The agent never runs commands supplied by an imported report. Use licensed sources, public interfaces and independent implementation. No proprietary dependency is currently required.

### 0.23 · One-click application

**Implemented for a single Windows workstation.** [Protect guide and verification](../protect.md) · [Policy regression](../pipeline-023-results.json) · [Assistant development checks](../assistant-023-results.json)

- Protect opens by default. The prepared Windows launcher, explicit start, timer, live metadata, drop counter, sensor picker, stop, discard, local history, crash checkpoint, deletion and empty-state handling are implemented. The service stays on loopback. Npcap is optional and separate. TCP sampling provides limited visibility.
- Protect runs the real investigation pipeline and adds a local question classifier, optional constrained model routing, evidence references, source comparisons and report exports. Studio reruns the same snapshot and focus with the offline planner. A visible banner links back during live monitoring.
- Device monitoring is passive and cannot establish the outcome of encrypted application traffic. The offline simulation is clearly separate. Model promotion, clean-machine and independent beginner evaluation, broader accessibility checks, production isolation, signed packaging and Android remain open.
- The [0.24 Range checkpoint](../range.md) carries these controls into fictional environments with reset, replay, signed evidence and independent local retention.

Original delivery criteria

1. Build a responsive web interface backed by a local desktop collector. Evaluate a signed Windows package and an Android companion separately. Document platform visibility and permissions before promising device-wide capture.
2. Start with **Start capture → use the device → stop and analyze → session summary**. Include explicit consent, scope, sensor and permission checks, a visible timer, event counts, dropped records, stop and discard, crash recovery and deletion. Minimize collection. Keep payload retention disabled by default.
3. Freeze the session, run the versioned investigation pipeline and present findings by urgency with plain-language explanations, technical evidence, what remains unknown and recommended next steps. Explain encrypted or unsupported traffic and missing application/audit evidence. An empty capture must never become an all-clear.
4. Add a guided assistant grounded in the selected report, with clickable citations and an offline fallback. Allow one click from a finding to the exact Professional investigation or Research Studio experiment. Preserve analyst controls and original studies.
5. Test at phone, tablet and desktop widths with keyboard navigation, contrast checks and a beginner walkthrough. Verify install, permissions denied, no traffic, incomplete sources, provider outage, export and reset. Require an unassisted start-to-report run on the evaluator's target machine.

### 0.24 · Demonstration environment

[Implemented workstation preview](../range.md) · [Replay regression](../pipeline-024-results.json) · [Browser checks](../../lab/range_smoke.py)

- Six fictional apps offer 26 variations. Guided and independent runs cover transfers, checkout, harmless files, enrollment, supplier approvals and rare-flow labeling. Range plays signed observations in order. The local investigation pipeline streams its actual checks after the presenter stops the simulation.
- An evaluator can remove and restore records, see the change in the conclusion, and return to the saved comparison. Protect answers questions with citations and exports the session. Studio carries the focus, evidence and optional learning transcript into the AI desk and links to related research.
- Browser automation checks every variation on a disposable workstation with external requests blocked. The compatibility suite covers 140 earlier transactions. Live attack testing, field accuracy, clean-machine deployment and unassisted presentation are outside this checkpoint.
- Next, use the 0.25 rehearsal and packaging gates below. Keep the student's contributions separate from inherited work and independent evaluation separate from the classroom exercise.

Original delivery criteria

- Package offline, consented and clearly labeled scenarios for ordinary traffic, suspicious requests, blocked activity, a signed state change, an incomplete case, a misleading approval and missing or conflicting evidence. Include an optional rare-flow labeling round. Use harmless simulation or reviewed recordings and keep other machines out of scope.
- Present the same session controls as the consumer app. Animate actual ingestion progress, detection signals, signed timeline, identity links and the source-removal challenge. Let the evaluator remove one supporting record and observe the resulting change.
- Include a deterministic reset and a no-network fallback. Distinguish a replay from an actual capture at every screen. Keep ground truth out of the investigation until scoring. Test repeated runs with signatures checked, offline resources, no residual personal data and no external action.

### 0.25 · Presentation and release

- Delivered the [private Windows kit and review materials](../review.md), refreshed Protect and Range, integrated optional free GLM question routing, and repeated the [140-case comparison](../pipeline-025-results.json). The recorded walkthrough replaces the planned slide deck at the presenter's request.
- The [seven A4 sheets](../../review/Review-I.pdf) include a literature survey. Use the [separate guide](../../review/Presenter-Guide.pdf) to rehearse the three-minute experiment, answer questions and handle a failed live demonstration. Consult the [system and evidence diagrams](../../review/Architecture.pdf) to explain why an omitted observation changes the decision.
- The delivery boundary is a private demonstration. The full release gates below still require a separate physical laptop, presenter rehearsal, contribution details, rights review and publication approval.
- Identify the original hackathon work and contributors, later research, and the student's own implementation, experiments and evaluation separately. Include an honest contribution statement and a demo script the presenter can explain independently.
- Package a clean installer, model and dataset rights inventory, software bill of materials, versioned configuration, checksums, offline sample, backup, restore, uninstall and rollback instructions. Test from a clean machine without development keys or a pre-populated workstation cache.
- Require a timed rehearsal, evaluator-driven variations, replay and live failure handling, privacy review and approval before publication. Keep the research archive accessible. Publish claims only for the measurements actually reproduced.

### Research backlog alongside delivery

Maintain prospective tests on genuinely independent deployments with precommitted budgets, delayed ground truth, domain shift, low prevalence, label cost, false leads and missing evidence. Compare planning strategies under equal budgets and measure unsupported claims, abstention and analyst time. Retain the 0.20 negative results and keep benchmarks already seen out of new holdout claims. No model promotion or automated enforcement follows from a replay score.
