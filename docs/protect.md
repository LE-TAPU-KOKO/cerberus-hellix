# Hellix Protect 0.23

[Open Protect](http://127.0.0.1:8731/?v=0.23) · [Open Studio](http://127.0.0.1:8731/#studio) · [Setup](../INSTALLATION.md#hellix-protect) · [Roadmap](plans/2026-12-27-cerberus-hellix.md)

![Protect overview before monitoring](protect-preview.png)

## Start here

On this prepared Windows workstation, double-click [Protect.cmd](../Protect.cmd). First-time setup uses [start.ps1](../start.ps1). Protect serves one trusted user on loopback with one server worker. Keep its console open. It has no login or network-facing access controls. Start a session only on a device and network you are authorized to monitor.

### Walkthrough with real activity

1. Check the adapter shown on Overview. Open Settings to change the sensor and automatic stop time. The default is 30 minutes. TCP connection mode works without Npcap where permissions allow.
2. Select **Start protection**. This starts passive local monitoring and saves a session. No commands are issued to remote peers. Use the computer normally. The graph displays observed activity per second. Each row groups a temporary peer label, transport and remote port.
3. Select **Stop & investigate**. Protect releases the sensor and freezes the session. The report shows totals, exclusions, review flags and frequently observed ports. A short or empty session may have little to explain. Use **Discard** to stop and delete a live session instead.
4. Try “How many packets?”, “Why was it flagged?” and “What should I do next?” Select a citation to inspect the underlying record. Choose another row to focus the investigation on that group. The selected result replaces the previous focus for the same frozen data.
5. Select **Open in Studio** for the same evidence, focused transaction and offline pipeline. Studio verifies the snapshot digest and re-runs the checks with the current local configuration. Timing, planner behavior and historical context may differ. The original report remains in Protect. **Full timeline** opens Investigations. **Research lab** opens the experiments.
6. Use **Export session** for private archival JSON or **Print / PDF** for a summary with the selected finding. **SysReptor JSON** emits one draft finding. Disable print headers and footers, then inspect any export before sharing.

### Two-minute presentation without monitoring a device

Choose **Try a demo**. The local service loads the signed refund simulation and seven synthetic reports. The demo never opens an adapter. Explain that a policy denied the refund, the service accepted it and an audit record says the balance changed. Ask “Explain simply” and select E-105. Ask “What if evidence was missing?” and compare the finding without the audit source. Switch to the blocked transaction in the list. The assistant and evidence panel now refer to that selection. Open Studio to see the source trace, tools and pipeline map. This demonstrates the existing evidence engine. The fully interactive simulated applications are planned for 0.24.

## Visibility and trust

| Mode | Observations | Important omissions |
|---|---|---|
| Windows Npcap | Non-promiscuous Ethernet capture on the selected active adapter. Up to 78 bytes per frame are read transiently for IPv4 or IPv6, transport, direction and remote port. Only summary fields and frame lengths are retained. | No retained packet content, DNS names, URL paths, file bodies, application decisions or inspection of encrypted content. Unsupported frame types, fragmented IPv4, IPv6 extension chains, multicast and loopback are skipped. |
| TCP connections | Samples established TCP connections with psutil approximately once per second across adapters. Counts the first observation of existing connections and newly observed connections. | Can miss short connections. No UDP, packet counts, byte counts or driver drop measurement. A remote port does not establish who initiated a connection. |
| Signed demo | 25 sample events in eight transactions, plus seven simulated attachments when the refund is selected. | No live traffic. Demonstration keys and records establish outcomes only in the example. |

The packet sensor starts groups on outbound observations. It associates inbound traffic by matching remote peer, transport and port. Related connections can merge. It captures up to 256 groups. The excluded count covers unmatched incoming traffic and over-cap records. Unsupported frames are outside this count. Driver drops, when available, are reported separately. Adapter addresses are read at the start. Stop and restart if the interface changes.

Review criteria are deliberately limited. TCP ports 21, 23, 80, 110 and 143 can be associated with unencrypted services. The port cannot prove the presence of sensitive or unencrypted content. A separate volume check requires at least eight groups and a size above both 10 MB and the median plus twelve times the larger of the median or median absolute deviation. Updates can legitimately exceed this threshold. No review flag means only that those checks did not trigger. These thresholds have no measured operational detection accuracy.

Native `flow` observations enter the verification pipeline as network evidence. A review raises the relevant queue priority. No synthetic application request, attack alert or signed decision is inferred. Only the selected group receives a focused agent run. Other groups get the snapshot-level decision checks. Web classifiers and file rules require applicable inputs. An inconclusive live result is expected when there is no signed application evidence. Use Studio for approved additional evidence, including [tool reports](ecosystem.md).

## Assistant

The offline assistant classifies English questions using TF-IDF features over words and character trigrams with weighted nearest-neighbor voting. It supports 12 topics and an unsupported-question fallback. It retrieves the selected session's stored decision, citations, rule matches, missing-source comparisons and traffic statistics. Answers use bounded templates. It cannot take actions, browse the internet, run commands or establish a new verdict. Select a session in **AI assistant** for report questions. Chat messages are transient. The offline assistant does not retain a conversation across views.

If configured, **Settings** offers Ollama or cloud routing for the current Protect view. The optional model receives question text and allowed topics. The existing investigation planner receives constrained choices and observation kinds. Online questions may themselves contain sensitive information. Do not enter private identifiers or secrets. A failed provider falls back to local classification. The model cannot supply a verdict. A changed report digest requires reopening the report.

The [28 development prompts](assistant-023-results.json) initially yielded 25 correct topic choices. Filtering common words corrected the three observed failures and produced 28/28 on the same prompts. This is a regression check on examples used for tuning. It provides no estimate of accuracy on unfamiliar questions.

## Storage, recovery and deletion

- Starting monitoring creates a record in `.hellix/workstation.sqlite3` and checkpoints it about every five seconds. Closing the browser leaves the sensor running up to its limit. The overview can rejoin it. After a server interruption Protect marks the last checkpoint partial without automatically restarting capture.
- The default limit is 30 minutes with 5, 15 and 60 minute options. At the limit the sensor stops. The active overview can open the investigation automatically. If you were away, open the session in History and select **Investigate session**.
- Protect retains the 25 most recent sessions including simulations in unencrypted SQLite. Peer labels use a fresh in-memory key per session. Saved fields include adapter name, timestamps, network group summaries, the last minute of counts and selected analysis. Protect does not persist its raw peer addresses, packet payloads or question text. Other Studio imports can contain sensitive data.
- Delete from History or discard during capture. Deletion removes the database record. Backups, independent Studio snapshots and downloads are separate. There is no secure-erasure guarantee.
- Stop or discard before closing the server. Keep the service on one local worker. Multiple processes cannot coordinate ownership of the same sensor or database.

## Verification

On the development Windows machine, 455 Python tests and 22 Chromium walkthroughs passed. Protect covered widths 320, 390, 700, 768, 1024 and 1360. Tests exercised real packet and socket modes, reload, Studio handoff, deletion, the sample, citations, print isolation and exports. Unit tests cover packet decoding, consent, permission denial, retention, recovery, time limits, failures, empty activity and assistant fallback. Optional language model transports used test doubles. No external provider was required.

[Policy regression](pipeline-023-results.json) covers 140 existing transactions. The 71 deliberately underfunded multi-source investigations withheld conclusions. [Public compatibility replay](ecosystem-results.json) covers nine investigations from four public fixtures. These are compatibility checks. Deployment on a clean machine, independent novice testing, provider qualification and independent malicious-traffic evaluation remain open.

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m lab.assistant_bench
.venv\Scripts\python -m lab.pipeline_bench
```

For the browser test, start an isolated local server in a separate terminal from the repository root. Use a Python environment with Playwright and Chromium for the last command. The live option is only for an authorized, active workstation with traffic. Omit it for the simulation-only walkthrough.

```powershell
.venv\Scripts\python -c "from hellix import workspace; import uvicorn; workspace.DB=workspace.DB.with_name('protect-smoke.sqlite3'); uvicorn.run('hellix.api:app',host='127.0.0.1',port=8732,access_log=False)"
```

```powershell
python -m lab.protect_smoke --live
```

