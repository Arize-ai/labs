# Study method

This is Track 1 of the research plan [Decision models for trace analysis (raven-1 deep
dive)][plan]. The study's frame is [the stress tests](stress-tests.md): how trajectory evaluators of
three designs hold up when traces get long and the budget per trace is small. This file gives the
method of each suite. raven-1's launch claims, below, are tested as part of it.
For how raven-1 is built, see [How raven-1 works](raven-1.md).

raven-1 is free on OpenRouter until January 1, 2027, 00:00 UTC. Run it first.

[plan]: https://app.notion.com/p/43a6abf4ec3c8185b9f4fa77589f9fa7

## Claims under test

1. raven-1 reaches about 90% of Opus 5.5's score at about 1/450 of the cost, on agents other than
   LangChain's six.
2. Projection over a long trajectory beats a general decision model that reads a shorter window.
   This track gives the long-trajectory evidence. Track 2 runs the retrieval ablations.
3. The evidence that raven-1 cites is reliable enough to trust without rereading the trajectory.

## Data

- 200 to 300 Phoenix traces, each with human labels on the questions in
  [`src/questions.py`](../src/questions.py).
- A label is a `HUMAN` annotation on the trace's root span. Its name is the question ID and its
  label is one of the question's labels. To label evidence, add the indices of the supporting
  messages to the annotation's metadata as `evidence`.
- `make datasets PROJECT=<name>` converts each trace into a list of messages in the OpenAI Chat
  Completions format. It takes the LLM span with the longest input as the history and appends that
  span's output. Check a sample against Phoenix before running models.
- Mix lengths deliberately. The interesting buckets are above 65,536 tokens, where d1.3-ultra
  can't read the whole trajectory, and above 262,144 tokens, where Jev can't.

## Questions

There are two localized questions, which one span of the trajectory can answer:
`user_frustrated` and `tool_call_failed`. There are three global questions, which need the whole
run: `agent_looped`, `tool_failure_recovery`, and `task_completed`. Each model answers all five in
one request.

## Models

| Run | Model | Context (tokens) | Reads |
| --- | --- | --- | --- |
| `raven-1` | `langchain/raven-1:free` | 5,000,000 | message list |
| `jev-1.14` | `typesafe/jev-1.14` | 262,144 | transcript |
| `jev-1.16` (optional) | `typesafe/jev-1.16` | 262,144 | transcript |
| `gemini-decision-2` | `google/gemini-decision-2` | 262,144 | transcript |
| `luna` | `openai/gpt-6-luna-decisions` | 1,050,000 | transcript |
| `d1.3-ultra` | `liquid/d1.3-ultra` | 65,536 | transcript |
| `haiku-5.5` | `claude-haiku-5-5`, effort `high` | 1,000,000 | transcript |
| `sonnet-5.5` | `claude-sonnet-5-5`, effort `high` | 1,000,000 | transcript |
| `opus-5.5` | `claude-opus-5-5`, effort `high` | 1,000,000 | transcript |

- raven-1 reads the message list so that its evidence paths point at messages. The other decision
  models read a transcript in which each message is headed by its index. To test whether the
  format matters, run a model with `ARGS="--state-format messages"`.
- By default, a trajectory longer than a model's context is recorded as unanswered
  (`context_exceeded`). The provider decides what is too long: a trajectory is skipped without a call only when
  its estimated length is over 1.5 times the context, and otherwise a context error from the provider marks it.
  `input.too_long_by` records which. `ARGS="--fit truncate"` runs the model again on the opening and as much of
  the end as fits, under the name `<model>-truncated`. Truncation is also Track 2's baseline.
- Length groups use four characters per token, a measure that is the same for every model. Cost uses the
  tokens each provider reported.
- Haiku 5.5 and Sonnet 5.5 are the cheaper judges a team would use instead of a decision model. They run with
  the same prompt and effort as Opus 5.5.
- Under [the stress tests' ground rules](stress-tests.md#ground-rules), Opus 5.5 and Sonnet 5.5 are no longer run:
  they cost too much to evaluate every trace. Their TRAIL results stay as a ceiling. They are out of
  `DEFAULT_MODELS` and run only when named.
- Opus 5.5 reports a confidence for its label. The other labels share the rest of the probability
  evenly. Its refusals count as unanswered, because server-side fallbacks are turned off so that
  every answer comes from Opus 5.5.
- The plan names Jev 1.14, so the default run uses it. Jev 1.16 is newer and half the price; run
  `MODELS=jev-1.16` to see whether the upgrade changes the comparison.
- Gemini Decision 2 and GPT-6 Luna Decisions are the Google and OpenAI decision models. Luna is
  the only one besides raven-1 whose context holds a 1M-token trajectory.

## Metrics

- **Score.** Each question is scored as in the raven-1 report: balanced accuracy for yes/no
  questions and macro-F1 for choice questions. The score is the mean over questions. `score`
  counts unanswered pairs as wrong, and `score_common` uses only the pairs that every run answered.
  The 95% interval resamples whole trajectories.
- **Ranking.** `auroc` is the one-vs-rest AUROC of each label's probability, averaged over labels
  and then over questions, on answered pairs. A yes/no question's AUROC is that of the probability
  of "true". It shows whether a model ranks trajectories well even when its 0.5 cutoff is off,
  which balanced accuracy can't.
- **Calibration.** Expected calibration error over 10 bins of the chosen label's probability, a
  multi-class Brier score, and reliability bins in `calibration_bins.csv`. `ece_refit` is the
  calibration error after Platt scaling, fitted on one half of the trajectories and applied to the
  other, both ways. A large `ece` with a small `ece_refit` means a cheap correction fixes the
  probabilities, so they can still drive a cascade.
- **Evidence.** For answers with labelled evidence, `precision` is the share of cited messages that
  are in the labelled set, and `recall` is the share of labelled messages that were cited. This
  measures where a model looked, not whether the cited text supports the answer. A judged check of
  support is future work.
- **Paired comparisons.** `pairwise.csv` compares raven-1 with every other run, and every run
  with Opus 5.5, on the pairs both answered. The difference and the share (one score divided by the other) have
  95% intervals from paired resamples of whole trajectories. Against Opus 5.5, `claim` tests the 0.9 share that
  LangChain reports; see [the analysis plan](analysis-plan.md). `skill_share` is the same ratio with both scores
  measured from `chance_score`, the score of always giving each question's most common label, because balanced
  accuracy can't fall below 0.5 and a plain ratio flatters the weaker model.
- **By length.** `pairwise_by_length.csv` repeats the comparison with Opus 5.5 inside each length group.
  `length_trend.csv` tests whether a run's share is higher on traces of 64,000 tokens or more than on shorter ones,
  resampling each group on its own. Long traces also differ in kind, so these describe; the position test controls
  for everything but length.
- **Cost.** `cost_per_1k_traces` is what the provider billed. `list_cost_per_1k_traces` prices every
  answered call at list prices from the reported tokens, so a free tier such as raven-1's until 2027-01-01 doesn't
  hide its price.
- **Repeatability.** `repeatability.csv` gives how often a rerun with `--tag repeat` gives the same label.
- **Cascade.** A simulation that keeps a decision model's answer when its probability is at or
  above a threshold and otherwise uses Opus 5.5's answer. A trajectory with any escalated answer
  costs one Opus call.
- **Buckets.** Every table can be cut by trajectory length (`by_length.csv`) and question scope
  (`by_scope.csv`).

## Position test

The position test asks whether a model still finds an event when it sits at a given depth in a
long trajectory. It needs no labels beyond the main set.

- **Needles.** Short labelled trajectories, at most half the shortest target length. Forty have
  something to report on a test question and forty have nothing, so the test measures false alarms
  as well as hits.
- **Padding.** Other labelled trajectories with the clean answer to every test question, joined
  before and after the needle. Each joined trajectory keeps only the first system message, and
  tool call IDs get a per-segment prefix.
- **Questions.** Only those with a `clean_label` in [`src/questions.py`](../src/questions.py):
  frustration, tool failure, looping, and recovery. Their answer about the padded trajectory is
  the needle's answer. "Task completed" has no such answer, so it is left out.
- **Grid.** Each needle on its own, then padded to about 16k, 48k, 200k, and 800k tokens, each just
  under a context tier. At each length the needle goes at depths 0, 0.25, 0.5, 0.75, and 1, the
  share of the padding before it. The padding for one needle and length is the same at every depth,
  so only the split changes. `realized_depth` records the split actually achieved.
- **Measures.** On answered pairs: the hit rate on needles with something to report, the false
  alarm rate on needles with nothing, and accuracy. Coverage says how many pairs were answered. The 95% intervals
  resample whole needles, because answers about one needle at different depths move together. With 40 needles of
  each kind, the default, a hit rate of 0.75 has an interval of about ±0.13.

The joined trajectories read as one agent handling several tickets in a row. That is realistic for
long-running agents, but it is not how the needles were first recorded.

## Speed probe

Neither OpenRouter nor Anthropic publishes speed for the models in the study, so
[`src/speed.py`](../src/speed.py) measures it.

- **Trajectories.** Synthetic: a support agent that searches and reads records, with seeded random
  text. Three at each of about 10k, 50k and 200k tokens. Each one is different, so a provider's
  prompt cache can't make a repeat fast. The answers are not scored.
- **Measure.** Wall-clock seconds from the first request to the last for all five questions, which
  is two requests for a decision model and one for a Claude judge. One trajectory at a time per
  model. The probe also records the tokens each model bills, which give the Claude judges' real
  output tokens.
- **Limits.** Three trajectories per length give a median, not a distribution. Speed depends on the
  provider's load at the time, so the probe records when it ran. The main run records `latency_s`
  for every call too, which gives the fuller picture.

## TRAIL suite

[TRAIL][trail] is Patronus AI's public benchmark of 148 agent traces with expert labels: 117
GAIA runs of the OpenDeepResearch agent on o3-mini and 31 SWE-Bench Lite runs of a CodeAct agent
on Claude 3.7 Sonnet. Its labels give a first real comparison before the Phoenix labels exist. It
is reported on its own and never pooled with the main set.

- **Questions.** TRAIL labels errors from its taxonomy, not the main study's questions, so the
  suite asks its own ten questions (`TRAIL_QUESTIONS` in
  [`src/questions.py`](../src/questions.py)), worded after the taxonomy. A question is `true` when
  the trace has at least one error in its categories (`QUESTION_CATEGORIES` in
  [`src/trail.py`](../src/trail.py)). Incorrect Problem Identification has no question.
- **Why not the main questions.** Only two map at all, and neither maps cleanly.
  `trail_execution_error` is closest to `tool_call_failed`, but TRAIL counts only system
  failures, such as a 403, a 404 or a timeout, so a code error that the agent caused is `false`
  there and `true` in the main study. `trail_resource_abuse` is closest to `agent_looped`, but it
  counts any excessive tool use, not only three repeats without progress. TRAIL traces have no
  human user, so `user_frustrated` has no counterpart, and TRAIL has no label for whether the task
  was done.
- **Negatives.** A `false` label means the annotators marked no error of that kind. They went
  through every LLM and tool span, so that is a real negative, but missed errors count against
  the models. The card's agreement figure is the share of spans changed in review (about 5%), not
  an agreement statistic between annotators.
- **Messages.** The importer replays each agent's LLM calls in order. Each call adds only the
  messages it hasn't sent before, then its output. Tool calls returned outside the content are
  written into it, and sub-agents' messages are named `subagent_<n>`. The median trace is about
  13k tokens, and the longest is about 139k. TRAIL's paper fed models the raw span JSON, which is
  far longer, so its leaderboard numbers are not comparable with these.
- **Evidence.** An error's span maps to that LLM call's output, or for a tool span, to the call
  and the result its agent read next. The latest earlier message that contains the start of the
  annotator's evidence quote is added too. Annotators often quote the input that misled the call,
  and about a third of the quotes are paraphrases that match no message.
- **Bias.** The SWE-Bench traces come from a Claude model and were prompted to make errors, so
  check the Claude judges there separately for self-preference. Prevalence runs from 21 of 148
  traces (`trail_execution_error`) to 84 (`trail_hallucination`), so the rarest question has wide
  intervals.
- **Terms.** TRAIL may not be reshared outside a gated or private place, and may not train
  systems that automate evaluation. `data/trail/` stays local. Only aggregate scores, as in
  `analysis/trail/`, may be published.

[trail]: https://huggingface.co/datasets/PatronusAI/TRAIL

## Projection suite

[`src/projection.py`](../src/projection.py) runs E0 and E4 of the
[projection evaluation plan](https://claude.ai/artifact/46FFoegP3a7GrseBpoLGko), which tests how well
raven-1's projection step finds the messages a decision depends on.

- **Topics.** A synthetic support agent, as in the speed probe, with events planted at step
  boundaries: a failed tool call, a frustrated user message, a failure and a later successful
  retry, or a tool call repeated three times (or twice, as a near miss). Each topic knows exactly
  which messages settle each answer.
  - **Vocabulary:** the agent's own text uses no word that a question or a decoy uses, so the only
    cues are the ones a topic plants.
  - **Storage:** thirty clean haystacks, ten at each length, are stored once. Each topic is rebuilt
    from its recipe when it is asked.
- **E0** has 30 topics at 16k and 128k tokens. It runs them twice to measure repeatability, and
  asks the target question alone, with the study's five, and with ten.
- **E4** is a grid of length (16k, 128k, 1M), depth, wording (verbatim, paraphrased, no shared
  words), distance between the parts of an event, and decoys (0, 1 or 5). It also has negatives
  that hold only decoys. 5M tokens waits for the 1M results.
- **Scoring.** raven-1's cited messages are matched against the planted ones:
  - hit, decisive recall, and complete recall (every part found);
  - reciprocal rank and nDCG@10 by its evidence scores, computed with ir_measures;
  - accuracy.

  Intervals resample whole haystacks. A logistic model with errors clustered by haystack gives
  each factor's odds ratio for complete recall.
- **Other models.** E4 runs on any model, as stress 4 of [the stress tests](stress-tests.md).
  Each model's results sit in their own folder, and every table carries a `run` column. A topic
  longer than a model's window counts as unanswered. For models that cite no messages the
  evidence measures are blank, so they are compared on accuracy and false alarms alone.
- **Limits.** These are citations, the end of projection after filtering, so they measure what
  raven-1 shows, not everything it read. Synthetic events can be easier to spot than real ones;
  the plan's checks on real traces come later.

## Questions to answer

- Where does accuracy fall off: on long trajectories, on global questions, or on both?
- Are the probabilities calibrated well enough to drive a cascade, or after a cheap refit?
- Does a model miss events in the middle of a long trajectory, and does padding alone make it
  raise false alarms?
- How often does the cited evidence point at the labelled messages?
