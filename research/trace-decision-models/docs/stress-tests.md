# Stress-testing trajectory evaluators

A trajectory evaluator, which LangChain calls a trajectory model, reads an agent's whole run and
answers questions about it: did a tool call fail, did the agent loop, did it recover. Two demands
follow from the job:

- **Long context.** Agent runs reach hundreds of thousands of tokens, and some reach millions. An
  evaluator that can't take in the whole run, or loses track of it, answers from part of the
  evidence.
- **Low cost.** To be useful it runs on every trace, not a sample, so its price per trace sets
  whether it can be used at all.

This study stress-tests cheap evaluators against both demands and finds where each one's answers
break. Results are in the [summary report][report], with the detail on the [dashboard][dashboard]
and the dated log in [`findings.csv`](findings.csv).

[report]: https://claude.ai/artifact/8MQ9EmynMzgewtBJsr93gV
[dashboard]: https://claude.ai/artifact/6jm5PhthaKeLiYEz9CPvAU

## The question

For each length of trace, which cheap evaluator gets the most answers right per dollar, and at what
length does each one break? The premise says that answering well needs a long window. The study
tests that premise as well as the models: a cheap model that reads the trace in pieces is the
baseline every long-window model has to beat.

## Four designs

| Design | Models | How it handles length | Cost as traces grow | Where it should break |
| --- | --- | --- | --- | --- |
| Read everything | Haiku 5.5 | Reads every token, up to 1M | $0.10 per million tokens up to 100k, then $0.50 for the whole request | Price past 100k; attention spread thin over a long input |
| Fixed window | Jev 1.14, Gemini Decision 2, GPT-6 Luna, d1.3-ultra | Reads every token, up to its window (64k to 1.05M) | A small fraction of an LLM's rate per token | A trace past the window can't be read at all |
| Retrieve, then read | raven-1 | Picks the messages that look relevant, then answers from those; takes up to 5M | Nearly flat: a fee a request plus a small rate per token | Evidence the picker misses never reaches the answer |
| Split and combine (baseline, to build) | Jev 1.14 on pieces of the trace | Cuts the trace into windows, asks about each, and says yes if any piece does | Grows with every token, at Jev's rate | Events whose parts fall in different pieces, such as a loop, or a failure and its later recovery |

Cutting the trace down to its opening and end is cheaper still. It already runs as
`--fit truncate` on the main suite, and serves as the floor.

A fifth design, **investigate**, indexes the trace and lets an agent search it. Examples are SAFARI's read-and-search
agent and TraceWatch's step overview plus SQL. On a frontier model it fails the cost premise. TraceWatch's Haiku 5.5
screen, at about $0.09 for a 500K-token trace, would not. It is out of this round: it is the next design to test if
the decision models fail stress 11. See [related work](related-work.md).

## Ground rules

1. **Truth comes from people or from construction, never from another model.** Scores are against
   human labels (TRAIL, the main set) or against the events planted in a synthetic trace. No model
   serves as the reference, so the study needs no expensive judge.
2. **Opus 5.5 and Sonnet 5.5 are not run again.** At $0.41 and $0.20 for a 100k-token trace they
   fail the cost premise, so they aren't candidates. Their TRAIL results, already paid for, stay in
   the report as a ceiling. Both are out of the default runs, so `make run` calls them only when
   they are named.
3. **Haiku 5.5 represents the read-everything design, up to 128k tokens.** Past 100k it bills the
   whole request at five times its rate, so E4 on it costs $6 at 128k and $44 at 900k. A run past
   128k needs a reason and its own approval.
4. **Each model is its own baseline for length.** A synthetic topic is rebuilt from the same recipe
   at every length, so a model's length penalty is its accuracy at a length minus its accuracy on
   the same recipes at 16k. No ceiling model is needed to tell a hard task from a long one.
5. **A trace a model can't read counts against it; a call that never went out doesn't.** A trace
   longer than the window is a failure of reach and is scored as one. A call lost to an
   infrastructure fault, such as running out of credit or a dropped connection, is rerun, and until
   then it is left out of both the score and the coverage.
6. **Every score comes with its cost and its length.** Results are reported per length group, never
   as one average, beside the list-price cost of a trace at that length.
7. **Freeze before running.** The questions, prompts, grid and hypotheses below are fixed before a
   model runs. Later changes are dated in [the deviations](analysis-plan.md#deviations). A held-out set shares no task
   or repository with anything used to write the prompts.
8. **Record the model that answered.** Every answer keeps the provider and model that served it. TraceWatch found
   that 15.2% of its full-context Opus 5.5 runs were silently served by Opus 4.8 after a refusal
   ([related work](related-work.md#what-this-study-adopts)).
9. **A person settles disputed labels, never a model.** False alarms are audited before they count against a model,
   along with a random sample of the negatives nobody flagged. Scores are reported on the original labels and after
   the audit.
10. **Say what a token counts.** Lengths are given as the content a model reads, with resent history merged. When
    another study's length is quoted, give its unit too: raw span JSON is about eight times longer at TRAIL's median.

## Review of the work so far

What holds, and what to change before more money is spent.

**Holds**

- Reach, cost and speed (stresses 1 to 3) are settled. They come from list prices, windows and a
  measured probe, and need no more runs.
- E4 is the right design for the premise. It varies length while holding the event, its wording
  and its depth fixed, and it knows the answer by construction. Its finding on raven-1, that events
  worded unlike the question get lost at length, is specific and can be checked on real traces.
- E0 showed that raven-1 gives the same answers when asked twice, and that batching questions is
  safe.

**Change**

1. **Drop Opus 5.5 as the yardstick.** The analysis compares every model with Opus 5.5
   (`FRONTIER_RUN` in [`analyze.py`](../src/analyze.py)), and the cascade escalates to it. Compare
   with the labels instead, pair models against Haiku 5.5, the cheapest judge, and let the cascade
   escalate to Haiku 5.5. No calls needed.
2. **Add the baselines that test the premise.** Without split-and-combine and truncation, a good
   result for a long-window model can't be told apart from what any cheap model would get. Both run
   on Jev, for about $5 for E4 at 900k.
3. **Test each window at its edge.** E4's lengths are 16k, 128k and 1M, so Jev and Gemini are
   tested only at half their window, and the 1M windows not at all, since a 1M trace overflows them.
   Add 240k, just under the 262k window, and 900k, just under 1M. 2M and 4.5M stay raven-1's alone.
4. **Use a core grid for models that cite nothing.** Decision models other than raven-1 return no
   evidence, so E4's evidence factors say little about them. The core grid keeps every kind,
   wording, depth and distance, with 0 or 5 decoys, and the negatives: 98 topics a length instead
   of 146.
5. **Separate the cutoff from the judgment.** Every model says yes far more often than errors
   occur, so balanced accuracy at a 0.5 cutoff mixes how well a model ranks traces with where its
   cutoff sits. Report AUROC, and the score at a threshold fitted on half the traces and applied to
   the other half, beside the raw score. No calls needed.
6. **Fix what counts as unanswered.** TRAIL's `score` counts the traces never sent, when the
   OpenRouter credit ran out, as wrong, which breaks rule 5. Rerun them, and score only what was
   sent.
7. **Get long real text without new labels.** TRAIL has 7 traces over 64k tokens, so it can't test
   length. Its traces can still be joined: a trace with an error as the needle, padded with traces
   that are clean on that question, gives real agent text at 64k, 240k and 900k with a known
   answer. This is the position test run on TRAIL instead of the main set. It keeps within TRAIL's
   terms: the data stays local and nothing is trained on it.
8. **Don't chase ties on TRAIL.** With 148 traces, gaps of about 0.01 between models can't be
   resolved. TRAIL answers whether models are near chance on real traces (they are), not which
   cheap model is best.
9. **Read the TRAIL length drop with care.** Opus 5.5's fall from 0.650 to 0.542 rests on 7 traces,
   and long traces differ from short ones in agent and task as well as length. It's a reason to run
   the padded test, not a finding.
10. **Run raven-1 on TRAIL after January 1, 2027.** Its paid tier starts then. The free tier's
    provider may keep prompts, which TRAIL's terms don't allow for. The run costs under $1.

Added on 2026-12-23, from [related work](related-work.md):

11. **Use LongRCA for long, real, human-labelled traces.** Stress 10 waits on labels, but LongRCA Bench already has
    them. It holds 1,140 natural failures, each with its root-cause step labelled by people.
    - LongRCA-Mini has 200 traces, 40 from each of five benchmarks. Measured: median 39k tokens, 19 traces over 128k,
      longest 332k.
    - Its SWE-bench Pro traces have a median of 104k tokens and 240 steps, with the root cause at a median 17% of the
      way in. That is an early-evidence test for raven-1, which E4 found favours late events.
    - Every trace failed, so the test is localization, not detection: does raven-1 cite, or Haiku 5.5 name, a step
      within ±5 of the root? The ceiling is the human pair agreement of 50.3% within ±5.
    - LongRCA states no licence. Keep it local, publish aggregates only, and ask its authors before publishing results.
12. **Score steps with a tolerance.** Report hits within ±5 steps, as LongRCA and Who&When do, beside exact hits. For
    each length group, report dollars per right answer (CoLFA's Cost-of-Pass) as well as cost per trace.
13. **Pair positives with clean twins.** The padded TRAIL needles (change 7) come in pairs: the same padding around a
    needle with the error, and around its clean counterpart. A model is then scored on whether the failing twin
    scores higher, and on false alarms against matched clean text. This follows TraceWatch's paired runs and Who&When
    Pro's error-injected seeds.
14. **Report TRAIL's length both ways.** As raw span JSON, 88 TRAIL traces are over 64k tokens and the longest is 2.26M.
    After merging resent history, 7 are over 64k and the longest is 139k. State this beside every TRAIL length result.

## The stress tests

| # | Stress | What it measures | Suite | Status |
| --- | --- | --- | --- | --- |
| 1 | Reach | The longest trace each model accepts | Context windows in [`models.py`](../src/models.py) | Done |
| 2 | Cost at length | Dollars per trace from 5k to 5M tokens | [`summary_data.py`](../dashboard/summary_data.py) | Done |
| 3 | Speed at length | Seconds to answer five questions at 10k, 50k and 200k tokens | [Speed probe](method.md#speed-probe) | Done |
| 4 | Finding evidence at length | Accuracy, and for raven-1 its citations, on planted events from 16k to 900k tokens | [Projection suite](method.md#projection-suite), E4 | raven-1 done at 16k, 128k and 1M |
| 5 | Does a long window help | Long-window models against split-and-combine and truncation, on the same E4 topics | E4 | To build |
| 6 | Right answers on real traces | Balanced accuracy and AUROC on TRAIL's ten error questions | [TRAIL suite](method.md#trail-suite) | Claude judges done; decision models in part; raven-1 after January 1 |
| 7 | Real text at length | TRAIL needles padded with clean TRAIL traces to 64k, 240k and 900k | [Position test](method.md#position-test), on TRAIL | To build |
| 8 | Over-flagging | False alarms on E4 negatives and TRAIL, and the score at a fitted threshold | E4, TRAIL | In part |
| 9 | Stability | The same answers when asked twice, or with more questions a request | E0 | raven-1 done |
| 10 | Long real traces, labelled | All of the above on real traces over 128k tokens, labelled by people | [Main suite](method.md#data) | Needs labels |
| 11 | Finding the root cause in real runs | Within ±5 steps of the human-labelled root, on LongRCA-Mini (39k median, up to 332k), with Who&When's Magentic-One runs as a short control | LongRCA importer, to build | Data downloaded and measured |

## Plan and budget

Costs are list prices from the study's price model, on the core grid of 98 topics a length.
Nothing here calls Opus 5.5 or Sonnet 5.5.

| Step | What | Models | Cost |
| --- | --- | --- | --- |
| 0 | Changes 1 to 6 above; add 240k and 900k to E4; build split-and-combine and the padded TRAIL test | none | $0 |
| 1 | E4 at the window edges | raven-1 at 240k and 900k | $0.28 |
| 2 | E4 on the fixed-window models | Jev 1.14 and Gemini Decision 2 at 16k, 128k and 240k; d1.3-ultra at 16k; Luna at 16k, 128k and 900k | $15.65 |
| 3 | Does a long window help, at 900k | Jev 1.14 truncated, and Jev 1.14 split and combined | $4.76 |
| 4 | E4 on the cheap judge | Haiku 5.5 at 16k and 128k | $6.50 |
| 5 | Finish TRAIL | Jev, Gemini, Luna and d1.3-ultra on the traces not yet sent; raven-1 after January 1 | under $1 |
| 6 | Real text at length | Each cheap model on 40 TRAIL needles at 64k, 240k and 900k, as far as its window reaches; Haiku 5.5 at 64k only | about $12 |
| 7 | Stability | E0 on Jev 1.14, Gemini Decision 2 and Haiku 5.5 | about $5.50 |
| 8 | Root cause in real runs | raven-1 on all 200 LongRCA-Mini traces, after January 1; Haiku 5.5 on the 169 at or under 128k | $0.18 and about $1.70 |
| | **Total** | | **about $48**, of which about $13 is Haiku 5.5 |

Steps 1 to 3 and 5 need OpenRouter credit. Anthropic billed 1.2 to 1.5 times the estimate on
earlier runs, so Haiku's share may reach $16. Labelling the main set costs people's time, not
model spend. Stratify it so that at least 100 traces are over 128k tokens. That many detect only
large drops, but a large drop is what "breaks" means here.

## Hypotheses for the next runs

Each is tested on accuracy, paired by topic or needle, with 95% intervals from resampling whole
haystacks or needles. A drop of 0.10 or more counts as breaking.

1. **Length penalty.** For each model, accuracy at the longest E4 length it can read is within 0.10
   of its accuracy on the same recipes at 16k.
2. **A long window helps.** At 900k, raven-1 and Luna each answer more topics right than Jev split
   and combined. If split-and-combine comes within 0.05 of the best for less money, a long window
   isn't needed for these questions.
3. **Global events need the whole trace.** Split-and-combine loses more on far loops and
   recoveries than on single-message events.
4. **Cost frontier.** At each length, name the models that no other model beats on both accuracy and
   cost. This one is described, not tested.
5. **Real text.** On TRAIL padded to 240k, each model's hit rate on needles with an error is within
   0.10 of its rate on the needle alone, and its false-alarm rate on clean needles rises by less
   than 0.10.
6. **Early evidence.** On LongRCA-Mini, raven-1 cites a step within ±5 of the root less often when the root sits in
   the first quarter of the trace than when it sits later. This is what E4's depth effect predicts. The result is
   reported against the 50.3% human ceiling.

## Run a stress test on another model

The projection suite runs on any model in [`models.py`](../src/models.py). Results go in
`results/projection/<model>/`, and `make projection-analyze` writes every table with a leading
`run` column. A trace longer than the model's window is recorded as unanswered, without a call.
Models that cite no messages (Jev, Gemini, Luna and d1.3-ultra) get blank evidence measures, so
compare them on right answers.

```sh
make projection-run CONDITIONS=e4 MODEL=jev-1.14
make projection-analyze
```

## Where the earlier framing fits

The study began as a test of raven-1's launch claim, 90% of Opus 5.5's accuracy at 1/450 of the
cost, which [the method](method.md#claims-under-test) and the [analysis plan](analysis-plan.md)
still set out for the main labelled set. Under the ground rules it is no longer the headline. Its
cost half is stress 2. Its accuracy half can be read from the TRAIL results Opus 5.5 already has,
and from the main set once it is labelled.
