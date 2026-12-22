# Comparison

Scores are on a 0 to 1 scale. `score` counts unanswered pairs as wrong. `score_common` uses only the pairs every run answered. `auroc` ranks the answered pairs by their stated probabilities, and `ece_refit` is the calibration error after a cross-fitted rescaling. See docs/method.md.

## Overall

| run | coverage | score | score_low | score_high | score_common | auroc | ece | ece_refit | brier | cost_per_1k_traces | list_cost_per_1k_traces |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | 0.1757 | 0.1012 | 0.0662 | 0.1374 | 0.5627 | 0.6683 | 0.1196 | 0.1438 | 0.4306 | 0.6733 | 0.6733 |
| gemini-decision-2 | 0.6081 | 0.3730 | 0.3203 | 0.4238 | 0.6534 | 0.6824 | 0.2129 | 0.0395 | 0.5391 | 1.3278 | 1.3278 |
| haiku-5.5 | 1.0000 | 0.6138 | 0.5897 | 0.6379 | 0.6041 | 0.6710 | 0.0802 | 0.0167 | 0.4667 | 8.5613 | 8.5613 |
| jev-1.14 | 0.9459 | 0.5937 | 0.5601 | 0.6288 | 0.6472 | 0.7119 | 0.1336 | 0.0176 | 0.4997 | 0.9196 | 0.9196 |
| luna | 0.3851 | 0.2281 | 0.1807 | 0.2771 | 0.7173 | 0.6749 | 0.3590 | 0.0068 | 0.7304 | 1.2315 | 1.2315 |
| opus-5.5 | 1.0000 | 0.6413 | 0.6169 | 0.6651 | 0.6764 | 0.7122 | 0.0503 | 0.0304 | 0.4244 | 174.0177 | 174.0177 |
| sonnet-5.5 | 1.0000 | 0.6433 | 0.6197 | 0.6679 | 0.7730 | 0.7154 | 0.0935 | 0.0140 | 0.4607 | 80.6555 | 80.6555 |

## Score by question scope

| run | global | localized |
| --- | --- | --- |
| d1.3-ultra | 0.0989 | 0.1028 |
| gemini-decision-2 | 0.3946 | 0.3586 |
| haiku-5.5 | 0.5830 | 0.6344 |
| jev-1.14 | 0.5976 | 0.5910 |
| luna | 0.2085 | 0.2412 |
| opus-5.5 | 0.6475 | 0.6371 |
| sonnet-5.5 | 0.6388 | 0.6463 |

## Score by trajectory length (approximate tokens)

| run | <16k | 16k-64k | 64k-256k |
| --- | --- | --- | --- |
| d1.3-ultra | 0.1285 | 0.0837 | 0.0000 |
| gemini-decision-2 | 0.5334 | 0.2112 | 0.0000 |
| haiku-5.5 | 0.6286 | 0.5702 | 0.5867 |
| jev-1.14 | 0.6324 | 0.6055 | 0.0000 |
| luna | 0.3363 | 0.1164 | 0.0000 |
| opus-5.5 | 0.6496 | 0.5861 | 0.5417 |
| sonnet-5.5 | 0.6739 | 0.5998 | 0.5583 |

## Precision and recall

Each label scored against the rest, on the answered pairs. Read precision with `prevalence`, and `average_precision` against it: both scale with how common the label is. `classification.csv` has the counts and 95% intervals, and `confusion.csv` every label given.

| run | question | positive | answered | prevalence | precision | recall | specificity | f1 | mcc | average_precision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | trail_context_handling | true | 26 | 0.1538 | 0.2500 | 0.5000 | 0.7273 | 0.3333 | 0.1777 | 0.2167 |
| d1.3-ultra | trail_execution_error | true | 26 | 0.1538 | 0.6000 | 0.7500 | 0.9091 | 0.6667 | 0.6034 | 0.7095 |
| d1.3-ultra | trail_formatting_error | true | 26 | 0.4231 | 0.1875 | 0.2727 | 0.1333 | 0.2222 | -0.6031 | 0.3342 |
| d1.3-ultra | trail_goal_deviation | true | 26 | 0.3846 | 0.3333 | 0.1000 | 0.8750 | 0.1538 | -0.0381 | 0.5319 |
| d1.3-ultra | trail_hallucination | true | 26 | 0.5769 | 0.7500 | 0.6000 | 0.7273 | 0.6667 | 0.3243 | 0.8085 |
| d1.3-ultra | trail_information_processing | true | 26 | 0.2308 | 0.3333 | 0.8333 | 0.5000 | 0.4762 | 0.2843 | 0.4534 |
| d1.3-ultra | trail_instruction_noncompliance | true | 26 | 0.5385 | 0.5500 | 0.7857 | 0.2500 | 0.6471 | 0.0423 | 0.6209 |
| d1.3-ultra | trail_resource_abuse | true | 26 | 0.3077 | 0.8000 | 0.5000 | 0.9444 | 0.6154 | 0.5205 | 0.7314 |
| d1.3-ultra | trail_task_orchestration | true | 26 | 0.3077 | 0.2000 | 0.1250 | 0.7778 | 0.1538 | -0.1139 | 0.4235 |
| d1.3-ultra | trail_tool_selection | true | 26 | 0.2692 | 0.4444 | 0.5714 | 0.7368 | 0.5000 | 0.2874 | 0.5415 |
| gemini-decision-2 | trail_context_handling | true | 90 | 0.2556 | 0.2603 | 0.8261 | 0.1940 | 0.3958 | 0.0224 | 0.2479 |
| gemini-decision-2 | trail_execution_error | true | 90 | 0.0667 | 0.2857 | 0.3333 | 0.9405 | 0.3077 | 0.2550 | 0.2066 |
| gemini-decision-2 | trail_formatting_error | true | 90 | 0.3556 | 0.3556 | 1.0000 | 0.0000 | 0.5246 | 0.0000 | 0.4926 |
| gemini-decision-2 | trail_goal_deviation | true | 90 | 0.5111 | 0.8085 | 0.8261 | 0.7955 | 0.8172 | 0.6220 | 0.8384 |
| gemini-decision-2 | trail_hallucination | true | 90 | 0.6333 | 0.8846 | 0.8070 | 0.8182 | 0.8440 | 0.6100 | 0.9456 |
| gemini-decision-2 | trail_information_processing | true | 90 | 0.1667 | 0.1974 | 1.0000 | 0.1867 | 0.3297 | 0.1919 | 0.2133 |
| gemini-decision-2 | trail_instruction_noncompliance | true | 90 | 0.6222 | 0.6180 | 0.9821 | 0.0000 | 0.7586 | -0.0826 | 0.6137 |
| gemini-decision-2 | trail_resource_abuse | true | 90 | 0.1778 | 0.4444 | 0.2500 | 0.9324 | 0.3200 | 0.2325 | 0.5376 |
| gemini-decision-2 | trail_task_orchestration | true | 90 | 0.3000 | 0.4255 | 0.7407 | 0.5714 | 0.5405 | 0.2864 | 0.4196 |
| gemini-decision-2 | trail_tool_selection | true | 90 | 0.3111 | 0.4717 | 0.8929 | 0.5484 | 0.6173 | 0.4152 | 0.5276 |
| haiku-5.5 | trail_context_handling | true | 148 | 0.2973 | 0.2000 | 0.2727 | 0.5385 | 0.2308 | -0.1758 | 0.2637 |
| haiku-5.5 | trail_execution_error | true | 148 | 0.1419 | 0.3778 | 0.8095 | 0.7795 | 0.5152 | 0.4468 | 0.4766 |
| haiku-5.5 | trail_formatting_error | true | 148 | 0.5000 | 0.4646 | 0.6216 | 0.2838 | 0.5318 | -0.1005 | 0.4893 |
| haiku-5.5 | trail_goal_deviation | true | 148 | 0.4324 | 0.6622 | 0.7656 | 0.7024 | 0.7101 | 0.4637 | 0.7327 |
| haiku-5.5 | trail_hallucination | true | 148 | 0.5676 | 0.7273 | 0.8571 | 0.5781 | 0.7869 | 0.4582 | 0.8138 |
| haiku-5.5 | trail_information_processing | true | 148 | 0.2770 | 0.3190 | 0.9024 | 0.2617 | 0.4713 | 0.1784 | 0.3689 |
| haiku-5.5 | trail_instruction_noncompliance | true | 148 | 0.5270 | 0.5391 | 0.8846 | 0.1571 | 0.6699 | 0.0610 | 0.6445 |
| haiku-5.5 | trail_resource_abuse | true | 148 | 0.2838 | 0.4364 | 0.5714 | 0.7075 | 0.4948 | 0.2603 | 0.5578 |
| haiku-5.5 | trail_task_orchestration | true | 148 | 0.2635 | 0.3208 | 0.4359 | 0.6697 | 0.3696 | 0.0971 | 0.3327 |
| haiku-5.5 | trail_tool_selection | true | 148 | 0.2500 | 0.4096 | 0.9189 | 0.5586 | 0.5667 | 0.4166 | 0.5321 |
| jev-1.14 | trail_context_handling | true | 140 | 0.2786 | 0.3365 | 0.8974 | 0.3168 | 0.4895 | 0.2198 | 0.4368 |
| jev-1.14 | trail_execution_error | true | 140 | 0.1286 | 0.4375 | 0.7778 | 0.8525 | 0.5600 | 0.5024 | 0.4874 |
| jev-1.14 | trail_formatting_error | true | 140 | 0.4786 | 0.4667 | 0.9403 | 0.0137 | 0.6238 | -0.1238 | 0.6038 |
| jev-1.14 | trail_goal_deviation | true | 140 | 0.4357 | 0.7200 | 0.5902 | 0.8228 | 0.6486 | 0.4273 | 0.7348 |
| jev-1.14 | trail_hallucination | true | 140 | 0.5714 | 0.7419 | 0.8625 | 0.6000 | 0.7977 | 0.4847 | 0.8781 |
| jev-1.14 | trail_information_processing | true | 140 | 0.2571 | 0.3036 | 0.9444 | 0.2500 | 0.4595 | 0.2125 | 0.3727 |
| jev-1.14 | trail_instruction_noncompliance | true | 140 | 0.5429 | 0.5396 | 0.9868 | 0.0000 | 0.6977 | -0.0778 | 0.6199 |
| jev-1.14 | trail_resource_abuse | true | 140 | 0.2786 | 0.4253 | 0.9487 | 0.5050 | 0.5873 | 0.4193 | 0.6030 |
| jev-1.14 | trail_task_orchestration | true | 140 | 0.2643 | 0.2807 | 0.4324 | 0.6019 | 0.3404 | 0.0309 | 0.3221 |
| jev-1.14 | trail_tool_selection | true | 140 | 0.2571 | 0.3765 | 0.8889 | 0.4904 | 0.5289 | 0.3394 | 0.4697 |
| luna | trail_context_handling | true | 57 | 0.2281 | 0.2821 | 0.8462 | 0.3636 | 0.4231 | 0.1894 | 0.3009 |
| luna | trail_execution_error | true | 57 | 0.1579 | 0.7500 | 0.6667 | 0.9583 | 0.7059 | 0.6561 | 0.5116 |
| luna | trail_formatting_error | true | 57 | 0.2632 | 0.4583 | 0.7333 | 0.6905 | 0.5641 | 0.3780 | 0.6444 |
| luna | trail_goal_deviation | true | 57 | 0.5614 | 0.6818 | 0.4688 | 0.7200 | 0.5556 | 0.1924 | 0.7439 |
| luna | trail_hallucination | true | 57 | 0.7544 | 0.8913 | 0.9535 | 0.6429 | 0.9213 | 0.6505 | 0.9012 |
| luna | trail_information_processing | true | 57 | 0.0877 | 0.1000 | 1.0000 | 0.1346 | 0.1818 | 0.1160 | 0.1177 |
| luna | trail_instruction_noncompliance | true | 57 | 0.5614 | 0.5208 | 0.7812 | 0.0800 | 0.6250 | -0.1888 | 0.5298 |
| luna | trail_resource_abuse | true | 57 | 0.0702 | 0.1739 | 1.0000 | 0.6415 | 0.2963 | 0.3340 | 0.1663 |
| luna | trail_task_orchestration | true | 57 | 0.3158 | 0.3182 | 0.3889 | 0.6154 | 0.3500 | 0.0041 | 0.3195 |
| luna | trail_tool_selection | true | 57 | 0.3333 | 0.3600 | 0.9474 | 0.1579 | 0.5217 | 0.1512 | 0.4650 |
| opus-5.5 | trail_context_handling | true | 148 | 0.2973 | 0.4375 | 0.4773 | 0.7404 | 0.4565 | 0.2125 | 0.3746 |
| opus-5.5 | trail_execution_error | true | 148 | 0.1419 | 0.5926 | 0.7619 | 0.9134 | 0.6667 | 0.6101 | 0.4779 |
| opus-5.5 | trail_formatting_error | true | 148 | 0.5000 | 0.4748 | 0.8919 | 0.0135 | 0.6197 | -0.1979 | 0.5629 |
| opus-5.5 | trail_goal_deviation | true | 148 | 0.4324 | 0.8070 | 0.7188 | 0.8690 | 0.7603 | 0.5984 | 0.7778 |
| opus-5.5 | trail_hallucination | true | 148 | 0.5676 | 0.6909 | 0.9048 | 0.4688 | 0.7835 | 0.4236 | 0.7769 |
| opus-5.5 | trail_information_processing | true | 148 | 0.2770 | 0.3423 | 0.9268 | 0.3178 | 0.5000 | 0.2528 | 0.4930 |
| opus-5.5 | trail_instruction_noncompliance | true | 148 | 0.5270 | 0.5234 | 0.8590 | 0.1286 | 0.6505 | -0.0182 | 0.5659 |
| opus-5.5 | trail_resource_abuse | true | 148 | 0.2838 | 0.5833 | 0.5000 | 0.8585 | 0.5385 | 0.3767 | 0.6176 |
| opus-5.5 | trail_task_orchestration | true | 148 | 0.2635 | 0.2712 | 0.4103 | 0.6055 | 0.3265 | 0.0142 | 0.3394 |
| opus-5.5 | trail_tool_selection | true | 148 | 0.2500 | 0.4348 | 0.8108 | 0.6486 | 0.5660 | 0.3988 | 0.5300 |
| sonnet-5.5 | trail_context_handling | true | 148 | 0.2973 | 0.4510 | 0.5227 | 0.7308 | 0.4842 | 0.2438 | 0.3637 |
| sonnet-5.5 | trail_execution_error | true | 148 | 0.1419 | 0.3400 | 0.8095 | 0.7402 | 0.4789 | 0.4055 | 0.5448 |
| sonnet-5.5 | trail_formatting_error | true | 148 | 0.5000 | 0.5479 | 0.5405 | 0.5541 | 0.5442 | 0.0946 | 0.6029 |
| sonnet-5.5 | trail_goal_deviation | true | 148 | 0.4324 | 0.6364 | 0.7656 | 0.6667 | 0.6950 | 0.4287 | 0.6766 |
| sonnet-5.5 | trail_hallucination | true | 148 | 0.5676 | 0.6723 | 0.9524 | 0.3906 | 0.7882 | 0.4281 | 0.7703 |
| sonnet-5.5 | trail_information_processing | true | 148 | 0.2770 | 0.3478 | 0.9756 | 0.2991 | 0.5128 | 0.2953 | 0.4901 |
| sonnet-5.5 | trail_instruction_noncompliance | true | 148 | 0.5270 | 0.5290 | 0.9359 | 0.0714 | 0.6759 | 0.0146 | 0.5849 |
| sonnet-5.5 | trail_resource_abuse | true | 148 | 0.2838 | 0.5476 | 0.5476 | 0.8208 | 0.5476 | 0.3684 | 0.5937 |
| sonnet-5.5 | trail_task_orchestration | true | 148 | 0.2635 | 0.2879 | 0.4872 | 0.5688 | 0.3619 | 0.0496 | 0.3491 |
| sonnet-5.5 | trail_tool_selection | true | 148 | 0.2500 | 0.4070 | 0.9459 | 0.5405 | 0.5691 | 0.4270 | 0.5450 |

## Paired comparisons

On the pairs both runs answered. `share` is `score` as a share of `versus_score`. Against opus-5.5, `claim` tests a share of 0.9: `holds` if the whole 95% interval is above it, `fails` if it is all below, `unresolved` otherwise. `skill_share` measures both scores from `chance_score`, the score of always giving the most common label, so it says how much of the other run's skill above chance this run has.

| run | versus | pairs | traces | score | versus_score | difference | difference_low | difference_high | share | share_low | share_high | chance_score | skill_share | skill_share_low | skill_share_high | claim |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | opus-5.5 | 260 | 26 | 0.5810 | 0.6730 | -0.0921 | -0.1658 | -0.0178 | 0.8632 | 0.7676 | 0.9733 | 0.5000 | 0.4679 | 0.1044 | 0.8850 | unresolved |
| gemini-decision-2 | opus-5.5 | 900 | 90 | 0.6323 | 0.6301 | 0.0022 | -0.0256 | 0.0299 | 1.0035 | 0.9604 | 1.0485 | 0.5000 | 1.0168 | 0.8237 | 1.2711 | holds |
| haiku-5.5 | opus-5.5 | 1480 | 148 | 0.6138 | 0.6413 | -0.0274 | -0.0480 | -0.0064 | 0.9572 | 0.9267 | 0.9899 | 0.5000 | 0.8058 | 0.6693 | 0.9499 | holds |
| jev-1.14 | opus-5.5 | 1400 | 140 | 0.6361 | 0.6433 | -0.0072 | -0.0282 | 0.0143 | 0.9888 | 0.9572 | 1.0229 | 0.5000 | 0.9499 | 0.8162 | 1.1185 | holds |
| luna | opus-5.5 | 570 | 57 | 0.6395 | 0.6367 | 0.0029 | -0.0418 | 0.0454 | 1.0045 | 0.9357 | 1.0740 | 0.5000 | 1.0209 | 0.7233 | 1.4346 | holds |
| sonnet-5.5 | opus-5.5 | 1480 | 148 | 0.6433 | 0.6413 | 0.0020 | -0.0202 | 0.0250 | 1.0032 | 0.9689 | 1.0399 | 0.5000 | 1.0143 | 0.8640 | 1.2017 | holds |

## Share of opus-5.5 by length

`gain` is the share on traces of at least 64,000 approximate tokens minus the share on shorter ones: `grows` if its whole 95% interval is above zero, `shrinks` if it is all below. Long traces differ from short ones in more than length, so the position test is the controlled check.

| run | versus | split_tokens | short_traces | long_traces | short_share | long_share | gain | gain_low | gain_high | trend |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | opus-5.5 | 64000 | 26 | 0 | nan | nan | nan | nan | nan | nan |
| gemini-decision-2 | opus-5.5 | 64000 | 90 | 0 | nan | nan | nan | nan | nan | nan |
| haiku-5.5 | opus-5.5 | 64000 | 141 | 7 | 0.9528 | 1.0831 | 0.1303 | -0.1268 | 0.3080 | unresolved |
| jev-1.14 | opus-5.5 | 64000 | 140 | 0 | nan | nan | nan | nan | nan | nan |
| luna | opus-5.5 | 64000 | 57 | 0 | nan | nan | nan | nan | nan | nan |
| sonnet-5.5 | opus-5.5 | 64000 | 141 | 7 | 1.0018 | 1.0308 | 0.0289 | -0.2941 | 0.2014 | unresolved |

| run | versus | length_bucket | pairs | traces | score | versus_score | difference | difference_low | difference_high | share | share_low | share_high | skill_share | skill_share_low | skill_share_high |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| d1.3-ultra | opus-5.5 | <16k | 170 | 17 | 0.6584 | 0.6949 | -0.0365 | -0.1309 | 0.0479 | 0.9474 | 0.8181 | 1.0731 | 0.8126 | -0.4582 | 1.3374 |
| d1.3-ultra | opus-5.5 | 16k-64k | 90 | 9 | 0.5186 | 0.6307 | -0.1121 | -0.2380 | -0.0121 | 0.8223 | 0.6443 | 0.9802 | 0.1421 | -5.9953 | 0.8227 |
| gemini-decision-2 | opus-5.5 | <16k | 710 | 71 | 0.6247 | 0.6299 | -0.0053 | -0.0357 | 0.0263 | 0.9916 | 0.9444 | 1.0435 | 0.9593 | 0.7392 | 1.2695 |
| gemini-decision-2 | opus-5.5 | 16k-64k | 190 | 19 | 0.6369 | 0.6018 | 0.0351 | -0.0181 | 0.0909 | 1.0583 | 0.9719 | 1.1713 | 1.3445 | 0.8603 | 14.1546 |
| haiku-5.5 | opus-5.5 | <16k | 830 | 83 | 0.6286 | 0.6496 | -0.0210 | -0.0482 | 0.0061 | 0.9677 | 0.9272 | 1.0095 | 0.8598 | 0.6838 | 1.0425 |
| haiku-5.5 | opus-5.5 | 16k-64k | 580 | 58 | 0.5702 | 0.5861 | -0.0159 | -0.0663 | 0.0379 | 0.9728 | 0.8941 | 1.0676 | 0.8151 | 0.3688 | 1.7801 |
| haiku-5.5 | opus-5.5 | 64k-256k | 70 | 7 | 0.5867 | 0.5417 | 0.0450 | -0.1098 | 0.1157 | 1.0831 | 0.8251 | 1.2388 | 2.0800 | -8.8448 | 18.6000 |
| jev-1.14 | opus-5.5 | <16k | 820 | 82 | 0.6469 | 0.6484 | -0.0015 | -0.0383 | 0.0358 | 0.9977 | 0.9424 | 1.0564 | 0.9900 | 0.7701 | 1.2986 |
| jev-1.14 | opus-5.5 | 16k-64k | 580 | 58 | 0.6055 | 0.5861 | 0.0194 | -0.0218 | 0.0586 | 1.0331 | 0.9646 | 1.1055 | 1.2251 | 0.7964 | 2.2427 |
| luna | opus-5.5 | <16k | 460 | 46 | 0.6530 | 0.6419 | 0.0110 | -0.0353 | 0.0585 | 1.0172 | 0.9468 | 1.0960 | 1.0778 | 0.7647 | 1.6262 |
| luna | opus-5.5 | 16k-64k | 110 | 11 | 0.6081 | 0.6139 | -0.0058 | -0.1473 | 0.0427 | 0.9906 | 0.7868 | 1.0749 | 0.9097 | -13.5520 | 2.5026 |
| sonnet-5.5 | opus-5.5 | <16k | 830 | 83 | 0.6739 | 0.6496 | 0.0243 | 0.0012 | 0.0480 | 1.0374 | 1.0017 | 1.0759 | 1.1625 | 1.0068 | 1.3687 |
| sonnet-5.5 | opus-5.5 | 16k-64k | 580 | 58 | 0.5998 | 0.5861 | 0.0138 | -0.0352 | 0.0607 | 1.0235 | 0.9433 | 1.1103 | 1.1597 | 0.7018 | 2.2984 |
| sonnet-5.5 | opus-5.5 | 64k-256k | 70 | 7 | 0.5583 | 0.5417 | 0.0167 | -0.1771 | 0.0900 | 1.0308 | 0.7034 | 1.1860 | 1.4000 | -16.2241 | 12.4000 |

## Evidence against labelled messages

| run | answers | n | precision | recall | uncited |
| --- | --- | --- | --- | --- | --- |
| haiku-5.5 | all | 524 | 0.3391 | 0.1912 | 0.2252 |
| haiku-5.5 | correct | 377 | 0.3501 | 0.2555 | 0.0053 |
| opus-5.5 | all | 524 | 0.3519 | 0.2261 | 0.2347 |
| opus-5.5 | correct | 397 | 0.3510 | 0.2777 | 0.0000 |
| sonnet-5.5 | all | 524 | 0.3917 | 0.2118 | 0.2347 |
| sonnet-5.5 | correct | 399 | 0.3930 | 0.2835 | 0.0000 |

## Cascade to opus-5.5

| run | threshold | escalated_pairs | escalated_traces | score | cost_per_1k_traces |
| --- | --- | --- | --- | --- | --- |
| d1.3-ultra | 0.6000 | 0.8628 | 0.9865 | 0.6273 | 820.4236 |
| d1.3-ultra | 0.7000 | 0.9027 | 1.0000 | 0.6367 | 831.4673 |
| d1.3-ultra | 0.8000 | 0.9419 | 1.0000 | 0.6407 | 831.4673 |
| d1.3-ultra | 0.9000 | 0.9750 | 1.0000 | 0.6413 | 831.4673 |
| d1.3-ultra | 0.9500 | 0.9905 | 1.0000 | 0.6413 | 831.4673 |
| d1.3-ultra | 0.9900 | 1.0000 | 1.0000 | 0.6413 | 831.4673 |
| gemini-decision-2 | 0.6000 | 0.4277 | 0.6486 | 0.6425 | 234.6943 |
| gemini-decision-2 | 0.7000 | 0.4791 | 0.7973 | 0.6434 | 261.1837 |
| gemini-decision-2 | 0.8000 | 0.5770 | 0.9189 | 0.6380 | 277.7168 |
| gemini-decision-2 | 0.9000 | 0.7561 | 1.0000 | 0.6389 | 287.4902 |
| gemini-decision-2 | 0.9500 | 0.9162 | 1.0000 | 0.6408 | 287.4902 |
| gemini-decision-2 | 0.9900 | 1.0000 | 1.0000 | 0.6413 | 287.4902 |
| jev-1.14 | 0.6000 | 0.2243 | 0.8649 | 0.6508 | 166.8304 |
| jev-1.14 | 0.7000 | 0.4277 | 0.9932 | 0.6432 | 183.9272 |
| jev-1.14 | 0.8000 | 0.6561 | 1.0000 | 0.6364 | 184.8811 |
| jev-1.14 | 0.9000 | 0.9061 | 1.0000 | 0.6403 | 184.8811 |
| jev-1.14 | 0.9500 | 0.9818 | 1.0000 | 0.6413 | 184.8811 |
| jev-1.14 | 0.9900 | 1.0000 | 1.0000 | 0.6413 | 184.8811 |
| luna | 0.6000 | 0.6230 | 0.6959 | 0.6376 | 379.8224 |
| luna | 0.7000 | 0.6345 | 0.7635 | 0.6390 | 396.3391 |
| luna | 0.8000 | 0.6500 | 0.8446 | 0.6404 | 416.5131 |
| luna | 0.9000 | 0.6838 | 0.9459 | 0.6415 | 440.2796 |
| luna | 0.9500 | 0.7095 | 0.9730 | 0.6379 | 446.0372 |
| luna | 0.9900 | 0.7851 | 1.0000 | 0.6333 | 453.0669 |
