# How raven-1 works: background

LangChain released raven-1 on December 16, 2026. This note covers how it is built, what it costs, and what
LangChain has and hasn't disclosed. It then lists what this study's own runs show about each part.

Sources, all read on 2026-12-21:

- [How we built raven-1][report], the technical report (Nick Hollon and Eugene Yurtsev).
- [raven-1: evaluating agent trajectories][launch], the launch post (Ankush Gola, Eugene Yurtsev and Nick Hollon).
- [raven-1 on OpenRouter][or-docs] and [on the LangSmith gateway][gw-docs], the API docs.
- The [OpenRouter Decisions guide][decisions], and the model listings on [OpenRouter][or-model] and
  [Vercel AI Gateway][vercel].

Each statement below is marked with where it comes from:

- **Report**, **launch** or **docs**: what LangChain says.
- **Ours**: what this study measured.
- **Inference**: our reading, not stated anywhere.

[report]: https://langchain.com/blog/how-we-built-raven-1-million-token-trajectories
[launch]: https://www.langchain.com/blog/raven-1-evaluating-agent-trajectories
[or-docs]: https://docs.langchain.com/langsmith/trajectory-model-openrouter
[gw-docs]: https://docs.langchain.com/langsmith/trajectory-model-llm-gateway
[decisions]: https://openrouter.ai/docs/guides/features/decisions
[or-model]: https://openrouter.ai/langchain/raven-1
[vercel]: https://vercel.com/ai-gateway/models/langchain/raven-1.md

## What kind of model it is

raven-1 is a decision model. A decision model takes a state and typed questions and returns typed answers
with probabilities. It writes no prose and bills almost entirely for input tokens. Jev, Gemini Decision 2,
GPT-6 Luna Decisions and d1.3-ultra are decision models too, served on the same OpenRouter
`/api/v1/decisions` endpoint (docs).

LangChain calls raven-1 a *trajectory model*: a decision model built for agent runs (launch). Its argument
is that general decision models read a trajectory as flat text, so when a run is longer than their window,
truncation can cut out the part that matters. raven-1 accepts trajectories of up to 5 million tokens
(report, docs).

In this study's terms, raven-1 is the **retrieve, then read** design (see [the stress tests](stress-tests.md)).

## The pipeline

```
trajectory (up to 5M tokens) + questions (1 to 10)
        │
        ▼
┌──────────────────────────────┐   reads every token, cheaply
│ 1. Projection                │   70M-parameter model
│    split into 128-token      │   scores each chunk against each question
│    chunks, score, select     │   keeps the top chunks per question, in order,
└──────────────────────────────┘   until the reader's budget is full
        │  projection: a compressed view
        ▼
┌──────────────────────────────┐   reads only the projection
│ 2. Decision                  │   Qwen3.6-35B-A3B MoE, 8 of 40 layers removed
│    answer every question     │   one pass; trajectory KV cache shared by all questions
│    and cite evidence         │
└──────────────────────────────┘
        │
        ▼
answers (probabilities) + evidence (paths into the original state)
```

The report describes the design as separating two jobs: *finding* the relevant parts of a trajectory, and
*reasoning* about them. A cheap model does the first job over every token. An expensive model does the
second job over the projection only (report).

### Stage 1: projection

What LangChain says (report):

- A model with about 70M parameters reads the whole trajectory in 128-token chunks and scores each chunk
  against the evaluation questions.
- The token budget is what remains of the decision model's context after the system prompt and questions.
- Selection goes question by question. Each question gets its highest-scoring chunks, kept in their
  original order, and this repeats until the budget is full.
- In one worked example, a trajectory of 23,300 tokens became a projection of 1,400. For one question the
  projection kept user messages; for another it kept tool calls and test results.
- LangChain tried two other designs first, and reports no numbers for either:
  - *Smart deterministic preprocessing*: excerpts from the start and end of each message, widened to fill
    the window.
  - *A 0.8B Qwen fine-tuned to write a JSON extraction program.* It beat the preprocessing, but it decided
    what to keep without seeing the trajectory. Projection fixes that: the projector reads every chunk.
- Projection's cost grows with the length of the trajectory.

Not disclosed:

- The projector's architecture: whether it is a cross-encoder, a bi-encoder or a classifier head.
- What it was trained on, and where its relevance labels came from.
- The decision model's context window, which sets the projection budget.
- Whether projection runs when a trajectory already fits the budget.
- Whether the chunks overlap, or respect message boundaries.

### Stage 2: decision

What LangChain says (report):

- **The base model** is Qwen3.6-35B-A3B, a mixture-of-experts model with 35B parameters of which about 3B
  are active per token. LangChain removed 8 of its 40 layers, trading some quality for less compute per token.
- **Routing** uses 4 experts per token for trajectory tokens and 8 for question tokens. The question
  tokens are few, so they get more compute each.
- **Questions** are all answered in one request. The trajectory's KV cache is computed once and shared by
  every question.
- **Training data** is 385,200 question-answer pairs:
  - 83% from NVIDIA's public Open-SWE-Traces and Nemotron-SFT-Agentic-v4 (coding and non-coding agent runs);
  - 13% synthetic questions over real and synthetic documents;
  - 4% from public classification datasets.

  The non-trajectory data was included on purpose. The launch post says no customer traces were used.
- **Training method**: the report says LangChain "distilled a larger open reasoning model" into the MoE.

Not disclosed:

- The teacher model.
- How the labels were made: by the teacher, by people, or by both.
- Whether any RL was used.
- How the probabilities are read out.

### Evidence

Each answer can carry a list of evidence passages. A passage has the excerpt's `text`, a `score` (higher
means stronger evidence), and `sources` that locate it in the input. A source is a message index, a
content block and, for tool calls, a path inside the arguments, such as `["args", "destination"]`. Text
sources add half-open offsets in Unicode code points. OpenRouter rewrites sources into a JSONPath-style
`path` and keeps LangChain's originals in `native_sources` (docs, report).

Citations point into the original trajectory, even though the decision model read only the compressed
view (report). LangChain doesn't explain how passages are mapped back. On LangChain's benchmark, 74.8% of
returned evidence spans matched the reference evidence. The matching rule isn't given (report).

## Interface

All of the following comes from the docs.

- **Input**: `state` plus `questions`. Five input formats are detected from the state's shape:
  - LangSmith messages;
  - OpenAI Chat Completions;
  - OpenAI Responses;
  - Anthropic Messages;
  - ATIF.

  Every format is converted to LangSmith messages before raven-1 reads it.
  - Images in human and tool messages appear as `[image]`; images in ai messages are dropped.
  - Audio, video and file blocks are not shown to the model.
  - Messages with role `unknown` are not shown.
  - Subagent trajectories in ATIF are ignored.
- **Questions**: 1 to 10 per request, each at most 500 tokens. Three types:
  - `noul`: yes or no;
  - `choice`: 2 to 16 options;
  - `score`: 2 to 16 ordered levels.
- **Output**, rounded to two decimals:
  - `noul` returns the probability of yes, clamped to the range 0.01 to 0.99;
  - `choice` returns per-option probabilities, the top option and a confidence;
  - `score` returns per-level probabilities, the expected level, a confidence and a legend.

  The answers carry no projection metadata: you can't see what stage 1 kept.
- **Limits**: requests up to 40 MB (OpenRouter may set a lower limit), and trajectories up to 5M tokens.
  `output_tokens` is always 0.
- **Where it runs**:
  - The only provider is LangChain, on OpenRouter, Vercel and the LangSmith US gateway.
  - It isn't available through EU in-region routing.
  - The LangSmith gateway needs beta access.

## Cost and serving

**List price.** $0.00075 per request plus $0.0025 per million input tokens. Input tokens beyond 200,000 are
billed at one fifth of that rate (launch, docs). Here is what that comes to at several trajectory lengths
(inference, from the list price):

| Trajectory | List price per call | Share that is the per-request fee |
| --- | --- | --- |
| 16k | $0.00079 | 95% |
| 128k | $0.00107 | 70% |
| 1M | $0.00165 | 45% |
| 5M | $0.00365 | 21% |

Below about 700k tokens, the flat per-request fee is most of the bill.

**Free period.** raven-1 is free until January 1, 2027, 00:00 UTC (docs). The launch post says "until
December 31, 2026", which is the same cutoff.

**Data handling.** The sources conflict:

- The LangSmith docs say raven-1 is zero data retention (ZDR) compliant.
- Vercel's provider table lists LangChain as not ZDR.

The study treats the free tier as possibly keeping prompts. That is why raven-1 hasn't run on TRAIL
([change 10](stress-tests.md#review)).

**Serving design (report).**

- The cost target was $0.04 per million input tokens on a $4-an-hour GPU at 400 TFLOP/s. That needs about
  28,000 tokens a second averaged over billed time, or 56,000 while busy at 50% utilization.
- At 2 FLOPs per active parameter per token, that budget caps the model at about 3.6B active parameters
  at 50% utilization. That cap is why LangChain chose a 3B-active MoE and removed layers, and not a dense
  model: a dense 27B needs about seven times the budget.
- These are estimates. The report says throughput wasn't measured.
- Both models run on one GPU, scaled on Modal with memory snapshots to cut cold starts.
- The goal is the cost of a finished evaluation, including idle and startup time.

## LangChain's evaluation

All from the report.

- **Dataset**: 6 internal agents, 27 questions and 23,767 question-answer pairs. The median trajectory is
  72k tokens; the 5th percentile is 16k and the 95th is 1.6M.
- **Questions** come from patterns in LangChain's own online evals, such as "Is the user frustrated?" and
  "Did the agent call a tool that failed?"
- **Score**: each question is macro-averaged over its answer options, which gives balanced accuracy for
  yes/no questions and macro-F1 for choices. The score is the mean over the 27 questions. This study
  scores the same way.
- **Headline**:

  | Model | Score | Modeled cost per 1,000 trajectories |
  | --- | --- | --- |
  | raven-1 | 77.3 | $1.14 |
  | Opus 5.5 | 85.3 | $497 |

  77.3 / 85.3 is 91%. The cost figures give a 436-fold difference, not the 450-fold the headline claims.
- **Baselines**:
  - Standard Jev 1.14 scored 4.9 points lower at about the same cost.
  - Long-context Jev scored higher, at a higher cost.
  - d1.3-ultra scored 1.0 point higher overall.
  - The report says no configuration it tested scored higher at the same or lower cost.
- **By length**: results are shown for under 100k, 100k to 1M, and over 1M tokens, in charts only. Over 1M,
  long-context Jev and Opus 5.5 scored higher than raven-1.
- **Ablations**: none are reported. There is no run without projection, no truncation baseline and no
  sweep of the budget. So the report doesn't show how much of the result comes from the projector and how
  much from the reader. Track 2 of the [research plan][plan] exists to answer that.

[plan]: https://app.notion.com/p/43a6abf4ec3c8185b9f4fa77589f9fa7

## What this study's runs show about the architecture

These numbers come from the projection suite: synthetic support-agent trajectories with planted events,
on raven-1's free tier. The tables are in `analysis/projection/`, and the method is in
[method.md](method.md#projection-suite). They are synthetic and small, so read them as signs of the
mechanism, not as rates for real traces. Citations are the output of the whole pipeline, not of projection
alone, so these numbers measure what raven-1 shows, not what stage 1 kept.

**Retrieval is where it fails** (ours). On the E4 grid, accuracy falls from 1.00 at 16k to 0.77 at 128k and
0.67 at 1M, with 126 topics at each length. Answers that are wrong almost never cite the planted message:

| Length | Retrieval errors | Reader errors |
| --- | --- | --- |
| 128k | 28 | 1 |
| 1M | 41 | 0 |

A retrieval error is a wrong answer that didn't cite the planted message. A reader error is a wrong answer
that did cite it. So the reader rarely misreads evidence it was given. When raven-1 is wrong, it is because
the evidence never reached the reader.

**Matching depends on words** (ours, with inference). This is the clearest result in the suite. Take a
failed tool call planted with no word in common with the question:

| Length | Found |
| --- | --- |
| 16k | 9 of 9 |
| 128k | 3 of 9 |
| 1M | 0 of 9 |

At 1M, 8 of the 9 answers cited nothing. The same event worded verbatim or paraphrased was found 9 of 9
times at every length. That pattern fits a chunk scorer that matches a chunk's text against the question's
text (inference). At 16k the drop doesn't happen, which fits a trajectory short enough to need little or no
selection (inference: the report gives neither the budget nor the rule for this).

**Events in more than one place get lost** (ours, with inference). A *loop* is one tool call repeated
three times; a *recovery* is a failure followed later by a successful retry.

| Event | Hit | Complete recall |
| --- | --- | --- |
| Loop | 0.43 | 0.22 |
| Recovery | 0.18 | 0.05 |
| Frustrated user (one message) | 0.93 | 0.93 |
| Failed tool call (one message) | 0.81 | 0.81 |

- Hit means raven-1 cited at least one part of the event; complete recall means it cited every part.
- At 1M, loops were never found, and only 17% of loop answers were right.
- Recoveries were usually still answered right (0.81), even though the full evidence was almost never cited.
- Choosing chunks one at a time, by how well each matches the question, suits an event that sits in one
  place. It suits an event made of several distant parts, or of a count, less well (inference). These are
  the *global* questions the research plan expected to be hard.

**Events late in a run are found more often** (ours). An event at 90% depth was about 8 times as likely to
be fully found as one at 10% (odds ratio 7.9, 95% interval 3.6 to 17.4). The report doesn't say why. One
possibility is that the end of a trajectory is kept, or wins ties (inference).

**Decoys barely matter** (ours). Adding 1 or 5 decoy events had no detectable effect on complete recall
(odds ratios 0.81 and 0.60, both intervals include 1).

**It gives the same answer every time** (ours). Asking the same 114 questions twice gave the same label
every time. The cited evidence overlapped 97% (Jaccard), and the median probability didn't move.

**The number of questions makes no detectable difference** (ours). With 1, 5 or 10 questions per request,
decisive recall was 0.60, 0.60 and 0.57, with overlapping intervals. With more questions, each question
should get less of the projection budget (inference), but at these lengths that didn't show.

**It is fast at length** (ours). The speed probe ran 3 calls at each length:

| Length | Median time |
| --- | --- |
| 10k | 1.1 s |
| 50k | 1.3 s |
| 200k | 2.4 s |

That is slower than Jev at 10k (0.2 s) and about the same at 200k (3.0 s). Haiku 5.5 took 9.6 s at 200k.

## Independent tests

One outside test exists. Evolving Machines ran raven-1 on 64 real coding logs as part of its TraceWatch report, with
its own questions about cheating and labels from an Opus 5.5 audit. It reports:

- 53.1% balanced accuracy;
- 6.2% recall of cheats;
- 0 of 32 evidence spans on the cheat, and 1 of 73 across 136 traces.

On its private Trajectory Analysis Index, raven-1 scores 33.2, against 52.3 for Jev 1.16.

This agrees in direction with the E4 result: the chunk filter drops evidence that doesn't look like the question.
But the report is a vendor's, about a rival, on unreleased data with model-made labels, and its own figures disagree
in places. [Related work](related-work.md#weight-to-give-it) gives the details. Treat it as a sign, not a
measurement.

## What the article can and can't say

It can say:

- raven-1 is a cheap reader behind a cheaper retriever.
- The retriever reads every token, so very long runs cost little.
- When raven-1 misses, it is because the evidence never reached the reader, not because the reader
  misread it.
- In the synthetic tests, the retriever needed words in common with the question, and it struggled with
  events spread over several places.

It can't say yet:

- How large the reader's window is, or whether projection runs on short traces.
- How raven-1 compares with truncation, or with split-and-combine, at the same budget. These are steps 1 and
  2 of [the plan](stress-tests.md).
- How it does on real long traces with human labels. TRAIL waits until January 1, 2027. LongRCA-Mini, with real
  failures up to 332k tokens and human-labelled root steps, is downloaded and measured but not run (stress 11).
- Whether LangChain's score holds outside its own six agents. That is claim 1 of [the method](method.md).

Things to check before quoting:

- The 450-fold cost difference: the two cost figures give 436-fold.
- The number of agents: the launch post's chart caption says seven, the report says six.
- The 5M-token limit: the launch sample includes a 6.6M-token trajectory, and neither source reconciles the
  two.
- Data retention: LangSmith says ZDR, Vercel says no.
