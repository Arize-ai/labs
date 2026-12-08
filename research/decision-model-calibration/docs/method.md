# Method

## Datasets

Each dataset is a list of choice questions with an expected label. `make datasets` builds them with a fixed seed
from pinned revisions of the public benchmarks.

| Dataset | Items | Task | Labels |
| --- | --- | --- | --- |
| `proofwriter`: [ProofWriter](https://huggingface.co/datasets/tasksource/proofwriter), open-world, depth-5 theories | 540: 30 for each proof depth (0 to 5) and label | Given facts and rules, is a statement True, False, or Unknown? | A theorem prover generated every label. Proof depth is the number of chained steps an item needs. |
| `judgebench`: [JudgeBench](https://huggingface.co/datasets/ScalerLab/JudgeBench) | 1,240: 620 response pairs, each in both A/B orders | Two responses to a hard question, one correct. Pick the correct one. | Correctness comes from the source benchmark's answer key or unit tests. |
| `halubench`: [HaluBench](https://huggingface.co/datasets/PatronusAI/HaluBench), first sample | 600: 50 for each source dataset and label | Is this answer faithful to the document? PASS or FAIL. | From the benchmark. See [Trusted labels](#trusted-labels). |
| `halubench-extra`: HaluBench, second sample | 1,980: up to 170 for each source dataset and label, none in the first sample | The same task. | The same. |

`src/datasets/` has the exact instructions and label descriptions for each task.

### JudgeBench label check

`labels/judgebench_label_check.csv` compares each pair's label with the answer key of the benchmark the question
came from (MMLU-Pro and LiveBench). A pair is `verified` when the response labeled correct states the key answer
and the other response doesn't, `unverified` when the automatic check can't confirm the label, and `no_key` for
LiveCodeBench, which is graded by unit tests.

### Trusted labels

HaluBench labels are noisy. A label is trusted when Opus 5.5 and Sol 6.1 both answer the item and both agree
with the label. Analyses of HaluBench report every item and the trusted subset.

## Models

| Name | Model | Kind | Setup |
| --- | --- | --- | --- |
| `jev` | `jev-latest` (TypeSafe), resolved to `jev-1.14.0` | Decision model | One choice question, with the task instructions and a description of each label. |
| `luna` | `gpt-6-luna` (OpenAI Decisions API) | Decision model | The same question. |
| `gemini` | `gemini-decision-1` (Google Decisions API) | Decision model | The same question. |
| `opus-5.5` | `claude-opus-5-5` | LLM | The same text as a prompt, `high` effort, structured output with a self-reported confidence. |
| `sol-6.1` | `gpt-6.1-sol` | LLM | The same as `opus-5.5`. |
| `luna-llm` | `gpt-6-luna` through the Responses API | LLM | The same as `opus-5.5`. |
| `luna-llm-none` | `gpt-6-luna` through the Responses API | LLM | The same prompt with reasoning effort `none`, the closest match to a decision model's single pass. |

Every decision model is asked a choice question. No run uses another question type.

Each row of `results/` records the model ID that the provider returned.

The Jev, Luna, Opus 5.5, and Sol 6.1 runs are from November 26, 2026. The Gemini runs, the Luna text-model runs,
and the repeats are from November 28, 2026. The second HaluBench sample ran on November 29, 2026.

## Runs

A run is one model's answers to one dataset. `planned_runs` in `src/study/design.py` lists them.

| Run | Models | Datasets | What changes |
| --- | --- | --- | --- |
| `<model>` | All | All. Only the decision models, `opus-5.5`, and `sol-6.1` answer `halubench-extra`. | Nothing. This is the main run. |
| `<model>-rep2` | Decision models | `proofwriter`, `judgebench` | Nothing. It repeats the main run. |
| `<model>-dropin` | Decision models | `proofwriter`, `judgebench` | The prompt takes the form an LLM-judge library sends: the whole prompt as input, a generic question, and labels without descriptions. |
| `<model>-reversed` | Decision models | `judgebench` | Option B is listed before option A. The input text is unchanged. |
| `<model>-xy` | Decision models | `judgebench` | The responses and labels are named X and Y instead of A and B. |
| `<model>-vote1` to `<model>-vote5` | LLMs | `proofwriter`, `judgebench`, `halubench` | The LLM answers with the label only and reports no confidence. |

## Definitions

- **Confidence.** For a decision model, the probability it gives the label it chose. For an LLM, the number it
  reports in its answer. An LLM's reported confidence isn't a probability from its output distribution.
- **Confident.** An answer with a confidence of 0.95 or higher.
- **High confidence.** An answer in the top quartile of that model's own confidences on that dataset. The top
  decile and the absolute cutoffs 0.95 and 0.99 are reported alongside. These definitions were fixed before
  looking at errors.
- **Agreement.** The share of an LLM's five label-only answers that match a given label.
- **Failed call.** A refusal or an error. It has no label or confidence, is counted separately, and is left out
  of the rates.
- **Calibration error.** Expected calibration error over 10 equal-width confidence bins.

## Statistics

- Items aren't all independent. A JudgeBench pair appears in both orders, and a ProofWriter theory supplies
  several questions. Bootstrap intervals and bootstrap p-values resample whole clusters: JudgeBench pairs,
  ProofWriter theories, and single HaluBench items. Each uses 2,000 resamples and a fixed seed.
- Intervals on a rate are 95% Wilson score intervals.
- Differences in a rate between two groups use a two-sided Fisher exact test. Paired differences in accuracy use
  an exact McNemar test.
- `significance.py` reports a Holm adjustment across every Fisher, McNemar, and sign test it runs. The subgroup
  comparisons were chosen after looking at the data, so they are exploratory.
- The tests on the second HaluBench sample were fixed before any model answered it. See
  [`plans/second_sample.md`](plans/second_sample.md).
- Recalibration fits Platt scaling and isotonic regression on four folds and applies them to the fifth, with
  clusters kept in one fold.
- The JSON files in `analysis/` keep six significant digits. Later digits of a p-value differ between CPUs.

## Independent checks

The scripts in `checks/` recompute the published numbers from `labels/` and `results/` without importing
`src`. They were written from definitions of the numbers, not from the code. `checks/expected/` holds the output
each script must print. Bootstrap intervals and Holm-adjusted p-values come from `significance.py` only.

The checks read each ProofWriter item's `statement_negated` flag from `labels/`. They don't recompute it,
because the dataset text isn't committed.

## Limits of the design

- Two of the three benchmarks were picked to be hard, so the results say where decision models break, not how
  they do on average.
- The datasets are public and old enough to be in training data.
- Each model is one version, run on three days.
- Five repeats is a coarse measure. On a two-label task, agreement takes only three values. The repeats use each
  API's default sampling.
- Each dataset has one task framing, plus the LLM-judge prompt form. Prompts and thresholds weren't tuned.
