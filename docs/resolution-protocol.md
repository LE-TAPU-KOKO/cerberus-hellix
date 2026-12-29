# 0.18 | Protocol before outcome scoring

The question is whether a second evidence channel can safely recover decisions when the usual three sources are unreliable. Preserve 0.17 and a defer-everything control. Compare paired outcomes, wrong support, false review, coverage and reads. Do not treat a refusal to decide as a correct classification. No enforcement.

## Fixed calibration rule

For the two new reports require matching direction. Use the weaker of their two confidence scores. Try thresholds 50, 70, 85 and 95 in each direction. Choose the broadest qualifying threshold separately for support and review. Use one-sided exact binomial upper limits with 0.05 divided over the eight checks. Add one possible mislabel to observed errors before calculating bounds. Require upper limits of 0.05 for support and 0.15 for review. Insufficient data disables that direction. Calibration describes the observed population under stable sampling. It cannot make a corrupted source honest or guarantee future risk after a shift.

## Signed replay

Reuse the 256 signed test conditions in their 0.17 order and delayed feedback schedule. Provide 512 distinct simulated prior audits for the new service and two separately signed graph reports per case. Require exact graph agreement and a matching service, roster, version, authorization, scope, time and key. Preserve the earlier archive, business, receipt and coordination gates on support. Vary the original sources as before and test one and both new sources reversing, selectively missing, and a change after calibration. Generate noisy reports before the policy sees them, never pass the current outcome as a decision feature. Include identical read budgets and report the extra trust assumptions and calibration volume.

## Independent mail replay

Source data from Zenodo 8339691. Freeze classifiers on Enron and TREC 2006. Hold out Ling, SpamAssassin and CEAS 2008, previously unused here. All collections have a common curator. They may contain related messages. Do not fetch links or use senders, filenames, recipient identities, source-specific metadata or publisher URL flags. Normalize a body to lowercase alphanumeric tokens, collapse digit runs and links, skip very short records. Keep one per normalized leading 180 characters, excluding overlaps with all earlier corpora in the order Enron, TREC, Ling, SpamAssassin, CEAS. Preserve the first occurrence. Hash-order remaining records. Train three primary linear classifiers on disjoint Enron slices and two reserve linear classifiers on separate Enron and TREC subsets. Compare original signals and a two-source reversal on identical cases.

Hold out the first 1,000 messages per training source for a pooled calibration reference. For each external corpus reserve the first 40% capped at 2,048 as possible local history. Score on up to 10,000 subsequent messages. Keep calibration and evaluation disjoint. Report uncalibrated reserve agreement, pooled calibration with zero local labels, local calibration, a 64-label sensitivity run, 0.17 with no feedback and 0.17 with delayed feedback. Measure what happens if one or both reserve classifiers reverse after calibration. Report the causal order as a simulated sequence. The email labels test unsolicited or malicious mail classification. These are proxies for evidence fusion, not field payment outcomes. Retain aggregate results only in the repository.


## Amendment after the first external replay

TREC 2006 had 63 incomplete rows, excluded before training. The first external results exposed severe errors when the reserve pair reversed after calibration. Keep the frozen outcomes and add a separately reported sequential check on every fourth assignment, revealed four cases later. Freeze each direction after a weighted likelihood ratio crosses 40, using alternatives between the policy limit and one. Compare the original and reversed reserve scenarios. This is an exploratory stress response on already used targets. If neither direction qualifies, the implementation skips reads. This corrects the initial simulator's unnecessary charge of two reads for a wholly disabled panel.


## Cross-channel holdout after adding the monitor

Freeze the entire pipeline. Use UCI 380 YouTube Spam Collection as a new source with a separate curator. Pool the five files as one platform, reading only content and binary spam label. Use identical normalization, leading-key deduplication across all mail corpora and the platform, hash ordering and a disjoint 40% local history. Report the outcome even if no direction qualifies. No adaptation to video, author or date.

## Review-only follow-up after seeing the four test sets

The full reserve route raised the total number of missed spam messages compared to 0.17. Freeze a separate review-only follow-up. Run the unchanged sparse balanced policy first. Only if it defers and at least two of three reads remain, consult the monitored pair if review qualifies. Allow a matching conflict to move to review. Never add support. Keep the same exogenous audit process, including independently audited cases whose reports would be skipped. Count all reads on both paths. Measure incremental false reviews, true reviews, missed spam, deferrals, modeled loss and reserve reversals. This subset can have a different error distribution from the calibration set.

Reuse the four scored sets for exploratory comparisons. Add TREC 2007 as a prospective check under the same 40% capped split and 10,000 case limit after deduplication against all six prior collections. It shares a benchmark family with one training source and a curator with the other mail collections. Classify this as temporal transfer within a family. Keep YouTube as the distinct channel test. Freeze all thresholds and report negative results.
