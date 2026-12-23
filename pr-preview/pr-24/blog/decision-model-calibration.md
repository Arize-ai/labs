# When, if ever, are decision models confidently wrong?

At 95% confidence or higher, Luna's Decisions API was wrong on 8% to 17% of answers across three benchmarks. Jev and Gemini were rarely wrong at the same cutoff.

Dec 15, 2026 · By [Elizabeth Hutton](https://labs.arize.com/pr-preview/pr-24/team/elizabeth-hutton.md) · 13 min read

**In this post**

1. [Methodology](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#methodology)
2. [Jev and Gemini were rarely confidently wrong (unlike Luna)](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#jev-and-gemini-were-rarely-confidently-wrong-unlike-luna)
3. [Jev and Gemini were well calibrated across the full range](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#jev-and-gemini-were-well-calibrated-across-the-full-range)
4. [Does confidence fall when the questions get harder?](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#does-confidence-fall-when-the-questions-get-harder)
5. [How accurate are decision models?](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#how-accurate-are-decision-models)
6. [What do Luna’s confident errors have in common?](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#what-do-lunas-confident-errors-have-in-common)
7. [Is the problem the Decisions API, or the model underneath?](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#is-the-problem-the-decisions-api-or-the-model-underneath)
8. [So why use a decision model at all?](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#so-why-use-a-decision-model-at-all)
9. [Conclusion](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md#conclusion)

**December 23 update.** I reran the study with Jev 1.16 and Gemini Decision 2. Gemini got more answers right on every benchmark, but its 95% cutoff let more wrong answers through on ProofWriter. [Read the follow-up](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration-followup.md).

Decision models are up to 200 times faster and 440 times cheaper than traditional LLMs on classification tasks ([TypeSafe, 2026](https://typesafe.ai/blog/introducing-system-one-models-and-jev)). I’m especially excited about the claim that their probabilities are well-calibrated, meaning that when a model gives an answer a probability of 90%, it’s right about 90% of the time. If true, this would make decision models especially appealing for evaluation workflows. You could use a decision model as a first pass and forward only low-confidence responses to a more expensive judge, like a human or a reasoning model.

But LLMs are historically bad at self-reported confidence ([Xiong et al., 2024](https://arxiv.org/abs/2306.13063)). By now I’m sure we have all experienced an LLM being confidently wrong. So can decision models be confidently wrong too, or are they built different?

I’ve already published a comparison of TypeSafe’s Jev with frontier LLMs on our internal evaluation benchmarks ([Hutton, 2026](https://labs.arize.com/pr-preview/pr-24/blog/jev-llm-judge-consistency.md)) and found that Jev had similar accuracy on those tasks, at a fraction of the cost and latency.

Since then, OpenAI and Google have both released decision APIs. Little is known about how exactly the underlying models were trained. TypeSafe says Jev was trained with “Reinforcement Learning for Calibrated Decisions” ([TypeSafe, 2026](https://typesafe.ai/blog/introducing-system-one-models-and-jev)), while Luna and Gemini seem to be adapted from existing models ([OpenAI, 2026](https://openai.com/index/decisions-api/), [Google, 2026](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/)).

Given that the Google and OpenAI decision models repurpose existing LLMs, I also wondered if they might be less well calibrated than models like Jev, which have been trained with calibration in mind. This report explores these questions by comparing Jev, Luna, and Gemini decision models across three public benchmarks.

My experiments showed that Jev and Gemini were rarely confidently wrong, and their probabilities generally matched how often they were correct. Luna, on the other hand, was wrong on 8% to 17% of the answers it gave at 95% confidence or higher. Based on these results, I’m more confident in Jev and Gemini (no pun intended). For a first-pass evaluator, I would not yet rely on Luna’s probabilities.

## Methodology

I used three public benchmarks to test the models: two evaluation-focused datasets (JudgeBench and HaluBench) and one that tests multi-step reasoning (ProofWriter). The decision models were Jev 1.14.0 from TypeSafe, Gemini Decision 1 from Google, and GPT-6 Luna through OpenAI’s Decisions API. For comparison, I ran three LLMs in four configurations on the same items. I tested GPT-6 Luna with reasoning off and with high reasoning, and ran GPT-6.1 Sol and Claude Opus 5.5 with high reasoning.

| Benchmark | Task | Size |
| - | - | - |
| [ProofWriter](https://huggingface.co/datasets/tasksource/proofwriter) ([Tafjord et al., 2021](https://arxiv.org/abs/2012.13048)) | Do the facts and rules prove a statement, disprove it, or neither? | 540 examples, 30 for each label at each proof depth from 0 to 5 |
| [JudgeBench](https://huggingface.co/datasets/ScalerLab/JudgeBench) ([Tan et al., 2025](https://arxiv.org/abs/2410.12784)) | Which of two responses to a hard question is correct? | 620 pairs, each shown in both orders, so 1,240 examples total |
| [HaluBench](https://huggingface.co/datasets/PatronusAI/HaluBench) ([Ravi et al., 2024](https://arxiv.org/abs/2407.08488)) | Is this answer supported by the document? | 2,580 examples, balanced across six sources and both labels |

These are the models and the settings I ran them with.

| Model | Model ID | API | Reasoning effort |
| - | - | - | - |
| Jev 1.14.0 | `jev-1.14.0` | TypeSafe Decisions | N/A |
| Gemini Decision 1 | `gemini-decision-1` | Google Decisions | N/A |
| Luna | `gpt-6-luna` | OpenAI Decisions | N/A |
| Luna LLM | `gpt-6-luna` | OpenAI Responses | `high` and `none` |
| GPT-6.1 Sol | `gpt-6.1-sol` | OpenAI Responses | `high` |
| Claude Opus 5.5 | `claude-opus-5-5` | Anthropic Messages | `high` |

HaluBench is the closest to an everyday evaluation task because it checks whether an answer is faithful to the provided context. I included ProofWriter and JudgeBench because they’re more challenging. Both benchmarks include tasks that require multiple reasoning steps, which is where I expected decision models to struggle more.

For example, a ProofWriter task gives the model a series of facts and rules and a statement to check against them, and the model returns `True`, `False`, or `Unknown`. Suppose the facts and rules include “Charlie is round,” “If something is round then it is quiet,” and “If something is quiet then it is big.” The statement “Charlie is big” is `True`, and proving it takes two rules, so that’s a proof depth of 2. Tasks with greater proof depth require more reasoning steps to answer correctly.

Every model answered each item once. For the decision models, I used the label with the highest probability as the model’s answer, and that probability as its confidence. The LLMs got the same questions and answered through structured output, with a label from the allowed set and a self-reported confidence between 0 and 1. The [study method](https://github.com/Arize-ai/labs/tree/875f8a27bdd49e71f7189464ee3759dfb45f13d3/research/decision-model-calibration/docs/method.md) has the prompts, model versions, run dates, and statistical tests.

I counted an answer as _confident_ if the model assigned at least 95% confidence to its chosen label. A model is _confidently wrong_ when a confident answer disagrees with the benchmark’s label.

On 202 of HaluBench’s 2,580 items, both Opus and Sol disagreed with the benchmark label, so I treat those items as disputed. I did not manually review these disputed labels, so I report results both with and without them.

## Jev and Gemini were rarely confidently wrong (unlike Luna)

Take the “Charlie is big” example from the ProofWriter benchmark. Jev answered `True` with a probability of 1.00, Gemini answered `True` with 0.65, and Luna answered `Unknown` with 0.98.

So Jev was confident and right, Gemini right but cautiously, and Luna was confidently wrong. This pattern emerged across all three benchmarks. Luna had the highest rate of confident errors on every dataset, as Figure 1 shows.

**Figure: How often each model was confident, and how often it was then wrong**

Each bar is the share of a model's answers that it gave at 95% confidence or higher, and the orange portion of the bar is the part of those that were wrong. The numbers beside each bar show the percentages. Confidence here is the probability the model put on its answer, not the separate confidence field that some of the APIs also return. HaluBench results are reported with the 202 disputed items removed. Hover over or focus a row for the counts and the 95% confidence interval.

At a 95% confidence cutoff, I’d expect a calibrated model to be wrong at most 5% of the time. On ProofWriter and JudgeBench, Jev and Gemini stayed well within that limit, with at most 3% of their confident answers wrong. About 17% of Luna’s confident answers were wrong on those two benchmarks. That’s more than 3 times the limit we expect from a calibrated model.

The error rate among confident answers is only half the picture. The share of answers at 95% confidence or higher also differed by model and dataset. Gemini was the most cautious, giving fewer confident answers than Jev on every benchmark, and fewer than Luna on all but ProofWriter, where they tied. Between Jev and Luna, there was no clear pattern. Jev cleared the cutoff more often on ProofWriter, and Luna cleared it more often on JudgeBench and HaluBench. Interestingly, more confident answers didn’t correlate with a higher rate of confident errors. On ProofWriter, Jev was confident three times as often as Luna (58% versus 19%) and was wrong on only 0.3% of those answers compared to Luna’s 17%.

I report the results on HaluBench separately because of the disputed labels. With the 202 disputed items left out, as in Figure 1, 3.0% of Jev’s confident answers were wrong, 2.2% of Gemini’s, and 8.1% of Luna’s. With them counted, those rates rose to 7.1%, 3.4%, and 13.2%, respectively. So Gemini was under 5% either way, and Luna was over it either way. Jev fell below 5% when I excluded the disputed items and rose above 5% when I included them.

## Jev and Gemini were well calibrated across the full range

There are clear differences between how the models performed at the 95% confidence cutoff, but that’s only one small part of the probability distribution. If we want to trust decision models as first-pass evaluators, we also care that the models are well calibrated at every level of confidence.

To check for overall calibration, I sorted each model’s answers into confidence bins and counted how often the answers in each bin were right. A perfectly calibrated model’s points would land on the diagonal in Figure 2.

**Figure: Accuracy at each confidence level, on every benchmark**

Each panel plots accuracy against mean confidence for bins of answers on one benchmark. The plot uses narrower bins at the high end. Vertical lines mark 95% confidence intervals. On the dashed diagonal, accuracy equals confidence. Points below it are overconfident. The calibration error above each panel uses 10 equal-width bins and is reported in percentage points. The baseline shows the error expected from chance alone. Hover over or focus a point for its confidence, accuracy, and number of answers.

On ProofWriter and JudgeBench, Jev and Gemini stay close to the diagonal the whole way up. Luna was consistently overconfident across most of the range, dipping below the diagonal across all the datasets I tested.

Calibration error is the average absolute gap between mean confidence and accuracy across 10 equal-width bins, weighted by the number of answers in each bin. I report it in percentage points. Figure 2 uses different bins for the plot, with narrower bins at the high end.

To see how much calibration error we’d expect from chance alone, I kept each model’s confidence scores and simulated whether each answer was correct. An answer scored at 70% confidence had a 70% chance of being correct in each simulation. I averaged the calibration error across 2,000 simulations to get each model’s baseline.

On ProofWriter and JudgeBench, Jev and Gemini scored 1.9 to 3.4 points, and the baseline scored 1.9 to 3.5. At this sample size, that means I can’t tell either model apart from a perfectly calibrated one.

Luna’s calibration error was 16.5 points on ProofWriter and 17.3 on JudgeBench, against baselines of 3.3 and 1.8 points. Luna’s errors were about 5 to 9 times as large as Jev’s and Gemini’s on those benchmarks, so I wouldn’t call Luna well-calibrated.

On HaluBench, all three curves fall below the diagonal, so every model was overconfident there. Calibration error was 10.5 points for Jev, 4.4 for Gemini, and 15.1 for Luna, against a baseline of about 1 point for each. Leaving out the disputed items brought those down to 6.3, 2.9, and 10.7, as the last panel of Figure 2 shows. Gemini was the closest to calibrated, with less than half of Jev’s error, and Luna was the furthest.

Calibration depends on the task as well as the model, which is why the same model can look calibrated on one dataset and overconfident on another. I can’t fully explain why HaluBench was harder for all three. The disputed labels account for part of it, since leaving them out cut each model’s calibration error by about a third.

This matters any time you use a model’s probabilities to interpret its answers, for example when setting a threshold. If a model is overconfident, as Luna was, its answers are wrong more often than its probabilities suggest.

## Does confidence fall when the questions get harder?

A calibrated model should presumably be less confident on more difficult questions, the ones it is more likely to get wrong. I used ProofWriter’s proof depth label as a proxy for question difficulty to see if model confidence correlated with difficulty.

**Figure: Accuracy and confidence as ProofWriter questions get harder**

Jev's and Gemini's confidence fell as the proofs got longer, in step with their accuracy. Luna's confidence leveled off near 73% while its accuracy kept falling, which opens the shaded gap. Each point is 90 questions at one proof depth, the number of rule applications the answer needs. Hover over or focus a depth for its numbers.

All three models were less confident and less accurate on the harder questions, but only for Jev and Gemini did confidence drop in proportion to accuracy. Jev’s confidence slipped from 97% at depth 0 to 83% at depth 5, a small drop for a small loss in accuracy (99% to 88%). Gemini’s accuracy fell from 96% to 58%, and its confidence fell from 88% to 64%. Luna’s confidence dropped after the first step and then leveled off. From depth 1 to depth 5, it stayed between 71% and 77%, while its accuracy fell from 82% to 44%.

All of Luna’s confident errors were on ProofWriter questions with depth 2 or more, where there is a larger gap between its confidence and accuracy. Gemini was about as accurate as Luna on those questions (60% against 54%), but was confidently wrong only once. The difference is that Gemini’s confidence came down on the harder questions while Luna’s didn’t.

## How accurate are decision models?

Calibration only matters if the answers are good, so here is how each decision model performed on accuracy, compared to two frontier LLMs with high reasoning.

**Figure: Accuracy on every benchmark and model cost**

Each cell is a model's accuracy on one benchmark, and the deeper the orange, the more accurate the model. Bold marks the most accurate decision model in each column. The average weighs the three benchmarks equally, and so does the cost, which is the average price of 1,000 answers. HaluBench counts all 2,580 items, including the 202 disputed ones.

No one decision model was the most accurate across all three datasets. Jev was the most accurate on JudgeBench, and far ahead on ProofWriter, at 91% versus 70% for Gemini and 66% for Luna. Gemini was the most accurate on HaluBench, at 84%. Luna was the least accurate on all three.

Opus and Sol beat every decision model on every benchmark. That’s a different result than my initial experiments comparing Jev to LLMs, where Jev tied frontier LLMs on our internal evaluation tasks ([Hutton, 2026](https://labs.arize.com/pr-preview/pr-24/blog/jev-llm-judge-consistency.md)). Those tasks are slightly easier than the ones in these benchmarks, so it’s not entirely unexpected. ProofWriter and JudgeBench tasks often require several steps of reasoning, which is exactly where the steep price of a frontier LLM may be justified. Opus and Sol cost about 30 to 180 times as much as the decision models.

## What do Luna’s confident errors have in common?

Looking back at Luna’s confident errors, two patterns emerged.

On ProofWriter, all 17 of Luna’s confident errors were `Unknown`. In 16 of those cases, the statement was provable. My working hypothesis is that Luna can’t tell “I didn’t find a proof” from “there is no proof,” and reports both with the same confidence.

On JudgeBench, Luna demonstrated strong position bias. Every pair of responses appears in both orders, so a model with no position bias picks the first response about 50% of the time. Luna picked it 74% of the time. It picked the first response in 41 of its 53 confident errors.

**Figure: How often each model picked the first response on JudgeBench**

Every pair appears in both orders, so a model with no position bias lands at 50%, as Opus and Sol did. Luna picked whichever response came first 74% of the time, and Gemini 60%. Jev leaned slightly the other way, at 46%. Hover over or focus a bar for how many pairs changed verdict when the order swapped.

Position bias is nothing new. LLM judges are known to [favor one position](https://arxiv.org/abs/2306.05685), and Gemini leaned the same way, picking the first response 60% of the time. Gemini rarely assigned those answers 95% confidence or higher. If your eval compares two responses, I’d run both orders and flag disagreements.

Jev and Gemini didn’t have these issues. Their confident errors were rare and tied to specific tasks. On HaluBench with the disputed items left out, 23 of Gemini’s 24 confident errors came from FinanceBench and DROP, the two subsets whose tasks need arithmetic. Jev’s 40 were split, with 22 from PubMedQA’s medical questions and 13 from DROP. Numbers were a blind spot for all three decision models. When a FinanceBench answer gave a subtly wrong figure, like 1.75 where the statements work out to 1.73, they caught it only 28% to 40% of the time, while Opus and Sol caught it 93% and 94% of the time.

## Is the problem the Decisions API, or the model underneath?

As far as we know, the Decisions API uses the same GPT-6 Luna model that the Responses API does. So I gave the Luna LLM (via the Responses API) the same tests, with reasoning off and with high reasoning, and asked it to report a confidence along with its label.

**Figure: Luna through the Decisions API and as an LLM**

The top rows are the accuracy of each Luna configuration on each benchmark, and the deeper the orange, the more accurate. Each bar below is the share of answers given at 95% confidence or higher, and the orange portion of the bar is the part of those that were wrong. The Decisions API returns a label probability, and the LLM reports its own confidence. HaluBench counts all 2,580 items. Hover over or focus a cell for its counts.

With reasoning off, the Luna LLM answered much like Luna through the Decisions API. Its accuracy was within 1 point on ProofWriter and HaluBench and 6 points ahead on JudgeBench, and it made the same ProofWriter mistake of answering `Unknown` on provable statements. So the API isn’t what makes the answers wrong. OpenAI doesn’t document whether Luna reasons behind the Decisions API, so it could be the reasoning effort. But Jev and Gemini also answer in one pass, so lack of reasoning doesn’t explain Luna’s weakness.

Where the two differed was confidence. With reasoning off, the LLM reported 95% confidence or higher on 88% to 100% of its answers, and 25% to 33% of those were wrong. The Decisions API was confident on only 19% to 65% of its answers, and 13% to 17% of those were wrong. So the Decisions API’s probabilities are a better signal than the LLM’s self-reported confidence. That may be because the API reads the model’s probability for each label directly, or because OpenAI does something more to calibrate it. I can’t tell which from the outside. Either way, it wasn’t enough to bring Luna close to Jev and Gemini levels of calibration.

High reasoning fixed Luna’s answers but not its confidence. With high reasoning, the Luna LLM’s ProofWriter accuracy rose from 67% to 98%. Both LLM configurations reported 95% confidence or higher on 84% to 100% of their answers. On HaluBench, 14.3% of the high-reasoning LLM’s confident answers were wrong, about the same as the Decisions API’s 13.2%. High reasoning also cost about 4 times as much per answer and took 6.0 seconds per call instead of 0.19 seconds.

## So why use a decision model at all?

Opus and Sol were more accurate on every benchmark, but Jev and Gemini were about as accurate on their confident answers as the frontier LLMs were on theirs, at a tiny fraction of the cost and latency. On ProofWriter and JudgeBench, their confident answers were wrong 0% to 3% of the time, compared to 0% to 1.7% for Opus and Sol. The share of answers that Jev and Gemini gave at 95% confidence or higher ranged widely, from 7% to 58% depending on the benchmark. On HaluBench, the closest of the three to an everyday eval task, Jev and Gemini were confident on 46% to 56% of their answers, compared to 7% to 16% on JudgeBench. Depending on your decision tasks, using them as a first-pass evaluator may not filter out as much as you would like.

It’s important to check the probabilities on your own data and pick a cutoff that leaves only as many examples as you can afford to review in a second pass.

## Conclusion

Not to pick on Luna, but it was by far the weakest of the three if you want probabilities you can rely on. It was confidently wrong 8% to 17% of the time. Its probabilities were a better signal than the Luna LLM’s self-reported confidence, but its answers were no more accurate than the LLM’s with reasoning off. Gemini was the most consistently calibrated. It was the only model that stayed under the 5% “confidently wrong” limit on every benchmark, however I treated the disputed labels, but it was also the most cautious. Jev offered a good balance. It was the most accurate decision model on two of the three benchmarks and about as well calibrated as Gemini on both. It only slipped on HaluBench, where the result depends on how you treat the disputed labels.

I still think it’s a great idea to use a decision model as the first-pass judge in evaluation workflows, and I would consider using either Jev or Gemini. But these findings come from three public benchmarks, which the models may have seen during training, and calibration could be worse on tasks outside the models’ training distribution. The best way to be confident and right? Test the models on your own decision tasks before you trust their probabilities.

## Appendix

### Calibration error

Calibration error is the average absolute gap between mean confidence and accuracy across 10 equal-width bins, weighted by the number of answers in each bin and expressed in percentage points. The number in parentheses is the model’s baseline, averaged over 2,000 simulations using its confidence scores. The baseline differs by model because each model spreads its confidences differently.

| Model | ProofWriter | JudgeBench | HaluBench | HaluBench, disputed items excluded |
| - | - | - | - | - |
| Jev | 2.5 (2.4) | 1.9 (1.9) | 10.5 (1.0) | 6.3 (1.0) |
| Gemini Decision 1 | 3.4 (3.5) | 2.8 (2.1) | 4.4 (1.1) | 2.9 (1.0) |
| Luna Decisions API | 16.5 (3.3) | 17.3 (1.8) | 15.1 (0.9) | 10.7 (0.9) |
| Opus 5.5 | 5.1 (1.4) | 7.7 (1.4) | 1.9 (0.9) | |
| Sol 6.1 | 0.0 (0.0) | 3.2 (0.8) | 12.5 (0.2) | |
| Luna LLM, high reasoning | 1.7 (0.2) | 5.1 (0.9) | 14.8 (0.3) | 8.6 (0.3) |
| Luna LLM, reasoning off | 31.8 (0.3) | 27.2 (0.8) | 23.8 (0.2) | 18.8 (0.2) |

Opus and Sol define which items are disputed, so those scores are excluded.

### Errors among answers at 95% confidence or higher

Wrong answers among those given at 95% confidence or higher. HaluBench counts all 2,580 items.

| Model | ProofWriter | JudgeBench | HaluBench |
| - | - | - | - |
| Jev | 1 of 313 | 6 of 202 | 99 of 1,397 |
| Gemini | 1 of 103 | 0 of 88 | 38 of 1,118 |
| Luna | 17 of 100 | 53 of 317 | 220 of 1,669 |
| Opus | 0 of 378 | 0 of 581 | 35 of 1,339 |
| Sol | 0 of 540 | 19 of 1,086 | 281 of 2,434 |

### The APIs’ own confidence field

Jev’s and Luna’s APIs return a separate `confidence` field next to the probabilities, rescaled so that 0 means chance. Gemini’s field equals the probability. I used the probability for all three models to keep them comparable. For decision models, the cutoff of 95% confidence or higher refers to the probability of the chosen label. Cutting Luna’s own field at 0.95 is a stricter cutoff, and the result holds. 14 of 69 such answers were wrong on ProofWriter, and 24 of 197 on JudgeBench.

### Cost by benchmark

Estimates from the tokens each run used, at each provider’s list prices in November 2026. The benchmark columns give the cost per 1,000 answers, and the last column gives the total cost across all three benchmarks.

| Configuration | ProofWriter | JudgeBench | HaluBench | Total across benchmarks |
| - | - | - | - | - |
| Jev | $0.02 | $0.07 | $0.06 | $0.26 |
| Gemini Decision 1 | $0.03 | $0.14 | $0.12 | $0.51 |
| Luna Decisions API | $0.04 | $0.13 | $0.11 | $0.48 |
| Luna LLM, reasoning off | $0.04 | $0.14 | $0.12 | $0.51 |
| Luna LLM, high reasoning | $0.11 | $0.53 | $0.18 | $1.16 |
| Sol 6.1 | $1.26 | $4.94 | $3.00 | $14.55 |
| Opus 5.5 | $4.31 | $13.87 | $9.76 | $44.52 |

### Code and data

The [study code](https://github.com/Arize-ai/labs/tree/875f8a27bdd49e71f7189464ee3759dfb45f13d3/research/decision-model-calibration) rebuilds every number in this post from the [published model answers](https://huggingface.co/datasets/arize-ai/labs-decision-model-calibration/tree/324c815183c8485b48dc9d1ac64669dfcba0c0e8) with `make check`, without API keys or benchmark text.

## References

- Google (2026). [Gemini Decisions API: Fast, calibrated multimodal decisions](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/). Google blog.
- Hutton, E. (2026). [What Jev’s probabilities reveal that repeated LLM judgments miss](https://labs.arize.com/pr-preview/pr-24/blog/jev-llm-judge-consistency.md). Arize Labs.
- OpenAI (2026). [Build more responsive apps with the Decisions API](https://openai.com/index/decisions-api/). OpenAI blog.
- Ravi, S. S., Mielczarek, B., Kannappan, A., Kiela, D., and Qian, R. (2024). [Lynx: An Open Source Hallucination Evaluation Model](https://arxiv.org/abs/2407.08488). The paper that introduces HaluBench. [HaluBench dataset release](https://huggingface.co/datasets/PatronusAI/HaluBench/tree/5966a87929f51c204ab3cbef986b449495cc97b6).
- Tafjord, O., Dalvi, B., and Clark, P. (2021). [ProofWriter: Generating Implications, Proofs, and Abductive Statements over Natural Language](https://arxiv.org/abs/2012.13048). Findings of ACL 2021. [ProofWriter dataset release](https://huggingface.co/datasets/tasksource/proofwriter/tree/ee4d22d49b8486786cbc01c0b6f6f6266e56f3bd).
- Tan, S., Zhuang, S., Montgomery, K., Tang, W. Y., Cuadron, A., Wang, C., Popa, R. A., and Stoica, I. (2025). [JudgeBench: A Benchmark for Evaluating LLM-Based Judges](https://arxiv.org/abs/2410.12784). ICLR 2025. [JudgeBench dataset release](https://huggingface.co/datasets/ScalerLab/JudgeBench/tree/57dd5e0b9817d07f05ec8f45a91b2ce1e310e308).
- TypeSafe (2026). [Introducing System One Models & Jev](https://typesafe.ai/blog/introducing-system-one-models-and-jev). TypeSafe AI blog.
- Xiong, M., Hu, Z., Lu, X., Li, Y., Fu, J., He, J., and Hooi, B. (2024). [Can LLMs Express Their Uncertainty? An Empirical Evaluation of Confidence Elicitation in LLMs](https://arxiv.org/abs/2306.13063). ICLR 2024.
- Zheng, L., Chiang, W\.-L., Sheng, Y., et al. (2023). [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685). NeurIPS 2023 Datasets and Benchmarks Track.

## Cite this post

> Hutton, Elizabeth. (Dec 2026). When, if ever, are decision models confidently wrong? Arize Labs. https\://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.

Or in BibTeX:

```bibtex
@article{hutton2026decision-model-calibration,
  title   = {When, if ever, are decision models confidently wrong?},
  author  = {Hutton, Elizabeth},
  journal = {Arize Labs},
  year    = {2026},
  month   = {Dec},
  url     = {https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration}
}
```

Tags: [evals](https://labs.arize.com/pr-preview/pr-24/blog/tags/evals), [llm-as-a-judge](https://labs.arize.com/pr-preview/pr-24/blog/tags/llm-as-a-judge), [calibration](https://labs.arize.com/pr-preview/pr-24/blog/tags/calibration), [jev](https://labs.arize.com/pr-preview/pr-24/blog/tags/jev)
