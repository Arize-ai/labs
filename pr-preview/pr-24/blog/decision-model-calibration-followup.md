# What changed when I reran the decision model calibration study?

Jev 1.16 and Gemini Decision 2 got more answers right. On ProofWriter, Gemini's error rate at 95% confidence rose from 1% to 7.5%.

Dec 23, 2026 · By [Elizabeth Hutton](https://labs.arize.com/pr-preview/pr-24/team/elizabeth-hutton.md) · 4 min read

**In this post**

1. [What I reran](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration-followup.md#what-i-reran)
2. [Gemini was more accurate and more confidently wrong on ProofWriter](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration-followup.md#gemini-was-more-accurate-and-more-confidently-wrong-on-proofwriter)
3. [HaluBench went the other way](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration-followup.md#halubench-went-the-other-way)
4. [Both models got more answers right](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration-followup.md#both-models-got-more-answers-right)
5. [Would I keep the same cutoff?](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration-followup.md#would-i-keep-the-same-cutoff)

In my [first decision model calibration study](https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration.md), Gemini was the only model that stayed below 5% error at a 95% confidence cutoff on every benchmark. Google released Gemini Decision 2 the day I published the post. TypeSafe released Jev 1.16 the next day. I ran both models on the same questions to see if I’d still use the same cutoff. [Google release](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-decision-2/), [TypeSafe release](https://typesafe.ai/blog/jev-1-16).

On ProofWriter, Gemini’s accuracy went from 70% to 88%. Its error rate among answers at 95% confidence or higher went from 1.0% to 7.5%. Jev 1.16 got 97% right and made one confident error, the same number as Jev 1.14, even though it gave 127 more confident answers.

## What I reran

Each version answered the same 4,360 items. ProofWriter has 540 questions about what follows from a set of rules. JudgeBench has 620 pairs of responses, shown in both orders, where the model has to pick the correct one. HaluBench has 2,580 questions about whether an answer is faithful to a source document. As before, I report HaluBench both with and without the 202 labels that Opus 5.5 and Sol 6.1 both disagreed with.

I kept the prompts and answer options the same. I call an answer _confident_ if the model puts at least 95% probability on its chosen label, and _confidently wrong_ if that label disagrees with the benchmark. OpenAI still lists GPT-6 Luna as its only Decisions API model. I repeated 120 of its calls, 30 from each sample file. Every label and probability matched the original run, so Luna’s full results below come from that run. The Opus and Sol comparisons also use the original runs. [OpenAI Decisions guide](https://developers.openai.com/api/docs/guides/decisions).

## Gemini was more accurate and more confidently wrong on ProofWriter

Gemini Decision 1 gave 103 confident answers on ProofWriter, and one was wrong. Decision 2 gave 425 confident answers, and 32 were wrong. If its probabilities were calibrated on that group, I’d expect about six errors. The observed error rate rose by 6.6 percentage points, with a paired 95% interval of 3.3 to 9.9 points.

**Figure: How often each model was confident, and how often it was then wrong**

Gemini Decision 2 made more confident errors on ProofWriter, from 1 of 103 to 32 of 425. Each bar shows answers at 95% confidence or higher. Orange marks the wrong ones. Luna comes from the first study. Hover over or focus a row for counts and a 95% confidence interval.

Take the “Charlie is big” example from the first post. Gemini still got it right, but its confidence jumped from 65% to almost 100%. On a harder question, “The cat likes the lion,” Decision 1 correctly answered `True` with 71% confidence. Decision 2 answered `Unknown` with 99% confidence. `Unknown` accounted for 26 of its 32 confident errors on ProofWriter. That’s the same answer Luna gave on all 17 of its confident errors in the first study.

**Figure: Accuracy and confidence as ProofWriter questions get harder**

At depth 5, Gemini Decision 2 averaged 91% confidence and 76% accuracy. Jev 1.16 averaged 93% confidence and 97% accuracy. Each point is 90 questions at one proof depth, the number of rule applications the answer needs. Hover over or focus a depth for its numbers.

The new Gemini’s confidence stayed high on deeper proofs even as its accuracy fell. At depth 5 it was right 76% of the time and reported 91% confidence on average. The old Gemini was less accurate there, at 58%, and its mean confidence was 64%. Jev 1.16 was right 97% of the time at depth 5, with mean confidence of 93%.

## HaluBench went the other way

On HaluBench with all labels included, Gemini’s error rate among confident answers fell from 3.4% to 2.3%. With the disputed items left out, it fell from 2.2% to 0.5%, even as coverage rose from 46% to 50%. Jev still crossed the 5% line when I counted the disputed labels. Its confident error rate was 6.7% on all labels and 2.3% with them left out. Luna still had the highest rate of confident errors on every benchmark in this comparison.

**Figure: Gemini's accuracy at each confidence level, before and after**

Gemini Decision 2 moved farther below the diagonal on ProofWriter and closer to it on HaluBench with all labels counted. Points below the diagonal are overconfident. Bars show 95% confidence intervals. Hover over or focus a point for confidence, accuracy, and the number of answers in the bin.

The overall calibration error tells a similar story on ProofWriter. Gemini’s score rose from 3.4 to 8.2 points, while Jev’s stayed near 2.4. With all HaluBench labels counted, Gemini’s calibration error fell from 4.4 to 2.0 points and Jev’s fell from 10.5 to 8.3. When I left the disputed labels out, Gemini Decision 2 was slightly underconfident on average. It was right 94% of the time and reported 91% confidence on average. So it made fewer confident errors on that subset even though its calibration error across the full range went up slightly.

Gemini also caught 182 of 220 answers labeled `FAIL` in the FinanceBench subset, up from 81. Jev caught 144, up from 94. That covers all labeled failures in that subset, including errors other than arithmetic. Of Gemini’s remaining confident errors on HaluBench after excluding the disputed items, all six came from FinanceBench and DROP.

## Both models got more answers right

**Figure: Accuracy before and after the model updates**

Both updates improved accuracy on all three benchmarks. The deeper the orange, the higher the accuracy. Gemini Decision 2 passed the published Sol 6.1 run on HaluBench, which counts all 2,580 items here. Hover over or focus a cell for the number of answers.

Jev is still ahead on ProofWriter. On JudgeBench, Gemini edged ahead, at 85.9% versus Jev’s 84.8%. The gap is small enough that the paired interval includes a lead for either model. The new Gemini was also less sensitive to which response came first. It picked the first response 52% of the time, down from 60%, and switched which response it chose on 61 of the 620 pairs, down from 166. Jev moved from 46% to an even 50% first-response share.

On HaluBench, Gemini Decision 2 beat the original Sol 6.1 run by 2.0 percentage points, with a paired 95% interval of 0.8 to 3.2 points. Opus 5.5 was still ahead. In the first study, both LLMs beat every decision model on every benchmark. That no longer holds for the same comparison.

## Would I keep the same cutoff?

I’d still use a decision model as a first-pass judge, but I’d test the cutoff again after changing the model. If I’d kept Gemini at 95% on ProofWriter, I’d have sent many fewer answers for review and let more wrong answers through. At 99%, Decision 2 would have accepted 206 answers on this sample, four of which were wrong. I’d check that result on fresh examples before using the higher cutoff.

Neither upgraded model stayed below 5% confident errors on every full benchmark. I’d start with Jev for tasks that look like ProofWriter and with Gemini for tasks that look like HaluBench, then measure how many answers I can accept at the error rate I can afford. The upgrade is a good reason to run that check again, even when accuracy goes up.

## Appendix

### Calibration error

Calibration error is the average absolute gap between mean confidence and accuracy in 10 equal-width bins, weighted by the number of answers in each bin. The table reports percentage points. The reliability plots use narrower bins at the high end.

| Model | ProofWriter | JudgeBench | HaluBench | HaluBench, disputed excluded |
| - | - | - | - | - |
| Jev 1.14 | 2.45 | 1.95 | 10.52 | 6.25 |
| Jev 1.16 | 2.30 | 2.38 | 8.33 | 3.50 |
| Gemini Decision 1 | 3.35 | 2.76 | 4.40 | 2.85 |
| Gemini Decision 2 | 8.21 | 2.95 | 1.97 | 3.32 |
| Luna Decisions API | 16.52 | 17.33 | 15.08 | 10.72 |

### Code and data

The December 23 runs used `jev-1.16.0` and `gemini-decision-2`. Both models answered every item. For the paired intervals, I resampled the same items for both versions 10,000 times, keeping both orders of a JudgeBench pair and all questions from a ProofWriter theory together. Each version kept its own confident-answer denominator. The results are specific to these versions and public benchmarks. [Rerun code and metrics](https://github.com/Arize-ai/labs/tree/main/research/decision-model-calibration/refresh-2026-12-23), [original study method](https://github.com/Arize-ai/labs/blob/main/research/decision-model-calibration/docs/method.md), [published baseline answers](https://huggingface.co/datasets/arize-ai/labs-decision-model-calibration/tree/324c815183c8485b48dc9d1ac64669dfcba0c0e8).

## Cite this post

> Hutton, Elizabeth. (Dec 2026). What changed when I reran the decision model calibration study? Arize Labs. https\://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration-followup.

Or in BibTeX:

```bibtex
@article{hutton2026decision-model-calibration-followup,
  title   = {What changed when I reran the decision model calibration study?},
  author  = {Hutton, Elizabeth},
  journal = {Arize Labs},
  year    = {2026},
  month   = {Dec},
  url     = {https://labs.arize.com/pr-preview/pr-24/blog/decision-model-calibration-followup}
}
```

Tags: [evals](https://labs.arize.com/pr-preview/pr-24/blog/tags/evals), [llm-as-a-judge](https://labs.arize.com/pr-preview/pr-24/blog/tags/llm-as-a-judge), [calibration](https://labs.arize.com/pr-preview/pr-24/blog/tags/calibration), [jev](https://labs.arize.com/pr-preview/pr-24/blog/tags/jev)
