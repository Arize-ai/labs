# Method

## Datasets

The dataset builders sample multiple-choice items from pinned benchmark revisions using fixed seeds.

| Dataset | Items | Task | Labels |
| --- | --- | --- | --- |
| `proofwriter`: [ProofWriter](https://huggingface.co/datasets/tasksource/proofwriter), open-world, depth-5 theories | 540: 30 for each proof depth (0 to 5) and label | Given facts and rules, is a statement True, False, or Unknown? | A theorem prover generates the labels. Proof depth is the number of chained steps an item needs. |
| `judgebench`: [JudgeBench](https://huggingface.co/datasets/ScalerLab/JudgeBench) | 1,240: 620 response pairs, each in both A/B orders | Two responses to a hard question, one correct. Pick the correct one. | Correctness comes from the source benchmark's answer key or unit tests. |
| `halubench`: [HaluBench](https://huggingface.co/datasets/PatronusAI/HaluBench), first sample | 600: 50 for each source dataset and label | Is this answer faithful to the document? PASS or FAIL. | From the benchmark. See [Trusted labels](#trusted-labels). |
| `halubench-extra`: HaluBench, second sample | 1,980: up to 170 for each source dataset and label, none in the first sample | Answer faithfulness. | See [Trusted labels](#trusted-labels). |

`src/datasets/` has the exact instructions and label descriptions for each task.

### JudgeBench label check

`labels/judgebench_label_check.csv` compares each pair's label with the answer key of the benchmark the question
came from (MMLU-Pro and LiveBench). A pair is `verified` when the response labeled correct states the key answer
and the other response doesn't, `unverified` when the automatic check can't confirm the label, and `no_key` for
LiveCodeBench, which is graded by unit tests.

### Trusted labels

An item has a trusted label if Opus 5.5 and Sol 6.1 both answer and agree with the benchmark label.
For decision models, the first-sample faithfulness analysis also reports results after excluding items
where Opus and Sol both answered and disagreed with the benchmark label.

On the 2,580 pooled HaluBench items, Opus and Sol split as follows.

| Opus and Sol | Items | Agreement subset | Excluding disputed labels |
| --- | ---: | --- | --- |
| Both match the benchmark label | 2,167 | Kept | Kept |
| One matches and one doesn't | 194 | Dropped | Kept |
| Both reject the benchmark label | 202 | Dropped | Dropped |
| Opus refused | 17 | Dropped | Kept |

The agreement subset drops hard items along with mislabeled ones. The 194 items that split Opus and Sol
may be labeled correctly, and the decision models are less accurate on them than on the items both LLMs match.
Treat an error rate on the agreement subset as a lower bound and the rate on all labels as an upper bound.
`analysis/reliability.json` reports both subsets on the pooled items.

Opus and Sol define these subsets, so the subsets can't score Opus or Sol. Compare a decision model with
Opus or Sol on all labels only.

## Models

Decision models receive a multiple-choice question with labels and descriptions. The LLMs receive the same
question as a text prompt and report their confidence in structured output on the main run.

| Name | Model | API | Reasoning effort |
| --- | --- | --- | --- |
| `jev` | `jev-latest` (TypeSafe), resolved to `jev-1.14.0` | Decisions | |
| `luna` | `gpt-6-luna` (OpenAI Decisions API) | Decisions | |
| `gemini` | `gemini-decision-1` (Google Decisions API) | Decisions | |
| `opus-5.5` | `claude-opus-5-5` | Messages | `high` |
| `sol-6.1` | `gpt-6.1-sol` | Responses | `high` |
| `luna-llm` | `gpt-6-luna` through the Responses API | Responses | `high` |
| `luna-llm-none` | `gpt-6-luna` through the Responses API | Responses | `none` |

The results files record the model ID returned by the provider, or the requested ID for Gemini.

The Jev, Luna, Opus 5.5, and Sol 6.1 runs are from November 26, 2026. The Gemini runs, the Luna text-model runs,
and the repeats are from November 28, 2026. The second HaluBench sample ran on November 29, 2026.
The Luna LLM runs on the second HaluBench sample, and a repeat of Luna's Decisions API on that sample, are from
December 10, 2026 (UTC).

## Runs

| Run | Models | Datasets | What changes |
| --- | --- | --- | --- |
| `<model>` | All | All | Uses the standard prompt and answer order. |
| `<model>-rep2` | Decision models | `proofwriter`, `judgebench`. `luna` also repeats `halubench-extra`. | Repeats the main run. |
| `<model>-dropin` | Decision models | `proofwriter`, `judgebench` | Uses the full prompt as input, a generic question, and labels without descriptions. |
| `<model>-reversed` | Decision models | `judgebench` | Lists option B before option A and keeps the input text the same. |
| `<model>-xy` | Decision models | `judgebench` | Renames the responses and labels to X and Y. |
| `<model>-vote1` to `<model>-vote5` | LLMs | `proofwriter`, `judgebench`, `halubench` | The LLM answers with the label only and reports no confidence. |

## How decision models and LLMs are compared

Each model answers every item once in its main run. `src/models.py` builds both request forms from the same item.

| | Decision model | LLM |
| --- | --- | --- |
| Instructions, input text, labels, and label descriptions | Sent as separate fields of the Decisions request | Joined into one text prompt, in that order |
| Extra prompt text | None | "Work through the problem carefully, then answer with the label and your confidence: the probability, from 0 to 1, that your label is correct." |
| Answer | A probability for each label | Structured output with a `label` and a `confidence` |
| Reasoning | No setting | `high`, or `none` for `luna-llm-none` |
| Confidence | The probability of the chosen label | The `confidence` the LLM reports in the same call as its label |

An LLM also has a second signal. Five more calls ask for the label only, and agreement is the share of those
five labels that match. The label-only prompt ends with "Work through the problem carefully, then answer with
the label."

The two kinds of confidence differ in more than their source. Jev and Luna round each probability to two
decimals, and Gemini doesn't round. An LLM reuses a few scores: each LLM reports between 1 and 46 distinct values
on a benchmark, and Sol reports 1.0 on every ProofWriter item.

The analysis files compare the models in these ways.

| Comparison | Models | File |
| --- | --- | --- |
| Accuracy, and wrong answers at each confidence cutoff from 0.5 to 0.99 | All | `reliability.json` |
| Accuracy in each confidence bin, mean confidence minus accuracy, calibration error, and Brier score | All | `reliability.json` |
| Area under the ROC curve (AUROC) of confidence against correctness | All | `calibration.json`, `second_sample.json`, `repeats.json` |
| Self-reported confidence against agreement, for the same answers | LLMs | `repeats.json` |
| A decision model's probability against an LLM's agreement on the same label | Each decision model with each LLM | `repeats.json` |
| Luna through the Decisions API against Luna as an LLM | `luna`, `luna-llm`, `luna-llm-none` | `repeats.json`, `significance.json` |
| Whether Opus or Sol is right where a decision model is confidently wrong | Decision models, Opus, Sol | `calibration.json`, `error_overlap.json` |
| Cost and latency for each call | All | `repeats.json` |

The paired tests in `significance.json` compare the decision models with each other and with the Luna LLM
runs. The study has no paired test of a decision model against Opus or Sol. Their rows in `reliability.json`
have intervals for each model alone.

The study doesn't use an LLM's token probabilities, and it doesn't prompt a decision model to reason.

## Definitions

- **Confidence.** The probability a decision model assigns to its chosen label or the score an LLM reports in its answer.
  The study doesn't use the LLM's token probabilities.
- **API confidence field.** Jev and Luna also return a `confidence` field. For a probability `p` on one of `k`
  labels, the field is `(p - 1/k) / (1 - 1/k)`, which is 0 at chance and 1 at certainty. Gemini's field equals
  the probability. The study uses the probability for all three models. A cutoff of 0.95 on the Jev or Luna
  field is a probability cutoff of 0.975 with two labels and 0.967 with three. `reliability.json` reports
  the wrong answers at 0.95 on this field as a sensitivity check.
- **Confident.** An answer with a confidence of 0.95 or higher.
- **High confidence.** An answer at or above the model's 75th-percentile confidence cutoff on that dataset.
  The cutoff includes ties, so the group can contain more than 25% of answers. The 90th-percentile cutoff
  also includes ties. The study set these cutoffs and the absolute cutoffs of 0.95 and 0.99 before examining errors.
- **Agreement.** The share of an LLM's five label-only answers that match a given label.
- **Failed call.** A refusal or an error. The analysis excludes failed calls from rates and reports how many occur.
- **Calibration error.** Expected calibration error over 10 equal-width confidence bins.
- **Reliability bin.** A range of confidence in the full-range analysis. The lower edges are 0, 0.5, 0.6, 0.7,
  0.8, 0.9, 0.95, and 0.99. A bin includes its lower edge, and the last bin includes 1.0. A calibrated model's
  accuracy in a bin matches its mean confidence in that bin.
- **Expected wrong answers.** The sum of one minus the confidence over a group of answers. A calibrated model
  is wrong on about this many of them.

## Statistics

- Main-study bootstrap intervals use 2,000 resamples with fixed seeds. Each resample draws whole clusters.
  A cluster is a JudgeBench response pair in both orders, a ProofWriter theory, or a single HaluBench item.
  The intervals are pointwise. Wilson intervals reported for individual rates are nominal binomial intervals.
- Main pairwise accuracy tests use the difference in correctness on items answered by both models. The
  test uses a cluster-robust standard error and a t distribution with one fewer degree of freedom than the
  number of clusters. The Holm family includes these accuracy tests and the exploratory subgroup tests whose
  units are independent. Clustered subgroup contrasts and main pairwise confident-error comparisons report
  descriptive counts. The study specified the cluster-robust tests and Holm family during review.
- Recalibration fits Platt scaling and isotonic regression on four folds and applies them to the fifth.
  Each cluster stays in one fold.

### Full-range calibration

`analysis/reliability.json` scores every model's main run in each reliability bin and at each cutoff. It pools
the two HaluBench samples and also reports the first sample alone, which is the sample with label-only
repeats.

- Accuracy in a bin has a Wilson interval. The error rate at a cutoff has a Wilson interval and a bootstrap
  interval that resamples clusters. When no answer at a cutoff is wrong, the bootstrap interval is zero wide,
  so use the Wilson interval.
- Mean confidence minus accuracy has a bootstrap interval that resamples clusters. A positive value means that
  the model is overconfident on average.
- Expected calibration error is above zero for a calibrated model on a finite sample. `if_calibrated` gives the
  mean and 95th percentile of the error across 2,000 simulated models that are right with a probability equal
  to each confidence. The simulation draws items independently.

This analysis was added on December 9, 2026, after the results were known. It's descriptive and adds no tests.

### Second HaluBench sample

The plan below has no Luna LLM runs on the second sample. The study added a main run of `luna-llm` and
`luna-llm-none` on December 10, 2026, so that the comparison of Luna's three configurations uses the same
2,580 items as the other models. These runs aren't part of the planned tests. On the same day, a repeat of
Luna's Decisions API returned the label and the probabilities of the November 29 run on all 1,980 items
(`analysis/stability.json`). Luna's Decisions API also repeats its answers exactly on the other benchmarks,
so the repeat shows no change in `gpt-6-luna` between the two dates.

The [second sample analysis plan](plans/second_sample.md) specifies Fisher tests on confident errors and
McNemar tests on paired accuracy. The two planned Fisher families each use a separate Holm adjustment
across three comparisons. The original plan and its results remain in the study record.

The planned between-model Fisher tests treat counts as independent, although both models can be confident
on the same item. The paired sensitivity analysis resamples the same items for every model, within strata
defined by source dataset and benchmark label. It uses 30,000 draws with a fixed seed. Each model keeps its
own confident-answer denominator. The analysis reports pointwise 95% intervals and Bonferroni intervals
for 95% simultaneous coverage across the three comparisons. This analysis was specified after the planned tests.

The tables show the confident-error rate and confidence coverage for both the full sample and the subset
where Opus and Sol agree with the benchmark labels. Confidence coverage is the share of answered items
with confidence of at least 0.95. The full sample and the agreement subset have different label and source
mixes.

## Independent checks

The checks use the committed labels and published model answers. For ProofWriter, they rely on the
`statement_negated` flag in `labels/` because determining negation requires the original dataset text.
The checks also verify that the ProofWriter analysis groups questions by theory.

## Limits of the design

- The study chose two of the three benchmarks for their difficulty, so the results describe performance
  on a sample weighted toward hard tasks.
- The public benchmarks might appear in model training data.
- JudgeBench inference groups the two orderings of each response pair. It treats different pairs as independent,
  although some share an underlying question.
- The study covers one version per model and three days of runs in November 2026, plus the Luna runs of
  December 10.
- With five calls on a two-label task, agreement with the majority label has three possible values. The
  repeats use each API's default sampling.
- Each dataset has one task framing, plus the LLM-judge prompt form. The study didn't tune prompts or thresholds.
- An LLM's self-reported confidence takes few values, so most of its reliability bins below 0.95 hold few answers.
- Three Luna LLM answers on JudgeBench report a confidence below 0.5 on a two-label task. The analysis keeps
  them as reported.

## Dataset licenses

JudgeBench uses the MIT license. HaluBench uses CC BY-NC 2.0. See the benchmark pages above for their terms.
