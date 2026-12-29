# Cerberus Hellix 0.21 · Unified investigations

[Studio and API guide](../INSTALLATION.md#unified-investigations) · [Benchmark results](pipeline-results.json) · [Delivery roadmap](plans/2026-12-27-cerberus-hellix.md#delivery-roadmap-after-021)

A transaction now has one investigation path across evidence, detection, identity, business controls, recovery and optional flow analysis. **AI desk → Run pipeline** opens the result. The focused case receives a verified outcome or a withheld result. The surrounding cases receive follow-up priorities. The underlying impact policy remains `hellix/0.2` so earlier claims can be compared with this run.

## What happens in one run

1. The [coordinator](../hellix/harness/pipeline.py) takes an imported JSON Lines snapshot or a pinned feed revision. It shares the parser, collector profile and enrichment functions with the original [API](../hellix/api.py). It rejects transaction identifiers that span services. Demo pins apply only to unmodified sample observations.
2. The [source investigator](../hellix/harness/run.py) asks for evidence in an order that depends on the observations already read. It can address eight source groups including session continuity. It stops on budget exhaustion or missing required sources. The budget controls the investigation trace. Intake and initial case selection already see the complete input.
3. On a complete read, [specialists](../hellix/harness/specialists.py) derive measurements and follow-up tasks. The identity graph uses the full snapshot to preserve previous sign-ins and cross-case links. Payment recovery uses one chosen method within the allowed number of extra reads. Separate flow records require their own transcript. Coverage shows which branches ran.
4. The skeptic removes each source in turn and records changes. An independent pass through the same deterministic policy checks the verdict, reason, next step, exact citations and full source coverage. The two computations share the same policy implementation. They do not provide independent ground truth.
5. The [planner](../hellix/harness/providers.py) can rank an approved follow-up task. The evidence policy's recommendation always remains visible. Earlier investigations can suggest a comparison. The [journal](../hellix/harness/journal.py) is opt-in and stores compact receipts. The full export also includes focused specialist details, flow results and inventory checks. Protect both forms as sensitive.
6. The [Studio view](../studio/src/Pipeline.tsx) exposes source reads, supporting records, per-stage counts, analyst tasks, earlier runs and the review queue. Selecting a queued case requires a new run. No component blocks a connection, approves a payment or executes a response.

### Interpreting a result

- **Outcome** answers what the supplied records establish. Confirmed impact requires a signed, ordered denial, matching application action and committed effect with bound identifiers, distinct trust domains and no conflicts. An HTTP status or anomaly cannot establish impact.
- **Control review** asks whether an action merits an independent check. For the sample payment Y-A-Y-3-1, the batch strategy found a conflict in two extra reads. Its transaction impact stayed inconclusive. A recovered missing action is kept separate from the focused transaction.
- **Follow-up priority** orders the AI desk queue. Confirmed impact comes first. Suspected impact, contradictory evidence and control or execution concerns follow. Model, identity and audited flow signals can request inspection. The original Investigations list retains its evidence-policy order.
- **Coverage** counts observations, model scores, checks, discovered actions or labels according to the row. A nonzero count indicates computation, including abstentions and failed checks. It is not a measure of correctness. In particular, the alternative recovery strategies need different evidence. Only the selected strategy runs.

## Connections to earlier work

| Version | Executable contribution | Evidence required |
|---|---|---|
| 0.1 | Normalize and group observations | Native events, supported Zeek or EVE rows, or converted capture |
| 0.2 | Verify effect, conflicts, order and signatures | Transaction records and collector pins |
| 0.3 | Source planning, local request models, memory and feeds | Relevant request paths or numeric query shapes |
| 0.4 | Sign-in sequence models, identity graph and denial windows | Verified login history |
| 0.5 | Frozen and adaptive temporal graph estimates | Prior account or cohort observations and model bundle |
| 0.6 | Directory and device checks | Signed context |
| 0.7 | Uncertainty and selective verification | Calibration and eligible response evidence |
| 0.8 | Transfer scores and verification quality | Local transfer bundle and eligible context |
| 0.9 | Enrollment, provenance and relationship checks | Bound device and identity assertions |
| 0.10 | Session continuity, authorized terms and execution | Scoped action, confirmation and optional receipt |
| 0.11 | Independent mandate and recipient checks | Order and ownership assertions |
| 0.12 | Legitimacy, corroboration and deception indicators | Demand, standing, callback and communication evidence |
| 0.13 | Organizational control and coordination | Signed control map and assurance history |
| 0.14 | Lineage, independence and cycles | Source histories and pinned roots |
| 0.15 | Completeness and selective loss | Pinned transparency log |
| 0.16 | Discover missing actions and recover original evidence | Authenticated inventories and observations |
| 0.17 | Adaptive trust and cost-aware recovery | Eligible strategy and adjudication history |
| 0.18 | Domain calibration and reserve review | Independent reserve reports and pins |
| 0.19 | Finite cohort review | Precommitted signed audit and two witness reports |
| 0.20 | Active selection, transfer and rare-flow audit | Optional transcript, independent audit and explicit flow associations |

Training, ablations and dataset evaluation remain in Research lab. The pipeline consumes their runtime implementations and validated artifacts. It never trains on the evaluation labels during an investigation. Missing or unqualified evidence can leave a branch unavailable. Local model bundles under `.hellix/models` are excluded from source control. The earlier study guides cover their reproduction. The supplied 0.20 encoder is versioned separately in `bench`.

## Planning and data boundaries

The specialist roles share a process. Neural models and trees produce advisory scores. The default planner uses deterministic rules. Optional [Ollama](https://docs.ollama.com/api/generate) and [OpenAI](https://platform.openai.com/docs/api-reference/chat/create) adapters receive only a closed vocabulary of source names, event kinds and follow-up categories. Model output must be a single permitted choice. Invalid structure, unexpected values, excess output, provider unavailability and timeouts cause deterministic fallback. Operators configure models and credentials outside investigation inputs.

The API permits two concurrent pipeline requests per server process. Provider calls share two worker slots. Timed-out workers retain their slot until the underlying call exits. A job can attempt two source selections and one follow-up choice. Receipts record accepted choices, elapsed times and reported token counts when available. They do not estimate monetary cost. The code does not offer arbitrary tools, terminal access, arbitrary endpoints or free-form generated findings.

The snapshot hash covers input bytes. The context digest covers the enriched report. The trust digest covers the local collector configuration. The receipt digest covers the compact receipt before adding the digest field. Timing and provider choices may differ across runs. Keep the original input, flow transcript, local trust files, model artifacts and inventory versions to reproduce a decision. PostgreSQL, multi-user access control, independent receipt custody and isolated workers remain deployment work.

## Validation on this workstation

| Exercise | Observation |
|---|---|
| 12 built-in collections | 140 focused transactions matched the existing policy and exact supporting IDs |
| One-read budget on all multi-source cases | 71 of 71 withheld a conclusion |
| Recovery | All eight strategy paths exercised within the configured three-read ceiling |
| 0.20 integration | An eight-label transcript replayed alongside the primary case. Tests also covered a completed audit and a mismatched assignment |
| Independent local test keys | A live feed moved from inconclusive to confirmed only after adding the signed effect. A stale stream revision returned 409 |
| Planner stress | 62 source subsets, 186 completed runs and 41 shortened runs. Zero mismatches, bad citations, false confirmations or premature outcomes in these fixtures |
| Regression suite | 405 Python tests and 20 Studio browser suites passed. The new workflow ran at 390, 768, 1,024, 1,280 and 1,400 pixels |

The [integration benchmark](../lab/pipeline_bench.py) exercises all twenty versions across the suite. Of the 140 outcomes, 134 were inconclusive. Many fixtures isolate business or identity checks and lack an impact chain by design. Only the eight original demo outcomes have a second expected-outcome file. The comparison measures integration consistency. It does not estimate real-world attack accuracy. The 0.20 low-prevalence limitations remain.

The local request, shape, sequence and graph models were available for these tests. The two optional language-model transports were tested with simulated responses, including malformed choices and outages. No hosted request was sent and no live Ollama quality or latency claim is made. The workstation remains intended for one trusted user on loopback. Actual deployment requires prospective evaluation and the controls in the [implementation plan](plans/2026-12-27-cerberus-hellix.md).

### Reproduce

Use the project environment and the earlier local model bundles. Start Studio before the browser check. The benchmark uses a temporary database and rewrites the aggregate results file. The browser smoke test creates a uniquely named synthetic feed and removes its own test rows.

```powershell
$env:OPENBLAS_NUM_THREADS=1
$env:OMP_NUM_THREADS=1
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m lab.pipeline_bench
.venv\Scripts\python -m lab.agents
npm --prefix studio run build
python -m lab.pipeline_smoke
```

Run the last command from an environment with Playwright Chromium installed. The optional language model contract, privacy checks, malformed inputs, journal isolation, live revisions and negative controls are in [test_pipeline.py](../tests/test_pipeline.py).
