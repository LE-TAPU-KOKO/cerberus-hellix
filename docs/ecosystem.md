# Cerberus Hellix 0.22 · Security tool integrations

[Setup and API example](../INSTALLATION.md#tool-evidence-and-reports) · [Policy regression](pipeline-022-results.json) · [Upstream fixture results](ecosystem-results.json) · [Roadmap](plans/2026-12-27-cerberus-hellix.md#delivery-roadmap-after-021)

## Demonstrate the difference between a warning and a verified outcome

1. Open **AI desk → Run tool demo** on the initial HX-1042 sample. No external account, vulnerable machine or network target is involved. A fictional service accepts a refund after a denial. The first question to ask is whether the balance changed.
2. **Findings** cites three signed sample records. E-100 records the denial, E-103 records the application action and E-105 records the ledger change. E-104 is HTTP 200. That status alone cannot answer the question.
3. Open **Compare results**. The verifier re-evaluates this same transaction with one source removed. Without the ledger it reports *Attempted*. Without the application it reports *Impact suspected*. Without authorization it reports *Attempted*. The other seven transactions include blocked, benign and inconclusive outcomes. Source removal tests dependence on evidence. It does not establish causality.
4. Inspect **Tools**. Seven synthetic inputs produce eight local rule matches. A training file and a simulated capa report share a digest with two endpoint reports. This is one file link. It gives no proof that the file ran. Select an event to inspect its observation. The local decoder can start from its detail. The ATT&CK links are optional external navigation.
5. **Pipeline map** shows measured counts and times. Eight stages ran in this example. An optional audited flow session adds a ninth. **Source trace** shows reads and **Coverage** explains which previous research stages applied. Zero means there was no corresponding output. Check warnings for missing engines.
6. In **Report**, review the pseudonymized draft. Save JSON or print to PDF. The separate **Export run** and **Export manifest** contain case metadata and belong in the analyst workspace.

The student can explain the evidence, change the budget, inspect a rule and reproduce a result. Describe the sample, earlier hackathon work and the presenter's own contributions separately.

## What runs here

The two new runtime dependencies are pySigma 1.5.1 and YARA-X 1.25.0 in [uv.lock](../uv.lock). The workstation reads approved files and exposes no command dispatcher, live credential check, interception proxy or external report submission. The offline planner is the default. The optional planner sees the pre-existing bounded menu and aggregate context, including the category for reviewing tool matches. Imported text never enters its instructions.

### The ten requested projects

| Project and source | Decision and behavior | Boundary and cost |
|---|---|---|
| [Vulhub](https://github.com/vulhub/vulhub) | Reference for repeatable, isolated exercises. The refund replay uses original, signed fixtures with a removable evidence source. | A vulnerable service creates an unnecessary live target and container dependency. No Vulhub image or claim that the sample came from Vulhub. |
| [capa](https://github.com/mandiant/capa/blob/master/capa/render/result_document.py) | Import a static JSON result with `meta.flavor=static`, `meta.sample.sha256` and `rules`. Count rules and retain bounded families and ATT&CK IDs from matched non-library rules. | Reads previously generated results. No disassembly or execution. Rule names and sample paths are dropped. |
| [CyberChef](https://github.com/gchq/CyberChef) | Independent browser recipe for URL, Base64 and hexadecimal text decoding. Start with manual text or an event detail. Inspect the original and each step. | Up to 4,096 input characters and four operations. No embedded CyberChef build, network recipe or persistence. Decoding expects UTF-8. |
| [mitmproxy](https://docs.mitmproxy.org/stable/concepts/options/#hardump) | Import HAR 1.2 as primary evidence. One transaction per entry, an optional response and numerical shape features. | No key installation or interception. Requires a consented export. Missing responses stay missing. |
| [TruffleHog](https://github.com/trufflesecurity/trufflehog) | Import masked results with boolean `Verified` and string `DetectorName`. Only finding counts, detector cardinality and reported verification counts survive. | Treat the producer's verification as a declaration. Never test credentials. Mask files before import even though the adapter drops credential values. |
| [PayloadsAllTheThings](https://github.com/swisskyrepo/PayloadsAllTheThings) | Taxonomy reference only. Map explicit Suricata attachment metadata to SQL injection, cross-site scripting, OS command injection, path traversal, server-side request forgery or XML external entity. | Six metadata-only control tests. No payload corpus, exploit runner or inference that an attack succeeded. Unknown labels stay unmapped. |
| [Web Check](https://github.com/Lissy93/web-check/blob/master/api/headers.js) | Read a flat response header map. Check presence of CSP, HSTS, Referrer-Policy and X-Content-Type-Options. | No target lookup. Header values and cookies discarded. Presence cannot assess the strength of the policy or its applicability to a specific response. |
| [Sigma](https://sigmahq.io/sigma-specification/specification/sigma-rules-specification.html) | Adopt the rule format. Thirteen [original transaction rules](../bench/ecosystem/sigma.json) with rule IDs, levels, field mappings, source events, attachment slots and suggested checks. | No general-purpose Sigma interpreter or bundled upstream rule collection. Budget scales with the fixed pack and focused transaction. |
| [SysReptor](https://github.com/Syslifters/reptor/blob/main/docs/projects-and-templates/finding.md) | Export one draft finding with status, title, summary, description, recommendation, affected components and references. Browser print uses the same data. | No server required. Custom project fields may need mapping. A live project round trip remains untested. |
| [Exegol](https://github.com/ThePorgs/Exegol) | Reference for reproducibility. Preserve file and pack hashes, tool versions when known, validation status and a local manifest. | No container or specialist toolkit installed. A hash establishes byte equality and cannot authenticate a producer. |

### The nine additions from the earlier design

| Project | How it contributes | Supported subset |
|---|---|---|
| [pySigma](https://github.com/SigmaHQ/pySigma) | Parse the fixed rule pack locally. Hellix matches the normalized fields. | Single selection, boolean equality and integer alternatives. All fields must match in the focused transaction. Unsupported pack semantics disable coverage. No user-supplied rules. |
| [Zeek](https://docs.zeek.org/en/current/logs/http.html) | HTTP JSON Lines as a primary source or transaction attachment. | Match responder or host and `zeek:<uid>:<trans_depth>`. Extract status counts. |
| [Suricata](https://docs.suricata.io/en/latest/output/eve/eve-json-format.html) | EVE HTTP and alerts as primary inputs or attachments. | Match destination and `eve:<flow_id>:<tx_id>`. Alert attachments need an integer signature ID. Optional `alert.metadata.cwe_id` recognizes 89, 79, 78, 22, 918 and 611. |
| [YARA-X](https://virustotal.github.io/yara-x/docs/api/python/) | Native in-process scan against [four original marker rules](../bench/ecosystem/markers.yar). | Training marker, private key header, macro project indicator and PE header. No unpacking or execution. File type alone does not establish maliciousness. |
| [Velociraptor](https://docs.velociraptor.app/docs/artifacts/) | Import file collection rows with `SHA256`, `Hashes.SHA256` or `Hash.SHA256`. | Link a digest to a static report or local file in the same focused transaction. No endpoint control. |
| [osquery](https://osquery.readthedocs.io/en/stable/deployment/logging/) | Import `action` added, removed or snapshot with `columns.sha256`. | File hash occurrence only. A removal can refer to a historical file. No live query or assertion of current presence. |
| [OpenTelemetry](https://opentelemetry.io/docs/specs/otlp/) | Read OTLP JSON resource spans. Report span and error counts. | Require matching service.name and nonzero trace ID on the linked event, unique nonzero span IDs and numeric status codes. No collector or span body retention. |
| [MITRE ATT&CK](https://attack.mitre.org/) | Display constrained technique identifiers from capability reports or local rules. | Links describe possible techniques. Imported codes are syntax checked. No full STIX database, attribution or guarantee of current taxonomy membership. |
| [Open Policy Agent](https://www.openpolicyagent.org/docs/management-decision-logs) | Count supplied Boolean policy decisions and denials. | Require unique decision_id, exact input.service and input.transaction. A supplied denial can suggest review alongside a recorded action. It never becomes a signed authority. |

## Evidence contract

Use `POST /api/pipeline` with the original [job](pipeline.md) and an optional `artifacts` list. `GET /api/tool-demo` returns the [seven synthetic envelopes](../bench/ecosystem/replay.json). The CLI uses the same validator. Each entry targets one event in the focused case.

```json
{
  "event": "E-104",
  "tool": "webcheck",
  "version": "unknown",
  "content": "{\"content-type\":\"application/json\"}"
}
```

- Choose `capa`, `yara`, `webcheck`, `trufflehog`, `osquery`, `velociraptor`, `otlp`, `opa`, `zeek` or `suricata`. Supply UTF-8 JSON text for a single object. Multirow adapters also accept arrays and JSON Lines. YARA-X accepts Base64 of a local file. The UI encodes that file and calculates SHA-256. An API client can supply the optional lowercase `sha256`. Version declarations are optional and unverified. The local scanner records its installed version.
- One job permits 16 attachments and a 4 MiB cumulative decoded budget, including attempted inputs. Most row adapters accept up to 2,048 rows per file. The entire serialized job must fit 15 MiB. Invalid envelopes and links outside the focus fail validation. The agent can withhold a decision before optional parsing. Malformed reports, digest mismatches and parser failures are excluded individually. Repeated bytes with the same tool and event count once. Rebinding those bytes is rejected. Equivalent files with different serialization can evade byte-level deduplication. Counts never become independent votes.
- `POST /api/har` takes up to 5 MiB of JSON, up to 2,048 entries. It returns a source digest and normalized JSON Lines. The investigation snapshot digest covers the normalized bytes. Hostnames, method, timestamps, response status and numeric shape remain. Paths are replaced by a slash. Credentials in URL userinfo are rejected. Headers, cookies, bodies, fragments and raw queries are omitted. Operator approval is still needed for sensitive hostnames. HAR files may contain private data even if the summary does not.
- `POST /api/pipeline/live` accepts the same job. Read newline-delimited JSON messages for phase start, completed stage and terminal result or error. A successful HTTP connection alone does not establish success. Processing shares two investigation slots with regular jobs. Stage timings vary by machine, cache state and concurrent workload. Closing the tab can leave an already submitted job running.
- A non-informational match can add an investigation task and raise review priority. The verifier checks signed sources separately. A withheld case produces no draft. Unsupported detection is reported explicitly. Raw attachment bytes remain in browser memory while selected and are sent to the local API for processing. They are omitted from results and the optional journal. Receipts include tool-result digests, rule IDs, case identifiers and stage counts. Hashes and pseudonyms are linkable. Treat exports as sensitive. Browser print headers and footers are outside application control.

## Validation and limits

- 430 Python tests passed, including 25 new tests in [test_ecosystem.py](../tests/test_ecosystem.py). They exercise scope, invalid inputs, size limits, optional engine failure, marker controls, deduplication, redaction, fixture replay, stream ordering and withholding. Field controls test the fixed rule selectors. They do not measure operational precision or recall.
- 21 browser suites passed. The [new Chromium walkthrough](../lab/ecosystem_smoke.py) covers widths 390, 768, 1024, 1280 and 1400, local file selection, HAR conversion, recipe steps, comparison, streaming, manifest and finding downloads, print isolation and PDF generation.
- [140 transactions in 12 existing collections](pipeline-022-results.json) preserved the verifier's outcomes and supporting event IDs. The 71 deliberately limited multi-source cases withheld their conclusions. The suite also covers all 20 earlier stages across multiple jobs. These are regression controls. They do not demonstrate cold-start generalization.
- [Public compatibility fixtures](ecosystem-results.json) cover three upstream HAR files, eight transactions and eleven normalized events, plus one OTLP trace linked to a synthetic matching event. All nine outcomes were inconclusive. These tests use pinned upstream file bytes. The other adapters use synthetic schema fixtures. No external security suite or hosted project was operated.
- Tested on this Windows workstation with Python 3.12 and Chromium. Other platforms need compatible YARA-X wheels and browser checks. The native scanner runs in process. Process isolation for higher-risk artifacts, clean installation, memory profiling and multiple real producer versions remain release work. Keep the service on loopback for one trusted user. External services and endpoint products can remain on their original platforms.

### Reproduce

Run from the project root after setup. Start Studio separately on port 8731 before the browser check. Use a Chromium installation available to the Python environment running Playwright. The final command takes a local directory with the four filenames in the [fixture manifest](ecosystem-results.json), downloaded as unmodified raw bytes. It checks the digests before parsing and performs no downloads.

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m lab.pipeline_bench
python -m lab.ecosystem_smoke
.venv\Scripts\python -m lab.ecosystem_bench .hellix
```

## Source inventory

The following GitHub snapshots record the research references. The date is the commit date in UTC. None was marked archived at review. The license column identifies upstream notices or metadata for follow-up before distribution. The locked runtime versions above are separate from upstream repository heads.

| Repository snapshot | Revision | Date | Upstream notice |
|---|---|---|---|
| [vulhub/vulhub](https://github.com/vulhub/vulhub/tree/654512ffbc5d1ada93edcde45a3348986b98618f) | `654512ffbc` | 2026-12-23 | MIT |
| [mandiant/capa](https://github.com/mandiant/capa/tree/0bbdb9010cc60d8d797cfaef4b997660a69f6a91) | `0bbdb9010c` | 2026-12-25 | Apache-2.0 |
| [gchq/CyberChef](https://github.com/gchq/CyberChef/tree/f35acd51000e21f23c1381c4063173f241045a01) | `f35acd5100` | 2026-12-19 | Apache-2.0 |
| [mitmproxy/mitmproxy](https://github.com/mitmproxy/mitmproxy/tree/4422de24fe8bc6e1729144975a002656f1a02134) | `4422de24fe` | 2026-12-28 | MIT |
| [trufflesecurity/trufflehog](https://github.com/trufflesecurity/trufflehog/tree/de08ba546b29b41af0a67d8eb5e2e85f60182a3c) | `de08ba546b` | 2026-12-24 | AGPL-3.0 |
| [swisskyrepo/PayloadsAllTheThings](https://github.com/swisskyrepo/PayloadsAllTheThings/tree/22a2a5f0a3016efd5ecf83d77512d5db2d01ce0a) | `22a2a5f0a3` | 2026-12-18 | MIT |
| [lissy93/web-check](https://github.com/lissy93/web-check/tree/60829181d6c8e06eb85ebc39e487d307a0dad59e) | `60829181d6` | 2026-12-28 | MIT |
| [SigmaHQ/sigma](https://github.com/SigmaHQ/sigma/tree/7e5653f48a85fd2e12f79f2ead7451776e49dce0) | `7e5653f48a` | 2026-12-22 | [Sigma rules DRL 1.1](https://github.com/SigmaHQ/sigma/blob/7e5653f48a85fd2e12f79f2ead7451776e49dce0/LICENSE) |
| [Syslifters/sysreptor](https://github.com/Syslifters/sysreptor/tree/cbedf4113b8c17c86170e7df85269ac3c15b7a82) | `cbedf4113b` | 2026-12-23 | [SysReptor Community 1.1](https://github.com/Syslifters/sysreptor/blob/cbedf4113b8c17c86170e7df85269ac3c15b7a82/LICENSE) |
| [ThePorgs/Exegol](https://github.com/ThePorgs/Exegol/tree/a65effecf833c171b10d147ccf48a530b97f5fad) | `a65effecf8` | 2026-10-17 | [Exegol Software License](https://github.com/ThePorgs/Exegol/blob/a65effecf833c171b10d147ccf48a530b97f5fad/LICENSE.md) |
| [SigmaHQ/pySigma](https://github.com/SigmaHQ/pySigma/tree/a68231f4a7cd7b69f7c064b994acb406f9b35ed5) | `a68231f4a7` | 2026-12-28 | LGPL-2.1 |
| [zeek/zeek](https://github.com/zeek/zeek/tree/13366d62d5eff903623ccc9bd00491f438098b85) | `13366d62d5` | 2026-12-19 | [Zeek COPYING](https://github.com/zeek/zeek/blob/13366d62d5eff903623ccc9bd00491f438098b85/COPYING) |
| [OISF/suricata](https://github.com/OISF/suricata/tree/1699232e2e7565f30823dbc2964ce0639dc382a1) | `1699232e2e` | 2026-12-18 | GPL-2.0 |
| [VirusTotal/yara-x](https://github.com/VirusTotal/yara-x/tree/4d30e6e62eae0f9a6892e8d2fdb3bdb5f49080cf) | `4d30e6e62e` | 2026-12-21 | BSD-3-Clause |
| [Velocidex/velociraptor](https://github.com/Velocidex/velociraptor/tree/7f4b58345440a8c1bc7f126e3f453169073cb3c0) | `7f4b583454` | 2026-12-28 | [AGPL-3.0](https://github.com/Velocidex/velociraptor/blob/7f4b58345440a8c1bc7f126e3f453169073cb3c0/LICENSE) |
| [osquery/osquery](https://github.com/osquery/osquery/tree/507aea48a2e0f9e9c483fa5e7ce5b082e4942746) | `507aea48a2` | 2026-12-24 | [Apache-2.0 or GPL-2.0-only](https://github.com/osquery/osquery/blob/507aea48a2e0f9e9c483fa5e7ce5b082e4942746/LICENSE) |
| [open-telemetry/opentelemetry-proto](https://github.com/open-telemetry/opentelemetry-proto/tree/0373fe874d44dc914aff4d7e9bc1e064d4a10a50) | `0373fe874d` | 2026-12-15 | Apache-2.0 |
| [mitre-attack/attack-stix-data](https://github.com/mitre-attack/attack-stix-data/tree/1a83e72713353005cd271abcf6a7ff18dae2e80f) | `1a83e72713` | 2026-12-23 | [MITRE ATT&CK terms](https://github.com/mitre-attack/attack-stix-data/blob/1a83e72713353005cd271abcf6a7ff18dae2e80f/LICENSE.txt) |
| [open-policy-agent/opa](https://github.com/open-policy-agent/opa/tree/229de47370d1f7b118a06d6cf7108cccdaef9edf) | `229de47370` | 2026-12-23 | Apache-2.0 |
