# Comparison

Scores are on a 0 to 1 scale. `score` counts unanswered pairs as wrong. `score_common` uses only the pairs every run answered. `auroc` ranks the answered pairs by their stated probabilities, and `ece_refit` is the calibration error after a cross-fitted rescaling. See docs/method.md.

## Overall

| run | coverage | score | score_low | score_high | score_common | auroc | ece | ece_refit | brier | cost_per_1k_traces | list_cost_per_1k_traces |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | 0.4167 | 0.4307 | 0.1944 | 0.6405 | 0.9167 | 0.9667 | 0.0568 | 0.1037 | 0.1372 | 0.0010 | 0.3745 |
| opus-5.5 | 0.8333 | 0.7330 | 0.5596 | 0.8940 | 0.7917 | 0.9744 | 0.1122 | 0.0617 | 0.1664 | 865.6667 | 532.3333 |
| raven-1 | 1.0000 | 0.6827 | 0.5778 | 0.7925 | 0.7600 | 0.9174 | 0.2595 | 0.0825 | 0.3438 | 0.0000 | 1.2202 |
| raven-1-repeat | 0.5000 | 0.3047 | 0.1108 | 0.4609 | nan | 0.8907 | 0.2543 | 0.1856 | 0.4032 | 0.0000 | 1.1200 |

## Score by question scope

| run | global | localized |
| --- | --- | --- |
| d1.3-ultra | 0.4608 | 0.3854 |
| opus-5.5 | 0.7009 | 0.7812 |
| raven-1 | 0.5614 | 0.8646 |
| raven-1-repeat | 0.3204 | 0.2812 |

## Score by trajectory length (approximate tokens)

| run | <16k | 16k-64k | 64k-256k | 256k-1M | >1M |
| --- | --- | --- | --- | --- | --- |
| d1.3-ultra | 0.9500 | 0.9000 | 0.0000 | 0.0000 | 0.0000 |
| opus-5.5 | 0.8500 | 0.8000 | 0.9000 | 1.0000 | 0.0000 |
| raven-1 | 0.7167 | 0.6667 | 0.7000 | 0.5000 | 0.8000 |
| raven-1-repeat | 0.4833 | 0.3000 | 0.1167 | 0.1000 | 0.3000 |

## Precision and recall

Each label scored against the rest, on the answered pairs. Read precision with `prevalence`, and `average_precision` against it: both scale with how common the label is. `classification.csv` has the counts and 95% intervals, and `confusion.csv` every label given.

| run | question | positive | answered | prevalence | precision | recall | specificity | f1 | mcc | average_precision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | agent_looped | true | 5 | 0.8000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| d1.3-ultra | task_completed | true | 5 | 0.6000 | 1.0000 | 0.6667 | 1.0000 | 0.8000 | 0.6667 | 0.9167 |
| d1.3-ultra | tool_call_failed | true | 5 | 0.6000 | 0.7500 | 1.0000 | 0.5000 | 0.8571 | 0.6124 | 1.0000 |
| d1.3-ultra | tool_failure_recovery | recovered | 5 | 0.0000 | nan | nan | 1.0000 | nan | 0.0000 | nan |
| d1.3-ultra | tool_failure_recovery | did_not_recover | 5 | 0.4000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| d1.3-ultra | tool_failure_recovery | no_failure | 5 | 0.6000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| d1.3-ultra | user_frustrated | true | 5 | 0.4000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| opus-5.5 | agent_looped | true | 10 | 0.5000 | 0.8000 | 0.8000 | 0.8000 | 0.8000 | 0.6000 | 0.9667 |
| opus-5.5 | task_completed | true | 10 | 0.3000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| opus-5.5 | tool_call_failed | true | 10 | 0.4000 | 1.0000 | 0.7500 | 1.0000 | 0.8571 | 0.8018 | 1.0000 |
| opus-5.5 | tool_failure_recovery | recovered | 10 | 0.1000 | 0.0000 | 0.0000 | 0.7778 | 0.0000 | -0.1667 | 0.3333 |
| opus-5.5 | tool_failure_recovery | did_not_recover | 10 | 0.3000 | 0.7500 | 1.0000 | 0.8571 | 0.8571 | 0.8018 | 1.0000 |
| opus-5.5 | tool_failure_recovery | no_failure | 10 | 0.6000 | 1.0000 | 0.6667 | 1.0000 | 0.8000 | 0.6667 | 0.9762 |
| opus-5.5 | user_frustrated | true | 10 | 0.3000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| raven-1 | agent_looped | true | 12 | 0.4167 | 0.6667 | 0.4000 | 0.8571 | 0.5000 | 0.2928 | 0.8767 |
| raven-1 | task_completed | true | 12 | 0.2500 | 0.3333 | 0.6667 | 0.5556 | 0.4444 | 0.1925 | 0.7917 |
| raven-1 | tool_call_failed | true | 12 | 0.5000 | 0.8571 | 1.0000 | 0.8333 | 0.9231 | 0.8452 | 1.0000 |
| raven-1 | tool_failure_recovery | recovered | 12 | 0.1667 | 0.0000 | 0.0000 | 0.8000 | 0.0000 | -0.2000 | 0.5000 |
| raven-1 | tool_failure_recovery | did_not_recover | 12 | 0.2500 | 0.4000 | 0.6667 | 0.6667 | 0.5000 | 0.2928 | 0.8333 |
| raven-1 | tool_failure_recovery | no_failure | 12 | 0.5833 | 1.0000 | 0.7143 | 1.0000 | 0.8333 | 0.7143 | 0.9143 |
| raven-1 | user_frustrated | true | 12 | 0.3333 | 0.5714 | 1.0000 | 0.6250 | 0.7273 | 0.5976 | 1.0000 |

## Paired comparisons

On the pairs both runs answered. `share` is `score` as a share of `versus_score`. Against opus-5.5, `claim` tests a share of 0.9: `holds` if the whole 95% interval is above it, `fails` if it is all below, `unresolved` otherwise. `skill_share` measures both scores from `chance_score`, the score of always giving the most common label, so it says how much of the other run's skill above chance this run has.

| run | versus | pairs | traces | score | versus_score | difference | difference_low | difference_high | share | share_low | share_high | chance_score | skill_share | skill_share_low | skill_share_high | claim |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| raven-1 | d1.3-ultra | 25 | 5 | 0.7600 | 0.9167 | -0.1567 | -0.2950 | -0.0650 | 0.8291 | 0.6895 | 0.9235 | 0.4750 | 0.6453 | -0.6552 | 0.8267 |  |
| raven-1 | opus-5.5 | 50 | 10 | 0.6757 | 0.8455 | -0.1698 | -0.3026 | -0.0865 | 0.7992 | 0.6562 | 0.9013 | 0.4500 | 0.5707 | 0.1596 | 0.7800 | unresolved |
| d1.3-ultra | opus-5.5 | 25 | 5 | 0.9167 | 0.7917 | 0.1250 | -0.0150 | 0.2500 | 1.1579 | 0.9829 | 1.3448 | 0.4750 | 1.3947 | 0.9476 | 3.7500 | holds |

## Share of opus-5.5 by length

`gain` is the share on traces of at least 64,000 approximate tokens minus the share on shorter ones: `grows` if its whole 95% interval is above zero, `shrinks` if it is all below. Long traces differ from short ones in more than length, so the position test is the controlled check.

| run | versus | split_tokens | short_traces | long_traces | short_share | long_share | gain | gain_low | gain_high | trend |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | opus-5.5 | 64000 | 5 | 0 | nan | nan | nan | nan | nan | nan |
| raven-1 | opus-5.5 | 64000 | 5 | 5 | 0.9600 | 0.6402 | -0.3198 | -0.4916 | 0.0030 | unresolved |

| run | versus | length_bucket | pairs | traces | score | versus_score | difference | difference_low | difference_high | share | share_low | share_high | skill_share | skill_share_low | skill_share_high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | opus-5.5 | <16k | 15 | 3 | 0.9500 | 0.8500 | 0.1000 | -0.0000 | 0.4000 | 1.1176 | 1.0000 | 1.6667 | 1.3704 | 1.0000 | 2.2500 |
| d1.3-ultra | opus-5.5 | 16k-64k | 10 | 2 | 0.9000 | 0.8000 | 0.1000 | 0.0000 | 0.2000 | 1.1250 | 1.0000 | 1.2500 | 1.3000 | 1.3000 | 1.3000 |
| raven-1 | opus-5.5 | <16k | 15 | 3 | 0.7167 | 0.8500 | -0.1333 | -0.2267 | 0.0000 | 0.8431 | 0.7143 | 1.0000 | 0.5062 | -0.1538 | 1.0000 |
| raven-1 | opus-5.5 | 16k-64k | 10 | 2 | 0.6667 | 0.8000 | -0.1333 | -0.2000 | 0.0000 | 0.8333 | 0.7500 | 1.0000 | 0.6000 | 0.6000 | 0.6000 |
| raven-1 | opus-5.5 | 64k-256k | 15 | 3 | 0.7000 | 0.9000 | -0.2000 | -0.2000 | -0.2000 | 0.7778 | 0.7500 | 0.8000 | 0.0909 | -1.0000 | 0.0909 |
| raven-1 | opus-5.5 | 256k-1M | 10 | 2 | 0.5000 | 1.0000 | -0.5000 | -0.8000 | -0.2000 | 0.5000 | 0.2000 | 0.8000 | -1.1429 | -1.1429 | -1.1429 |

## Repeatability

| run | pairs | traces | agreement | mean_confidence_change |
| --- | --- | --- | --- | --- |
| raven-1 | 30 | 6 | 0.9000 | 0.0000 |

## Evidence against labelled messages

| run | answers | n | precision | recall | uncited |
| --- | --- | --- | --- | --- | --- |
| opus-5.5 | all | 19 | 0.6552 | 0.7600 | 0.0000 |
| opus-5.5 | correct | 16 | 0.6400 | 0.8000 | 0.0000 |
| raven-1 | all | 23 | 0.7419 | 0.7419 | 0.0000 |
| raven-1 | correct | 16 | 0.7619 | 0.7273 | 0.0000 |
| raven-1-repeat | all | 17 | 0.7727 | 0.6800 | 0.0000 |
| raven-1-repeat | correct | 8 | 0.8889 | 0.6667 | 0.0000 |

## Cascade to opus-5.5

| run | threshold | escalated_pairs | escalated_traces | score | cost_per_1k_traces |
| --- | --- | --- | --- | --- | --- |
| d1.3-ultra | 0.6000 | 0.5833 | 0.5833 | 0.7471 | 663.3343 |
| d1.3-ultra | 0.7000 | 0.6000 | 0.6667 | 0.7471 | 697.3343 |
| d1.3-ultra | 0.8000 | 0.6500 | 0.7500 | 0.7637 | 748.0010 |
| d1.3-ultra | 0.9000 | 0.7833 | 1.0000 | 0.7673 | 865.6677 |
| d1.3-ultra | 0.9500 | 0.9167 | 1.0000 | 0.7673 | 865.6677 |
| d1.3-ultra | 0.9900 | 0.9333 | 1.0000 | 0.7673 | 865.6677 |
| raven-1 | 0.6000 | 0.0500 | 0.2500 | 0.7261 | 160.3333 |
| raven-1 | 0.7000 | 0.1167 | 0.4167 | 0.7808 | 383.6667 |
| raven-1 | 0.8000 | 0.4167 | 0.9167 | 0.8673 | 827.6667 |
| raven-1 | 0.9000 | 0.8667 | 1.0000 | 0.7580 | 865.6667 |
| raven-1 | 0.9500 | 0.9833 | 1.0000 | 0.7330 | 865.6667 |
| raven-1 | 0.9900 | 1.0000 | 1.0000 | 0.7330 | 865.6667 |
