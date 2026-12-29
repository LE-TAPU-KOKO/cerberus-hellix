# Transfer across HTTP environments

**Decision for preview 0.3** • Keep all six candidates offline. None meets the proposed operating point of 80% recall and 1% false positives on both external benchmarks. The independent test measures request labels. Impact still requires signed cross-source evidence. These are separately collected public benchmarks with different labeling processes. We have no evidence that their underlying payload generators are independent of every SIH training example.

[Protocol recorded before scoring](transfer-protocol.md) · [Frozen experiment](transfer-results.json) · [Exploratory follow-up](invariants.json) · [Family breakdown](transfer-slices.json)

## Why change the evaluation

[Generalizing Across Networks](https://arxiv.org/abs/2612.17143) examines changes in network measurement and transfer. [Cross-Domain Generalization Failure](https://arxiv.org/abs/2607.00553) examines the failure of models trained in one environment to transfer to another. These 2026 preprints concern different tasks. The design choice here was to standardize the input representation and hold entire collections outside model fitting. [UQ's NetFlow collections](https://staff.itee.uq.edu.au/marius/NIDS_datasets/) belong in a separate experiment with flow features. The [HTTP parameter archive](https://github.com/Morzeux/HttpParamsDataset) reuses CSIC material, making it unsuitable as a fresh external site here.

## Data contract

The SIH exports share lineage. Both count as development data, along with the [CSIC 2010 e-commerce benchmark](https://github.com/msudol/Web-Application-Attack-Datasets/tree/424c6e1c1951570473d9d6c0227eaaac6fdd6d02/OriginalDataSets/csic_2010). CSIC anomalies include malformed requests. [ECML/PKDD 2007](https://fileadmin.cs.lth.se/ai/Proceedings/ECML-PKDD%202007/DC/workshop_print.pdf#page=55) supplies a sanitized challenge corpus. We pool its training and test parts as one external site using the [pinned archive](https://github.com/msudol/Web-Application-Attack-Datasets/tree/424c6e1c1951570473d9d6c0227eaaac6fdd6d02/OriginalDataSets). [ModSec-WP](https://zenodo.org/records/21872151) supplies labeled WordPress testbed transactions. Use only request_line_url and label from its spreadsheet. Neither the WAF's action nor its messages enter the learner.

| Source | Eligible rows | Normalized targets | Unusable | Seen in development | Positives identical to a benign target |
| --- | ---: | ---: | ---: | ---: | ---: |
| SIH-1 | 83,798 | 25,716 | 34,102 | — | 10,304 |
| SIH-2 | 44,867 | 40,830 | 1,175 | — | 4,037 |
| CSIC | 96,851 | 17,569 | 214 | — | 9,977 |
| ECML | 49,730 | 48,719 | 386 | 0 | 0 |
| WordPress | 108,422 | 16,277 | 0 | 461 | 8,645 |

Only recognized request targets with a slash path and at most 8,192 input characters are used. A substantial share of SIH-1 lacks usable targets. Rejection can bias estimates. All valid request methods share one path/query representation. Methods, bodies, host, traffic origin, request time, headers, identities and collector fields are excluded. Normalize by percent decoding, replacing plus with space before decoding, Unicode NFKC and case folding for grouping. The first eight bytes of the group SHA-256 modulo five select calibration groups across every source. This split removes exact normalized overlap across roles. It cannot eliminate shared templates or toolkit lineage. Identical-target ambiguity above uses literal path and query after host and fragment removal.

## Frozen and exploratory results

Percentages use eligible requests with original multiplicity. The first four rows were specified before external scoring. The final two reuse the same sites after the first results were known. Treat them as diagnostic evidence only.

| Detector | ECML recall | ECML false positives | WordPress recall | WordPress false positives |
| --- | ---: | ---: | ---: | ---: |
| SIH-1 structural tree | 98.30% | 98.60% | 91.60% | 96.06% |
| Pooled structural tree | 93.05% | 91.62% | 90.91% | 93.19% |
| Pooled syntax logistic | 12.12% | 1.91% | 37.09% | 20.72% |
| Minimum pooled score | 89.95% | 84.57% | 90.86% | 92.88% |
| Shared fragments | 53.72% | 11.46% | 86.99% | 13.20% |
| All fragments | 47.16% | 3.24% | 87.44% | 21.63% |

The two LightGBM models use 12 structural counts. Pooled training equalizes total weight per source and class. The logistic classifier hashes character sequences of length 2–5 after abstracting letters, digits and whitespace. The minimum score requires agreement. Each uses the highest contributing site's benign 99th percentile with a 0.5 floor. Ties at the threshold count as alerts. The paired 500-resample bootstrap groups by normalized target. Agreement's F1 difference against the single tree spans +0.0020 to +0.0087 on ECML and −0.0043 to −0.0006 on WordPress. These intervals represent target sampling within each benchmark. Two sites cannot estimate variation across future sites.

The follow-up hashes sequences within path segments and query values, omitting parameter names. It forms a smoothed positive-to-negative frequency ratio per development source using one vote per literal target and label. Features need four distinct positive targets. Shared scoring takes the smaller of CSIC log lift and the larger SIH log lift. Union scoring takes the maximum over all sources. The sum of positive excess above two log units is compressed with log1p. Only 727 shared bins and 24,739 union bins contribute. Hash collisions remain possible. These scores use the next float above the maximum benign 99th percentile to exclude ties. They are ranking scores, not probabilities.

### Calibration and failure modes

The secondary comparison reserves a fifth of normalized target groups at each external site. Only benign rows in those groups select the local threshold. Both columns below score the same remaining requests. No weights change.

| Shared fragments | Frozen recall / false positives | Local threshold recall / false positives |
| --- | ---: | ---: |
| ECML | 53.68% / 11.45% | 33.09% / 0.76% |
| WordPress | 85.69% / 19.42% | 61.55% / 3.77% |

WordPress has only 1,054 distinct normalized benign targets. Its most common ones have disproportionate influence. At the frozen shared threshold, averaging false positives equally across benign targets gives 33.21% instead of the request-weighted 13.20%. The same model flags 99.10% of WordPress SQL injection labels and zero of 7,568 brute-force labels spread across two normalized targets. On ECML the lowest family recall is 18.34% on LDAP injection. Family counts reconcile to the original confusion matrices. Request-level F1 conceals these failures.

The Services view now separately summarizes repeated signed denials when available. It requires time, principal, operation, service and distinct transactions. This heuristic has no labels in these benchmarks. It does not establish attack intent or recover the measured misses. The next experiment needs fresh sites with ordered authentication outcomes, actor scope, human adjudication and a fixed prospective review budget. Keep entire collection periods and sites isolated. Evaluate false positives per service-day, family recall, abstention and time to evidence before deployment.

## Reproduction

Use the locked Python 3.12 research environment. The first command after setup downloads six static files from the pinned archive and Zenodo or verifies local copies. The remaining commands run offline. File hashes, thresholds, exclusions, precision, average precision and raw confusion counts are in the linked reports. No requests in the corpus are executed. Keep source archives and learned artifacts private under .hellix/. Respect source terms before redistribution.

```powershell
uv sync --locked --group research
$old = 'X:\Downloads\111149\backend\data'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '4'
.venv\Scripts\python -m lab.corpora
.venv\Scripts\python -m lab.transfer $old --out .hellix/replica.json
(Get-FileHash .hellix/replica.json).Hash -eq (Get-FileHash docs/transfer-results.json).Hash
.venv\Scripts\python -m lab.invariants $old
.venv\Scripts\python -m lab.slices $old
```

The last two commands regenerate the exploratory JSON reports under docs. Rebuild Studio to update the embedded results. A second local training run reproduced the frozen report byte for byte. Numeric portability to other libraries or processors is untested.
