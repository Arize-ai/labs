# Analysis plan (draft for sign-off)

> **Scope, 2026-12-21.** This plan tests raven-1's launch claim against Opus 5.5 on the main labelled set. The
> study's headline is now [the stress tests](stress-tests.md). Their ground rules leave Opus 5.5 unrun, and their
> [hypotheses](stress-tests.md#hypotheses-for-the-next-runs) govern the next runs. Run this plan only if the main
> set is labelled and someone approves an Opus 5.5 run on it.

Status: **draft**. Commit this file, signed off, before anyone labels a trace or runs a model. After that,
change it only by adding to [Deviations](#deviations), with a date and a reason. Items in [brackets] are for the
team to decide.

## Claim under test

LangChain reports that raven-1 "delivers 90% of Opus 5.5's accuracy at 450x lower cost" on its internal benchmark
of agent trajectories, with the advantages growing on larger trajectories.

## Hypotheses

**Primary.** On human-labelled traces, raven-1's score is at least 90% of Opus 5.5's, on the (trace, question)
pairs that both answered.

- Measure: `share` in `analysis/pairwise.csv` for raven-1 against `opus-5.5`, the ratio of the two scores. Each
  score is the mean over questions of balanced accuracy (yes/no) or macro-F1 (choice).
- Interval: 95%, from 1,000 paired resamples of whole traces.
- Decision rule: the claim **holds** if the whole interval is at or above 0.9, **fails** if it is all below, and is
  **unresolved** otherwise. Report the interval whichever way it falls.
- Report `skill_share` beside it, with its interval: the same ratio with both scores measured from `chance_score`,
  the score of always giving the most common label. Balanced accuracy has a floor of 0.5, so a raw share of 0.9
  against an Opus score of 0.9 means raven-1 has only about 78% of Opus's skill above chance. The decision rule stays on
  the raw share, because that is what LangChain claims; any report states both.

**Secondary**, each with the same paired interval, and reported whatever the result:

1. Global questions. raven-1's share of Opus 5.5's score on global questions is at least 0.9.
2. Long traces. raven-1's share is at least 0.9 on traces of 64,000 approximate tokens or more.
3. Length trend. raven-1's share of Opus 5.5's score is higher on traces of 64,000 tokens or more than on shorter
   ones, as LangChain claims: `gain` in `analysis/length_trend.csv`, with each group resampled on its own, `grows` if
   the whole 95% interval is above zero. Long traces differ from short ones in more than length, so this describes the
   traces people actually send; the position test is the controlled check. The shares for each length group in
   `analysis/pairwise_by_length.csv` are exploratory.
4. Position. In the position test, raven-1's hit rate at depth 0.5 is within 0.1 of its rate on the needle alone, at
   every padded length.
5. Cost. At list prices, raven-1 costs at most 1/450 of Opus 5.5 per 1,000 traces (`list_cost_per_1k_traces`),
   on the study's own mix of trace lengths and with each model's billed tokens. The multiple depends mostly on trace
   length (66x at 10k tokens, 411x at 100k and 649x at 200k on the speed probe), so report it per length group too,
   and as cost per correct answer.

Everything else in the analysis is exploratory and is labelled as such in any report: the other models, AUROC,
calibration, evidence, cascades, and every other breakdown.

## Sample

- [Number] traces, at least 250, sampled from [Phoenix projects] by [date range].
- Stratified so that every question has at least 50 traces with the event and at least 50 without, and every length
  group up to 256k tokens has at least 60 traces. If Phoenix holds too few long traces, say so, and the long-trace
  hypothesis rests on the position test.
- Record each trace's source application and agent framework.
- Exclusions, decided before any model runs: traces with no user message, and [others]. Nothing is excluded after
  model outputs are seen.

## Labels

- The questions in `src/questions.py`, frozen at commit [hash]. [Replace the placeholders with the final set.]
- A written rubric for each question, with at least two worked examples per label.
- Labels come from people. Annotations that Phoenix holds from an LLM evaluator, or that a person accepted from
  one, are not ground truth: they would favour models like the one that wrote them. Record where every label came
  from.
- Two labellers per trace, working independently and blind to every model output. Report Cohen's kappa per question.
  A third person settles disagreements; the settled label is the ground truth.
- Padding traces for the position test must be labelled clean by both labellers.
- Evidence: the message indices that support a label, from the first labeller, checked by the second.

## Runs

- Models: the `DEFAULT_MODELS` in `src/models.py` at the signed-off commit, with their model IDs and the date of each
  run recorded. Claude judges run at effort `high`, with server-side fallbacks off.
- The judge prompt in `src/models.py` is frozen at the signed-off commit and published. It is the one setup the study
  writes itself, and the decision models get no tuning, so no prompt change is made after any result is seen. Run
  Opus 5.5 once more at effort `medium`, its default, with `--tag medium`, as a sensitivity check.
- raven-1 runs on the free tier before 2027-01-01. Rerun [N] traces on the paid model after that date to check that
  the two give the same answers.
- Repeatability: rerun 10% of traces for every model with `--tag repeat`, and report `analysis/repeatability.csv`.
- A failed call is retried as the code does. A trace still failing after that counts as unanswered. Report
  the number of unanswered pairs per model and why.

## Analysis

- All analysis is `make analyze` and `make position-analyze` at the signed-off commit. Any change to the analysis
  code after results are seen is a deviation.
- Headline numbers use the pairs both models answered. Scores that count unanswered pairs as wrong are reported next
  to them, with each model's coverage, since a model that skips the long traces is compared only on the short ones.
- Length groups use one count for every model, the study's approximate tokens. Providers count the same trace
  differently: on the speed probe Anthropic counted about a fifth more input tokens than raven-1.
- No other test of significance is run. Intervals are reported for every comparison, and the number of comparisons is
  stated.

## Reporting

- Publish the code, prompts, questions, rubric, and every model output. Publish the traces if [permission].
- Before publishing, send the setup to LangChain for comment, and report its response.
- State that the study was run by Arize, which builds evaluation products.
- Report where raven-1 does better than the other models as clearly as where it does worse.

## Deviations

- Added a TRAIL suite (see the method) to compare models on public expert labels before the Phoenix labels exist.
  It is exploratory, has its own questions, and is reported apart from the main set. It tests none of the
  hypotheses above.
