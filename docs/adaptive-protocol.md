# 0.17 | Local protocol before scoring

Evaluate source trust, false support, false review, deferral and verification cost separately. No upstream changes to authentication or authorization. The inputs are pinned in adaptive-sources.json. Schemas and example rows were examined. The following targets have not been used for policy selection or in preceding Hellix studies.

## Policy

Compare fixed 0.16 two-vote review, unanimous review, always defer, adaptive with no audits and adaptive with delayed audits. Start with separate Beta(3,1) priors for sensitivity and specificity at each source. Use the last 32 audit outcomes per class. Suspend a source when at least two of the last three in either class are wrong, reevaluate on new audit outcomes. Treat the independent audit process as a separate channel that records all three reports irrespective of which were queried. Do not learn from votes or the current outcome.

Use a 1/2 reference prevalence, likelihood ratios with bounded influence, and the full and leave-one-source-out risk range. Require agreement of all available non-suspended reporters, at least two matching conflict reports to request review, three matching clear reports to support. Preserve payment gates. Compare stopping with querying in the finite binary decision tree. Base costs are 40 for wrong support, 8 for false review, 2 for delay and 0.03, 0.05, 0.08 for the three reads. Also evaluate expensive reads (0.9, 1, 1.2) and urgency (delay 5). Charge every attempted read. These are hypothetical relative loss units. Report audit volume separately. Repeat with a delay of four positions and every fourth case audited, plus no feedback and dense delayed feedback. No cost fitting.

## Signed trials

Replay the full 256-case 0.15/0.16 grid in a deterministic SHA-256 permutation. Generate accurate sources, one consistently wrong, two consistently wrong, two switching halfway, two selectively concealing true conflicts, and unanimous false reports. Measure change after feedback. Include misleading independent audits as a separate stress. Preserve all earlier screen checks and exact graph bindings. Record whether an adaptation actually prevents errors or just stops making decisions.

## External replay

1. UCI 327 Phishing Websites, Training Dataset.arff only. Select one row per distinct full predictor vector, drop groups with conflicting targets and count exclusions. Use SSLfinal_State, URL_of_Anchor, Prefix_Suffix as three correlated signals. Flag nonpositive indicators, label -1 as phishing.
2. UCI 967 PhiUSIIL. Take up to 10,000 distinct case-normalized domains in stable hash order, first row per domain, no network access to URLs. Use absence of HTTPS, social links, copyright information as separate weak flags. Label zero is phishing. Both website studies exercise evidence fusion on existing indicators. There is no claim of independent website authorities, temporal ordering, disjoint underlying site populations or state-of-the-art phishing detection.
3. CrowdFlower HITspam reference items and Welinder Bluebirds. For each item select the first three distinct voters by stable hash of worker ID, excluding workers with inconsistent repeated votes on that item. Require reference label and three voters. The same worker retains their own history across items. Results describe two separate human annotation tasks.

Hash-order each stream without using labels. Empty histories per environment. Compare natural reports and a synthetic intervention reversing the first two reports after the midpoint. Scores are prequential with synthetic delays, not real-time deployments. Report mistakes, deferred cases, reads and mean cost. No new financial or security claims from proxy tasks. No raw votes, participant IDs or site names in reports.


## Exploratory addition after examining the first replay

The marginal policy loses most coverage in the 327 replay. Test a separate joint lookup for repeat panels with at least 12 audits of the same answer pattern in the last 256 panel audits. Use one pessimistic additional error, block a decision if either of the last two such adjudications contradicts it, keep the two exact conflicts or three clear requirement and all earlier payment gates. The joint strategy replaces individual suspension with per-pattern rejection. Compare the expected read tree under empirical pattern frequencies with unit smoothing. Fall back to the original marginal strategy until any pattern reaches 12 observations. Report the new policy as exploratory on these streams. No target-specific parameter selection.


## Held-out check for the exploratory change

Use the previously unscored UCI Website Phishing 379 archive. We have seen the schema, sample rows and published class frequencies. Follow the documented class counts of 702 phishing, 548 legitimate and 103 suspicious to verify target polarity independently of scores. Exclude suspicious targets. Collapse exact predictor duplicates and drop contradictory groups as for 327. Use the same SSL and anchor signals plus the form handler in place of the absent prefix field. Flag nonpositive values. Run the frozen policies without any carried history, including the same two-source switch. UCI 379 and 327 can share upstream feeds.

