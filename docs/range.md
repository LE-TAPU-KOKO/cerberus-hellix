# Hellix Range 0.24

[Open Range](http://127.0.0.1:8731/?v=0.24#range) · [Start the guided tour](http://127.0.0.1:8731/?v=0.24#range/bank/tour) · [First-time setup](../INSTALLATION.md#hellix-range) · [Roadmap](plans/2026-12-27-cerberus-hellix.md)

On a prepared Windows machine, double-click [Range.cmd](../Range.cmd). Keep the workstation console open. In Protect or Studio, choose **Range**. If live monitoring is active, finish or discard it in Protect first. Use the default offline assistant for the demonstration.

Range provides six fictional apps with 26 variations. The apps replay signed observations. The verifier, file scanner, investigation pipeline and learning exercise run locally. No money moves, no real sign-in occurs and no file is executed. The simulation does not collect device traffic. The workstation needs a running local server even when disconnected from the internet.

![Six simulation environments in Range](range-preview.png)

## A short demonstration

1. Choose **Start guided tour**. Leave Nova Bank on **Changed payee · Service continues** and invite the evaluator to choose ₹1,000 or ₹10,000. Select **Start simulation → Confirm transfer**.
2. Use **Pause**, **Step** and **Show all** to tell the story. Expand a row to inspect the signer and actor. The policy denied the changed payee, yet the application accepted the transfer. The web page reports success. Ask which record proves that money moved.
3. Predict a finding if desired. Choose **Stop & investigate**. Hellix checks the signed denial, the matching application action and the independent ledger entry. The result is **Impact confirmed** for this fictional transaction.
4. Invite the evaluator to select **Withhold** on the last **Audit** row. The pipeline now reports **Attempted**. The alert is still present. The independent record of the debit is gone. Restore all records. Withhold **Application** on its own for **Impact suspected**. Restore the evidence again.
5. Choose **Open in Protect → What happened?** and open a cited event. **Back to Range** reopens the comparison. **Inspect in Studio** reruns the selected investigation. **Research lab** opens the matching research view. Use **Export session** in Protect to save the evidence and report.
6. Select **Next** to continue the tour. **Replay variation** keeps the chosen settings and starts a fresh attempt. **Reset** returns to the default variation. **Discard simulation** abandons an unfinished run. Reopening a saved run does not create another session.

A useful closing line is “We saw the same request twice. When we removed the independent ledger record, the system stopped claiming that it could prove the debit.”

![Changing the verdict by withholding the ledger entry](range-challenge.png)

## What to try in each app

| Environment | Choices | Question for the presenter |
| --- | --- | --- |
| [Nova Bank](http://127.0.0.1:8731/#range/bank) | 4 transfer paths, each with two amounts | How does a policy denial differ from an effective block? Compare an approved payee, a stopped transfer, a completed unauthorized debit and contradictory records. |
| [Orbit Market](http://127.0.0.1:8731/#range/shop) | 4 checkout paths | Can a successful web response prove order creation? Compare browsing, skipped review, gateway intervention and a receipt with missing order records. |
| [Parcel](http://127.0.0.1:8731/#range/files) | 4 file and inventory combinations | Do a training marker and matching file fingerprint prove execution? Compare the plain note and the matching, mismatched and unavailable inventories. YARA-X scans harmless text. Capability and endpoint reports are fixtures. |
| [Keyline](http://127.0.0.1:8731/#range/access) | 5 first sign-ins | Who was granted access? Compare direct and team grants, recent recovery, incomplete history and revocation. Open the identity path and enrollment dates. |
| [Atlas Finance](http://127.0.0.1:8731/#range/office) | 8 payment approvals | Can genuine approvals still be misleading? Check independent confirmation, supplier denial, missing callback, changed scope, shared records, common ownership, reciprocal approvals and dependent sources. |
| [Relay Lab](http://127.0.0.1:8731/#range/lab) | 2 rounds in 1 learning exercise | Which four flows should the model ask about next? Label eight examples from a synthetic population of 512. Use the fictional threshold in the guide, then repeat with different labels. Inspect the separate audit. |

Protect displays the lesson finding and the attack outcome separately. For example, **File linked** means the file fingerprint agrees across evidence sources. The attack outcome can still be **Inconclusive**. The learning score measures the presenter's labels. Even with 8 correct labels, the reference run held out 256 flows, audited 8 candidates and released 0 for review. This is a teaching exercise with deliberately separable examples. It cannot establish performance on unfamiliar real networks.

## How it works

- [Range](../hellix/training_range.py) maps actions to a fixed local catalogue. Preview verifies observations against the demo registry. Playback reveals those observations in order, with reduced-motion support. The progress display after **Stop & investigate** comes from actual pipeline events.
- [Signed records](../bench/range.jsonl) and [public collector pins](../bench/range-collectors.json) cover the new examples. The [fixture generator](../lab/range_fixtures.py) uses disposable keys and refuses to overwrite existing material. Identity and payment exercises reuse the earlier signed research cases. A payment's preceding session records stay available to the verifier for continuity checks.
- Only records from the selected transaction can be withheld. At least one must remain. Linked attachments leave with their event. Every comparison is a separate frozen investigation. Protect, the offline assistant and Studio share its evidence. Research views covering external populations are separate studies.
- Completed runs include the simulated records, findings and any exercise attachments or submitted labels in local unencrypted SQLite. The newest 25 Range exercises and 25 other Protect sessions have separate limits. **History** lets you delete a saved run. Reset does not delete completed runs or exported files. A deleted or expired link requires a fresh run.
- Range uses the offline planner. The wider workstation supports optional providers. Leave them offline for a disconnected walkthrough. This is a single-user loopback application. Do not expose it to a network.

## Reproduce the checks

From the repository root after setup, run the following in PowerShell.

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m lab.pipeline_bench
npm --prefix studio run build
```

Start a disposable workstation in a separate terminal. Keep the browser tests separate from your usual history.

```powershell
.venv\Scripts\python -c "from hellix import workspace; import uvicorn; workspace.DB=workspace.DB.with_name('protect-smoke.sqlite3'); uvicorn.run('hellix.api:app',host='127.0.0.1',port=8732,access_log=False)"
```

With Playwright and Chromium installed in the test Python environment, run these checks sequentially.

```powershell
python -m lab.range_smoke
python -m lab.protect_smoke
```

The [Range browser test](../lab/range_smoke.py) blocks requests outside loopback and follows every variation through Protect, the assistant and Studio. It checks replay, record removal, restoration, exports, research links and layouts from 320 to 1360 pixels. The [backend tests](../tests/test_range.py) cover sample integrity, isolation from capture, scoring and replay equivalence. The [pipeline regression](pipeline-024-results.json) matched the existing verifier on 140 transactions across 12 collections. With a one-read budget, 71 conclusions were withheld. These checks establish compatibility on the recorded examples.

The 0.25 release gate still includes a clean-machine install, an independent beginner rehearsal, presentation materials and a clear account of each contributor's work.
