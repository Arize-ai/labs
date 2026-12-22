# How long a trace can a cheap evaluator read?

Agent runs reach hundreds of thousands of tokens, and an evaluator has to read every one of them for a fraction of a cent. We stress-tested LLM judges, decision models and LangChain's raven-1 on both demands.

Dec 22, 2026 · By [Mikyo King](https://labs.arize.com/pr-preview/pr-23/team/mikyo-king.md) · 5 min read

**In this post**

1. [Three ways to read a long trajectory](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#three-ways-to-read-a-long-trajectory)
2. [How we tested](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#how-we-tested)
3. [Reach and cost](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#reach-and-cost)
4. [Accuracy on real traces: no one is good yet](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#accuracy-on-real-traces-no-one-is-good-yet)
5. [Finding the evidence at length](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#finding-the-evidence-at-length)
6. [Stability](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#stability)
7. [What we don’t know yet](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#what-we-dont-know-yet)
8. [Takeaways](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#takeaways)
9. [Method and limits](https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.md#method-and-limits)

A trajectory evaluator reads an agent’s whole run and says whether something went wrong: a failed tool call, a loop, a made-up answer. LangChain calls this a trajectory model. To be useful, it has to do two hard things at once. It has to read long traces, because agent runs reach hundreds of thousands of tokens. And it has to be cheap, because it runs on every trace, not on a sample.

We stress-tested three kinds of evaluator against both demands, to find where each one breaks rather than to crown one.

## Three ways to read a long trajectory

- **Read everything.** An LLM judge, such as Claude Haiku 5.5, gets the whole trace in its prompt and reads every message. It can catch an error however it’s worded, but it pays for every token, and its window ends at 1M tokens.
- **Fixed window.** Decision models such as Jev 1.14, Gemini Decision 2, GPT-6 Luna and d1.3-ultra return a yes or no with a probability, and bill for input only. They’re cheap, but a trace longer than the window, 65k to 1.05M tokens, can’t be judged at all.
- **Retrieve, then read.** raven-1 first picks the messages that look relevant to the question, then answers from those alone. That lets it take traces of up to 5M tokens for a fraction of a cent, but it can’t see an event it didn’t pick.

There’s a fourth option every long-window model has to beat: cut the trace into pieces, ask a cheap model about each one, and say yes if any piece does. If that works as well, a long window isn’t needed at all.

## How we tested

Truth comes from people or from construction, never from another model:

- **Real traces.** [TRAIL](https://huggingface.co/datasets/PatronusAI/TRAIL) is Patronus AI’s set of 148 agent traces, from research and coding agents, in which people marked every error. Each model answered ten yes-or-no questions per trace, one for each kind of error.
- **Synthetic traces.** We built agent traces of 16k, 128k and 1M tokens and planted one event in each, near the start, middle or end. We varied the event’s kind, its wording and the decoys around it. Because we planted the event, we know the right answer and the messages that prove it.

## Reach and cost

Only two of the models we tested can read a 1M-token trace: raven-1, with a 5M window, and GPT-6 Luna, with 1.05M. The Claude judges’ 1M window is just short of a 1M trace once the questions are added. Jev and Gemini stop at 262k tokens, and d1.3-ultra at 65k.

On a 100k-token trace, Opus 5.5 costs $0.41, Haiku 5.5 $0.011, Jev 1.14 $0.0042 and raven-1 $0.001. Haiku is the cheap judge to beat, but past 100k tokens it bills the whole request at five times its rate. At 1M tokens raven-1 costs $0.0016 a trace and Luna $0.10.

## Accuracy on real traces: no one is good yet

On TRAIL the best models score about 0.64, where 0.5 is guessing and 1 is perfect: Sonnet 5.5 0.643, Opus 5.5 0.641, Haiku 5.5 0.614. On the traces both answered, Jev 1.14 is within 0.007 of Opus 5.5 at about a hundredth of the price. Gemini Decision 2 and Luna are also within the margin of error.

Every model says an error happened far more often than one did. Errors are there in 35% of the questions, but Opus 5.5 says yes to 53% and Jev 1.14 to 64%.

There’s a hint that length hurts even models that read every message. Opus 5.5 scores 0.650 on traces under 16k tokens and 0.542 on traces over 64k. But TRAIL has only 7 traces over 64k, so treat this as a warning, not a result.

## Finding the evidence at length

On the synthetic traces, raven-1 found 68% of planted events at 16k tokens, 48% at 128k and 37% at 1M.

What decides it is wording. A tool failure that uses the question’s words (“Tool call failed”) was answered right every time, even at 1M tokens. The same failure worded with none of them (“Upstream unavailable; nothing came back”) was answered right 9 times out of 9 at 16k, 3 out of 9 at 128k and never at 1M. Events spread over several messages fared worst: a loop of repeated calls was found 18 times out of 18 at 16k and never at 1M.

When raven-1 misses the event, it answers as if nothing happened. At 1M tokens, all 41 of its wrong answers came from a missed event, and none from misreading one it found. It raised no false alarms on the 42 traces with nothing planted.

## Stability

Asked the same 114 questions twice, raven-1 gave the same answer every time, and cited messages that overlapped 97%. Asking ten questions in one request, rather than one, made no measurable difference.

## What we don’t know yet

- **Does a long window help?** We haven’t yet tested a cheap model reading the trace in pieces at 900k tokens against raven-1 and Luna. This is the result that tests the premise itself.
- **Real text at length.** No labelled set of long real trajectories exists, so for now we’re padding TRAIL traces to 64k, 240k and 900k.
- **raven-1 on TRAIL.** It waits for raven-1’s paid tier on January 1, 2027.

## Takeaways

## Method and limits

## Cite this post

> King, Mikyo. (Dec 2026). How long a trace can a cheap evaluator read? Arize Labs. https\://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress.

Or in BibTeX:

```bibtex
@article{king2026trajectory-evaluators-under-stress,
  title   = {How long a trace can a cheap evaluator read?},
  author  = {King, Mikyo},
  journal = {Arize Labs},
  year    = {2026},
  month   = {Dec},
  url     = {https://labs.arize.com/pr-preview/pr-23/blog/trajectory-evaluators-under-stress}
}
```

Tags: [evals](https://labs.arize.com/pr-preview/pr-23/blog/tags/evals), [agents](https://labs.arize.com/pr-preview/pr-23/blog/tags/agents), [decision-models](https://labs.arize.com/pr-preview/pr-23/blog/tags/decision-models), [long-context](https://labs.arize.com/pr-preview/pr-23/blog/tags/long-context)
