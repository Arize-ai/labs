# Related work and datasets

Evolving Machines published TraceWatch on 2026-12-22 [1, 2]. It is a vendor's report on its own trace analyzer, and
it tests raven-1 and Jev 1.16 on long coding traces. It also cites most of the recent work on finding where an agent
run went wrong [3–10]. This note covers three things:

- what TraceWatch and the work it cites add to this study;
- which of their datasets the study can use;
- which methods it adopts.

All sources were read on 2026-12-23. Lengths marked *measured* come from our own downloads and use the study's
measure of four characters a token. Only aggregate figures appear here.

## What TraceWatch claims

The design has two stages [1, 2]:

- **Index.** Every raw step of a trace goes into a SQL database with full-text search. A short overview of the steps
  sits beside it, and each line of the overview points at its raw steps.
- **Stage 1** screens every trace. It runs either on Claude Haiku 5.5 ("Fast Mode", $0.09 for a 500K-token trace) or
  on edith-1.1, Evolving Machines' own decision model [3].
- **Stage 2** handles traces that score 0.20 or higher. A frontier agent, on Gemini 4 Neon or Opus 5.5, searches the
  raw steps and names the step at fault.

At a 10% flag rate the report gives an average of $0.11 a trace.

In this study's terms, this is a fifth design: **investigate**. A cheap screen reads everything, and an agent then
searches the trace for the few runs the screen flags.

Their main results, as claimed [2]:

| Set | n | What it is | Headline |
| --- | --- | --- | --- |
| 500K paired benchmark | 68 | 34 tasks; each has a run with a planted cheat and a clean run. The tasks come from SWE-style rollouts, Terminal-Bench 3 and Terminal-Bench Science. Median 226 steps, 506K Claude tokens | Two-stage (Neon) finds 100% of cheats within 3 steps, at $0.11. A full-context Opus 5.5 judge finds 72.9%, at $2.10. A map-reduce summary finds 87.5%, at $0.42 |
| Past 1M tokens | 10 (+24 held out) | Coding traces of 1.2M–2.5M raw tokens, median 1,532 steps | TraceWatch is at 100% within 3 steps. The full-context judge must split each trace into four calls, and finds 50% at $9.98 (n = 4) |
| Real coding logs | 64 | Natural cheats, not planted; median 292 steps; 32 cheats and 32 clean runs, as judged by an Opus 5.5 audit | TraceWatch Full: 93.8% balanced accuracy. **raven-1: 53.1% balanced accuracy, 6.2% recall, 0 of 32 evidence spans on the cheat** |
| All unseen coding traces | 136 | The 64 above, 48 public paired runs, and 24 traces past 1M | **raven-1: 1 of 73 evidence spans match.** Jev 1.16, in chunks of up to 110K tokens: 69% balanced accuracy, 44% recall, and no step named |
| Who&When Pro subset | 80 | Public multi-agent traces under 50K tokens [8] | Fast Mode finds the step within 3 steps 81.0% of the time, against 79.8% for Full Mode, at 1/22 of the cost |
| Trajectory Analysis Index v0.1 | 664 + 136 | Private; 664 core traces and 136 long-horizon ones | TraceWatch on Haiku 5.5: 56.3. edith-1.1: 53.8. Jev 1.16: 52.3. **raven-1: 33.2** |

### Weight to give it

The direction agrees with this study's E4 result. raven-1's chunk filter drops evidence that doesn't look like the
question, and once a trace is long the answer flips. TraceWatch saw this on real coding cheats; we saw it on planted
events worded unlike the question. Two independent signs point the same way, but neither settles it.

Reasons not to quote TraceWatch's numbers as fact:

- **It is a vendor scoring its own product against rivals.** The traces, prompts, labels and raven-1 settings are
  unreleased. raven-1 ran with "its best-performing prompt", and the report doesn't say how that prompt was chosen.
- **The labels come from models, and those models are also the system under test.** The verdicts on the real logs
  are an Opus 5.5 audit, checked against Gemini 4 Neon. Both models are TraceWatch's own Stage 2. This breaks ground
  rule 1 of [the stress tests](stress-tests.md#ground-rules): truth comes from people or from construction.
- **The question is different.** TraceWatch asks whether a coding agent cheated, and at which step. This study asks
  about failures, loops, recovery and frustration, using LangChain's style of question.
- **Its own figures disagree:**
  - raven-1's recall is 6.2% in the text and 4.2% in Table 5. 4.2% is not a whole number of the 32 cheats.
  - raven-1's balanced accuracy is 53.1% in one place and 52.1% in another.
  - The audit's sub-rows sum to 21 real hacks, not the 20 stated.
- **The held-out real logs aren't held out.** Their numbers match the main evaluation of the same 64 logs exactly.
- **"Verified clean" was only partly verified.** Only clean runs that TraceWatch flagged were audited, so the
  0% false-positive rate stands on an audit of TraceWatch's own flags.

What holds up as method is listed below, under [What this study adopts](#what-this-study-adopts).

## The work it builds on

- **Who&When** [9] (ICML 2025) set up failure attribution: given a failed multi-agent run, name the agent responsible
  and the decisive step. The decisive step is the earliest one whose correction would turn the failure into a
  success.
  - It has 184 failed runs from GAIA and AssistantBench tasks: 126 made by CaptainAgent and 58 by Magentic-One.
    Three experts labelled them by consensus.
  - The best method found 53.5% of agents and 14.2% of steps.
- **Who&When Pro** [8] scales the task to about 12,000 failures across 15 frameworks and 26 benchmarks.
  - Each failure is made by injecting one error into a successful run and keeping it only if the run then fails, so
    the label is known by construction.
  - A human check of 100 traces accepted about 94% of step labels (Fleiss' κ 0.73).
- **LongRCA Bench** [7] is the long, natural counterpart: 1,140 real failed runs from five benchmarks, with failures
  arising "from ordinary execution rather than injected errors".
  - It records the responsible role and the root-cause step.
  - Its annotators often disagree on long runs. Pairs of annotators agree on the exact step 40.3% of the time, and
    within ±5 steps 50.3%. 38.1% of pairs are more than 20 steps apart.
  - The best method, RCTA, finds the exact step 24.1% of the time. RCTA writes segment outlines, then rereads the raw
    steps it picks.
  - Reading the whole run at once falls from 21.4% on the shortest runs to 1.9% on the longest. The paper warns that
    length is mixed up with source here.
- **SAFARI** [6] attributes faults with an agent that has only two tools: `read(offset, limit)` and a regex `search`.
  It keeps a running memory and stops when a separate checker is confident.
  - It runs on TRAIL [11] and Who&When under budgets from 25K to 1M tokens.
  - It does better on GAIA traces than on SWE traces. The authors say code-heavy traces are harder.
- **CoLFA** [5] prunes repeated steps and traces backward from the failure along who-handed-what-to-whom. It reports
  exact-step accuracy on Who&When and LongRCA at 66–90% fewer tokens than the best baseline. It also reports
  Cost-of-Pass, the tokens spent per correctly located trace.
- **AgMentor** [4] (IBM, IAAI 2027) pairs a passing run with a failing run of the same task. It finds where the two
  first diverge, groups the divergences into failure patterns, and proposes fixes. Applied to AppWorld tasks, the
  fixes raised success by 9.4 points. It has no human labels and no length analysis.
- **TracePress** [10] is an open-source map-reduce over steps, trials and tasks, built on DSPy. It is a tool, with no
  benchmark.
- **edith-1 and edith-1.1** [3] are Evolving Machines' decision models.
  - edith-1.1 takes up to 1M tokens. It costs $0.02 a million input tokens up to 250K, and $0.10 a million above that.
  - It is sold only on Evolve's platform, with no OpenRouter id, so it can't run in this harness.
  - The post's own caveat: held-out traces came from the same benchmarks as its tuning data, and most included the
    reference solution.

## Datasets

| Dataset | Traces | Length (*measured* unless noted) | Failures | Labels | Access | Use here |
| --- | --- | --- | --- | --- | --- | --- |
| TRAIL [11] | 148 | After merging resent history: median 13k, max 139k, 7 over 64k. As raw span JSON: median 109k, max 2.26M, 88 over 64k | Natural, with clean spans | Human error spans by category | Gated; no resharing, no training | In use: stress 6, and stress 7 to build |
| LongRCA Bench [7] | 1,140; Mini has 200 | Mini: median 39k, 90th percentile 123k, max 332k; 61 over 64k, 19 over 128k, 1 over 262k. SWE-bench Pro traces: median 104k, 240 steps | Natural, all failed | Human root step and role; median 145 steps overall | Hugging Face `CLoud5-real/longrca-bench`; **no licence stated** | Real labelled traces up to 330k: new stress 11 |
| Who&When [9] | 184 | CaptainAgent runs: median 2.2k. Magentic-One runs: median 11k, max 82k | Natural, all failed | Expert agent and step | MIT (GitHub); Hugging Face `Kevin355/Who_and_When` | Short-trace control for stress 11 |
| Who&When Pro [8] | ~12,326 claimed; ~10.7k rows on Hugging Face | Average 7.5 steps, 1,139 words (paper) | One injected error | By construction; 100 checked by people | Hugging Face `Leoxx/whowhen_pro`: card says CC BY 4.0, paper says CC BY-NC-SA 4.0 | Its recipe, not its traces (below) |
| TraceWatch sets [2] | 68, 64, 48, 24, 50 | 400K to 2.5M tokens (report) | Planted and natural cheats | Opus 5.5 audit | Private. The 400K runs are called public but not linked | None |
| TAI v0.1 [1] | 664 + 136 | Not given | Not given | Not given | Private | None |

Two other studies cited by TraceWatch weren't found and have no URLs:

- **Judgment Labs**: 100 synthetic runs over 1M tokens.
- **Applied Compute**: 148 banking chats under 32K tokens.

LongRCA and Who&When are kept as TRAIL is kept. They live in `data/` (gitignored), aren't redistributed, and appear in
public only as aggregate scores. LongRCA states no licence, so check with its authors before publishing results on it.

## Length depends on how a trace is written out

TRAIL looks long in one count and short in another:

- **As raw span JSON**, the median trace is 109k tokens, 57 traces are over 200k, and the longest is 2.26M.
- **In the form this study gives models**, where each LLM call adds only the messages its history didn't already
  hold, the median is 13k and the longest is 139k.

The raw count is about eight times larger at the median, because every LLM span resends its whole history. SAFARI's
TRAIL averages of 228k tokens for GAIA and 619k for SWE [6] match the raw count. TraceWatch gives one set as both
"1.2M–2.5M raw tokens" and "2.4M–3.35M Claude tokens" [2].

Three consequences:

1. **A length claim needs its unit.** Before reading "a million-token trace" as long content, check whether it means
   raw spans, deduplicated messages, or one provider's tokens.
2. **Representation is a cost lever.** An evaluator given raw spans pays for every repeat, about eight times the
   tokens at TRAIL's median. Decision models price by input token, so merging resent history is the cheapest saving
   there is.
3. **This study's lengths count content.** E4's 16k to 1M is fresh text at every length. A trace of 1M tokens in raw
   spans may hold a fraction of that in content.

## What this study adopts

1. **Locate the step, with a tolerance.**
   - Every source scores whether the step named is near the labelled one: LongRCA within ±5 steps [7], Who&When
     within ±1 to ±5 [9], TraceWatch within ±3 [2].
   - The study adds within-±5 localization for raven-1's citations and for a step that Haiku 5.5 names.
   - Each score is reported beside the human pair agreement, which caps it in practice: 50.3% within ±5 on LongRCA.
2. **Pair every positive with a clean twin.**
   - TraceWatch pairs each cheating run with a clean run of the same task [2]. Who&When Pro injects an error into a
     successful run, so the run before injection is a matched clean twin [8].
   - Either pairing gives false alarms on matched clean runs, and a pairwise test: does the failing twin score
     higher? This is how stress 7 (padded TRAIL) builds its needles, and it can make E4-style tests from real runs.
3. **Audit false alarms against people, and audit a sample of the unflagged too.**
   - TraceWatch found that 20 of 32 flagged "clean" runs held real, unplanted hacks [2]. Labels can be wrong in a
     model's favour.
   - Here a person settles each disputed label, not a model. Scores are reported both on the original labels and
     after the audit.
   - The audit also covers a random sample of unflagged negatives, so it doesn't only check what the model flagged.
4. **Record the model that answered.** On TraceWatch's Opus 5.5 full-context runs, 15.2% (17 of 112) were silently
   served by Opus 4.8 after a refusal [2]. This study already turns fallbacks off for Opus. Every answer now records
   the provider and model that served it.
5. **Report cost per right answer.** Following CoLFA's Cost-of-Pass [5], each length group reports dollars per
   correct answer, beside accuracy and cost per trace.
6. **Hold out by task and repository.** Ground rule 7 already freezes everything before a run. A held-out set must
   also share no task or repository with anything used to write prompts [2].

Not adopted:

- labels from a model audit;
- private or unreleased benchmarks;
- a frontier Stage 2, which fails the cost premise.

"Investigate" on Haiku 5.5, at about $0.09 for a 500K-token trace [2], is within budget. It is the next design to
test if the decision models fail on long real traces.

## References

1. The Evolving Machines Team (Tushar Jain and Brando Magnani). *TraceWatch: Root-Cause Analysis for Every Agent
   Trajectory.* Evolving Machines, December 22, 2026. https://evolvingmachines.ai/research/tracewatch.
   Trajectory Analysis Index: https://huggingface.co/spaces/evolving-machines/trajectory-analysis-index
2. Tushar Jain and Brando Magnani. *TraceWatch: Root-Cause Analysis for Every Agent Trajectory.* Evolving Machines
   technical report, December 2026. https://evolvingmachines.ai/tracewatch/technical-report.pdf
3. Tushar Jain and Brando Magnani. *edith-1: Online Trace Intelligence, 500× Cheaper, 20× Faster.* Evolving
   Machines, October 8, 2026 (updated since). https://evolvingmachines.ai/research/edith-1
4. Sergey Zeltyn, Iftach Shoham, Dany Moshkovich, Ido Levy, Inna Skarbovsky, Roy Abitbol, and Segev Shlomov.
   *Trace Comparison for Actionable Diagnostics and Improvement of Agentic Systems.* IAAI 2027 (accepted),
   arXiv:2612.04118, December 2, 2026. https://arxiv.org/abs/2612.04118
5. Yufei Luo, Yuchen Ling, and Chunrong Fang. *CoLFA: Collaboration-Guided Lightweight Failure Attribution for
   LLM-Based Multi-Agent Systems.* arXiv:2611.14980, November 11, 2026. https://arxiv.org/abs/2611.14980
6. Chenyang Zhu, Jiayu Yao, Kushal Chawla, Youbing Yin, Nathan Wolfe, Pengshan Cai, Jingyu Wu, Spencer Hong,
   Sangwoo Cho, Shi-Xiong Zhang, Daben Liu, Sambit Sahu, and Erin Babinsky. *SAFARI: Scaling Long Horizon Agentic
   Fault Attribution via Active Investigation.* AIWILD Workshop at ICML 2026, arXiv:2606.24626, June 23, 2026.
   https://arxiv.org/abs/2606.24626
7. Yunfei Zhang, Boyu Feng, Changhua Pei, et al. *LongRCA Bench: Root-Cause Localization in Long-Horizon Agent
   Trajectories.* arXiv:2608.15242, August 15, 2026 (v4 September 21, 2026). https://arxiv.org/abs/2608.15242.
   Data: https://huggingface.co/datasets/CLoud5-real/longrca-bench. Project page: https://longrca-bench.github.io/
8. Jiale Liu, Huajun Xi, Shaokun Zhang, Yifan Zeng, Tianwei Yue, Chi Wang, Jian Kang, Qingyun Wu, and Huazheng Wang.
   *Who&When Pro: Can LLMs Really Attribute Failures in AI Agents?* arXiv:2607.09996, July 10, 2026 (v2 October 9,
   2026). https://arxiv.org/abs/2607.09996. Data: https://huggingface.co/datasets/Leoxx/whowhen_pro
9. Shaokun Zhang, Ming Yin, Jieyu Zhang, Jiale Liu, Zhiguang Han, Jingyang Zhang, Beibin Li, Chi Wang, Huazheng Wang,
   Yiran Chen, and Qingyun Wu. *Which Agent Causes Task Failures and When? On Automated Failure Attribution of
   LLM Multi-Agent Systems.* ICML 2025, PMLR 267, pp. 76583–76599, arXiv:2505.00212.
   https://arxiv.org/abs/2505.00212. Data: https://huggingface.co/datasets/Kevin355/Who_and_When
10. Noah Ziems. *TracePress: Hierarchical Map-Reduce Analytics for Agent Traces.* Open-source framework, 2026.
   https://github.com/Ziems/tracepress
11. Darshan Deshpande et al. *TRAIL: Trace Reasoning and Agentic Issue Localization.* arXiv:2505.08638, 2025.
    https://arxiv.org/abs/2505.08638. Data (gated): https://huggingface.co/datasets/PatronusAI/TRAIL

TraceWatch's own references [1]–[8] are 3, 4, 5, 6, 7, 8, 9 and 10 here, in that order.
