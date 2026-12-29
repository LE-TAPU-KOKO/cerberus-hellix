# 0.20 | Post-score sensitivity plan

After scoring the original fixed split, the random pilot found a positive in only 7% of 16-label stress runs. We also saw very high top-20 hits despite near-prevalence average precision. Truncating each class at a different point in the hash order leaves attacks disproportionately early in two stress samples. A constant model can benefit from this when ties preserve row order.

Preserve the original measures. Also compute expected hits, false suggestions, recall and family recall when the final tied block is uniformly permuted, by fractional inclusion at the boundary. Apply this to every method. Selection, budgets, datasets, scores and gate remain fixed.

Check the primary task on ten additional deterministic half splits per site with five fresh label paths per split. Compare all five methods at 16 labels with tie-adjusted results and report the individual splits. Permute the rows independently of class before each split. Keep the populations unchanged. These are repeated measurements of five collections, not additional environments. No tuning on any result.
