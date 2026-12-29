# First experiments • 27 December 2026

## Reproducible archive audit

Run from the project root with read-only paths to the original archive.

```powershell
$archive = 'X:\Downloads\111149\backend'
uv run --locked --group research python -m lab.audit "$archive\data\TRAIN_READY_DATASET.csv" "$archive\temp_processing\4ad39f18\4ad39f18_payloads.csv"
uv run --locked --group research python -m lab.baseline "$archive\data\TRAIN_READY_DATASET.csv" "$archive\data\NEW.csv"
```

The audit reconstructed the stratified seed 42 split on raw URL strings. 14,317 of 17,685 test rows had an exact URL seen during training. A training-only single-label lookup covered 13,252 rows and agreed on 13,251. No model was loaded during this audit.

The archived payload extract contained 138,248 rows, 124,333 distinct URLs and 32,471 address/port groups. First-row retention kept 29,043 distinct URLs. The URL count excluded by that operation cannot measure attack recall. Input SHA-256 was 45ff571d6e7d48759432bc05fd70919833b0c11f6d5d391f6ba77f3cfca11342.

A separate local conversion of capturepcap2.pcap with TShark 4.6.2 emitted 5,276 supported observations in 2,648 transaction groups with zero unmatched responses. This is a parser check on one capture. It does not establish complete traffic coverage.

## Character model

[All 15 runs](character-baseline.json) include input digests, software versions, confusion counts and model configuration. This exploratory classifier uses the CSV's binary label. It does not predict verified impact. It was never used to assign Studio verdicts.

We decoded URL escapes up to three times, normalized Unicode, lowercased, removed control characters and limited length to 1,000 characters. We used hashed character 3–5-grams with 131,072 features, SGD logistic loss, a fixed decision boundary and fixed optimizer seed 42. We varied the partition seed from 42 through 46. No parameters were tuned. The scaler-free hashing transform is stateless. Each grouped run reserves 30% of normalized URL groups and tests on half the reserved groups. The other half stays unused. The second-CSV transfer test reuses each row-split classifier after excluding normalized strings already in its training set.

| Evaluation | Test rows | Median F1 | F1 range | Median recall |
| --- | ---: | ---: | ---: | ---: |
| Stratified row splits | 17,685 | .9885 | .9877–.9888 | .9987 |
| Normalized URL groups | 11,053–45,135 | .9314 | .8023–.9997 | .8754 |
| Second SIH CSV, unseen strings | 45,768–45,769 | .9622 | .9540–.9641 | .9999 |

The grouped metric varied considerably. At seed 43 the classifier missed 1,749 positive rows. At seed 45 it missed three. The test prevalence ranged from 34.6% to 84.1% and training sizes varied from 57,434 to 95,022. Raw URL overlap and normalized overlap are different measurements. The second CSV comes from the same project. Treat it as a transfer diagnostic with potentially related templates and tooling.

The comparison cannot isolate the causal effect of repetition. Next, match class counts, measure per-group performance, prevent related templates from crossing partitions, hold out entire capture periods and seek independently labeled sites. Reserve a new test set before tuning. The eight synthetic Studio cases exercise policy behavior only.

## 0.2 • Runtime model experiments

Both candidates remain in shadow mode. Neither can affect an outcome, case order, source trust or automatic response. Studio shows model disagreements and sensitivity to source removal. The archived tables remain available without local weights. Model bundles in .hellix/models are local research artifacts excluded from version control. Load only trusted bundles. The hashes check file identity against a local manifest and cannot authenticate a maliciously replaced manifest.

### Reproduction

Use the original authorized CSV inputs. Training is local to this machine. From the repository root in PowerShell with a separate environment for training, run the following commands.

```powershell
$archive = 'X:\Downloads\111149\backend\data'
$env:UV_PROJECT_ENVIRONMENT = '.venv-training'
uv run --locked --group training python -m lab.train "$archive\TRAIN_READY_DATASET.csv" "$archive\NEW.csv"
uv run --locked --group training python -m lab.train_shape "$archive\TRAIN_READY_DATASET.csv" "$archive\NEW.csv"
```

Use a new terminal for Studio. Training refuses to replace an existing bundle. For independent reproduction add --output .hellix/runs/path-repeat and --output .hellix/runs/shape-repeat to the respective commands. The inference service reads path-v1 and shape-v2 at fixed local locations. Restart it after changing bundles. The manifests capture input digests, evaluation counts and model hashes. Python dependencies are pinned in uv.lock. Hardware and native library differences can affect exact results.

### Byte CNN and LightGBM path ensemble

[Full results](path-benchmark.json) · [Training](../lab/train.py) · [Runtime](../hellix/detection.py)

Origin paths were decoded once, normalized using NFKC and case folding, then limited to 192 UTF-8 bytes. We removed query strings, empty and root paths and conflicting-label paths. This excludes 68,096 of the 117,900 primary rows before collapsing identical paths. The 9,261 remaining unique paths have one vote each. Seed 42 yielded 5,556 fit paths, 1,389 for a logistic stack on two independent model logits, 926 for threshold selection and 1,390 for held-out evaluation. The threshold was the larger of 0.5 and the next score above the 99th percentile of negative validation scores. This targets a small false-positive fraction only on that validation set.

The byte CNN uses an embedding and two one-dimensional convolutions with global max pooling. The tree model uses lexical counts and entropy. ONNX vs PyTorch maximum absolute logit difference was 0.00000477. We compared final runtime scores with the training implementation on all held-out paths.

| Candidate | Held-out F1 | Transfer F1 | Transfer FP / benign |
| --- | ---: | ---: | ---: |
| Byte CNN | .9865 | .2667 | 11 / 16 |
| LightGBM | .9885 | .2222 | 14 / 16 |
| Stacked model | .9885 | .2353 | 13 / 16 |

Only 18 unambiguous novel paths survived transfer filtering. This is too small for a stable performance estimate. The result nevertheless rules out trusting these score thresholds on the second sample. The stack tied LightGBM on held-out F1. Its extra cost needs justification.

### Query structure model and drift

[Full results](shape-benchmark.json) · [Training](../lab/train_shape.py) · [Runtime](../hellix/shape.py)

This follow-up was designed **after** inspecting the transfer failure. Treat both CSVs as development data. Twelve numeric summaries cover dimensions such as path and query lengths, parameter count and character classes. Capture and sensor adapters calculate summaries before discarding the query. The explicit native detail field is user-supplied and must already be redacted. Counts and path text can be sensitive. Targets longer than 8,192 characters and records without a usable query are excluded from this experiment.

We group identical vectors, including conflicting labels, and isolate fit, threshold and evaluation groups. LightGBM training uses square-root frequency weights by vector and label. Scores are evaluated by original row count. This differs from the unique-path experiment. In particular, F1 values across the two studies should not be used to rank models.

| Cohort | Distinct vectors | Rows | False positives | Misses | F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Held out | 1,935 | 5,483 | 11 | 5 | .9971 |
| Second archive, unseen vectors | 26,479 | 40,824 | 26,249 | 0 | .5262 |

Every benign transfer observation exceeded the threshold. This would make the model unusable for alerting. A descriptive drift check compares empirical cumulative proportions at five training quantiles per feature, weighting each distinct vector equally. The largest gap was 1.83 percentage points on held-out data versus 76.39 on transfer data. The exploratory warning threshold is 25 points with at least 50 distinct vectors. It is not a statistical confidence guarantee. Digit counts, longest value and parameter count shifted most. Similar marginal distributions cannot guarantee accurate predictions.

### Integration check and next release gate

On the archived capturepcap2.pcap the app processed 5,276 records across two services and 2,648 transaction groups. It scored 2,508 paths with 554 model disagreements and 1,073 eligible query summaries. Every transaction remained inconclusive on network-only evidence. These are workflow checks without ground truth. A new evaluation needs independently collected and authorized time and site holdouts, including difficult benign examples and externally adjudicated outcomes. Freeze them before tuning. Do not promote either candidate from these archive results.

## External HTTP benchmarks in 0.3

The [cross-environment report](generalization.md) covers a subsequent 158,152 eligible requests from ECML and WordPress, a frozen four-candidate comparison, two exploratory fragment models, threshold recalibration, paired resampling and request-label breakdowns. All six remain offline. The two earlier CSVs now count as development data.
