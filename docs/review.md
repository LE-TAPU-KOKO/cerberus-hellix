# Hellix Review I

[Current package guide](../review/Final/START%20HERE.txt) | [Portal film](../review/Final/Hellix-IDS.mp4) | [ML film](../review/Final/Hellix-ML.mp4) | [Updated report](../review/Final/Hellix-Review-I-ML.pdf) | [PowerPoint](../review/Final/Hellix-IDS.pptx) | [Verification](../review/Final/Verification.txt)

Download **Hellix-Review-Kit.zip** from [the private Windows release](https://github.com/LE-TAPU-KOKO/cerberus-hellix/releases/tag/v0.25-review.1) and extract it to a fresh writable folder. Open **START HERE.txt**. The second film shows an offline research harness on archived paths. The portable app includes trained inference models. The original training archives and separate filming environment stay on the research machine.

Use the fresh portable kit. **Protect.cmd** opens the overview. The **Intrusion detection lab** records the local portal's own access decisions. Open a timetable, try the grade editor twice, then request exam papers and student records within one minute. The third distinct refusal raises IDS-01. The portal refuses access and the investigation reports Attempted. The separate device monitor cannot identify these pages from encrypted packet counts.

The earlier printed report uses the optional Nova Bank example in Range. See [report notes](../review/Final/Printed-Report-Notes.pdf). Keep personal history private and stop monitoring before closing the console.

## Assistant and privacy

The default assistant and the one in the recording work offline. For an optional hosted question classifier, open **Settings → Connect OpenRouter** on the standard loopback port 8731. The login requests a one-day key capped at $0.01. The app requests only [GLM 5.3 Free](https://openrouter.ai/z-ai/glm-5.3:free) with both input and output prices capped at zero. GLM requires reasoning to remain enabled. The local service uses low effort and validates a single allowed topic. The question and list of topics leave the device. Omit personal or confidential text. Case facts, citations, the verdict and verification logic remain local.

A connection means credentials are present. Check the label on each answer to see which route ran. On a timeout, malformed response or rate limit, the local classifier takes over. During review testing the provider returned HTTP 429 after login. Keep the classroom exercise offline. **Forget connection** clears the in-memory login. Revoke the key in OpenRouter for immediate invalidation. A separately supplied OPENROUTER_API_KEY environment variable must be removed separately. No account travels with the installer.

## Windows installation and maintenance

The portable app includes Python 3.12 x64, locked runtime dependencies, compiled Studio, signed training fixtures and four advisory model groups. A recent browser is required. The Microsoft Visual C++ x64 runtime may be needed on a clean machine. Npcap is optional and installed separately. TCP sampling observes a narrower source. A quiet session cannot certify that a computer is safe.

- Compare the hash of the ZIP against the separately retained **dist/SHA256.txt** before extraction. In PowerShell use `Get-FileHash .\Hellix-Review-Kit.zip -Algorithm SHA256`. Checksums detect changes but cannot authenticate an untrusted publisher.
- **Install.cmd** checks files and copies to `%LOCALAPPDATA%\Hellix\0.25`. Use **Range.cmd** there. It refuses an existing destination. Keep one instance open at a time. Avoid public interfaces and shared machines.
- To back up, stop recording and exit, then copy the private installed folder to protected storage. Restore to a fresh folder. Keep previous versions separate for rollback. Uninstall by removing only the closed copy after retaining any needed history. No registry entries or services are installed.
- **components.json** inventories dependencies. Model cards and manifests live in the packaged .hellix/models directory. No training datasets are shipped. This lab distribution is unsigned. Review third-party and training-data rights, narration terms and contributions before redistribution.

## Rebuilding and checking the release

Use Windows x64 with Python 3.12, uv, Node and the Studio dependencies installed. See [development setup](../INSTALLATION.md#development-setup). Prepare the four local model groups specified in [the builder](../lab/prepare_windows.py). Preserve any previous staging directory separately. The builder expects a fresh .hellix/Hellix-0.25 directory name. The report source uses Windows fonts, ReportLab and PyMuPDF. The kit uses the presentation materials under review/Final and the unchanged reference report.

```powershell
python -m lab.prepare_windows
python -m lab.review_kit
```

[The kit builder](../lab/review_kit.py) checks the manifest and archive contents, compares the presentation files with their originals and writes both ZIPs and SHA256.txt to dist. Use the original clean release ZIP for handoff.

The 0.25 run passed 517 automated tests. The [pipeline comparison](pipeline-025-results.json) exercised 140 reference cases and withheld a decision under a reduced read budget in 71 cases. These figures measure reproducibility under the supplied policy. They do not establish real-world detection accuracy. The browser checks exercise six rooms, 26 variations, evidence removal, citations, history, exports and Studio. Run `python -m lab.range_smoke` and `python -m lab.protect_smoke` against an isolated workstation on port 8732 with Playwright Chromium. Only use the optional `--live` flag for Protect on an authorized device.

The installer was exercised in a new per-user directory on the development laptop. Rehearse separately on the actual presentation laptop with its display, speakers, Windows policy and local runtime.

