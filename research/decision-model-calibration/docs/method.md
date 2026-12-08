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

## Runs

| Run | Models | Datasets | What changes |
| --- | --- | --- | --- |
| `<model>` | All | All. Only the decision models, `opus-5.5`, and `sol-6.1` answer `halubench-extra`. | Uses the standard prompt and answer order. |
| `<model>-rep2` | Decision models | `proofwriter`, `judgebench` | Repeats the main run. |
| `<model>-dropin` | Decision models | `proofwriter`, `judgebench` | Uses the full prompt as input, a generic question, and labels without descriptions. |
| `<model>-reversed` | Decision models | `judgebench` | Lists option B before option A and keeps the input text the same. |
| `<model>-xy` | Decision models | `judgebench` | Renames the responses and labels to X and Y. |
| `<model>-vote1` to `<model>-vote5` | LLMs | `proofwriter`, `judgebench`, `halubench` | The LLM answers with the label only and reports no confidence. |

## Definitions

- **Confidence.** The probability a decision model assigns to its chosen label or the score an LLM reports in its answer.
  The study doesn't use the LLM's token probabilities.
- **Confident.** An answer with a confidence of 0.95 or higher.
- **High confidence.** An answer at or above the model's 75th-percentile confidence cutoff on that dataset.
  The cutoff includes ties, so the group can contain more than 25% of answers. The 90th-percentile cutoff
  also includes ties. The study set these cutoffs and the absolute cutoffs of 0.95 and 0.99 before examining errors.
- **Agreement.** The share of an LLM's five label-only answers that match a given label.
- **Failed call.** A refusal or an error. The analysis excludes failed calls from rates and reports how many occur.
- **Calibration error.** Expected calibration error over 10 equal-width confidence bins.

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

### Second HaluBench sample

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
- The study covers one version per model and three days of runs.
- With five calls on a two-label task, agreement with the majority label has three possible values. The
  repeats use each API's default sampling.
- Each dataset has one task framing, plus the LLM-judge prompt form. The study didn't tune prompts or thresholds.

## Dataset licenses

JudgeBench uses the MIT license. HaluBench uses CC BY-NC 2.0. See the benchmark pages above for their terms.
