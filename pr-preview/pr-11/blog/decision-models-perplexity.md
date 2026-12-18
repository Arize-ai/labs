# Extending perplexity's importance to decision models

Right about equally often, wrong very differently is the key analysis for comparing LLMs, but the same still holds for decision models

Dec 14, 2026 · By [Mora Vigo Malusardi](https://labs.arize.com/pr-preview/pr-11/team/mora-vigo-malusardi.md) · 7 min read

I’ve known the metric perplexity for a long time now, and I’ve always liked it. I’ve seen before, in toy examples at university classes, how it goes deeper than accuracy and lets us see a part of the performance of models that other metrics don’t. But today I got to see those results in real life, with state of the art decision models.

Perplexity goes beyond accuracy, that just checks whether the model got the next prediction right, and rewards the model for the probability it put to that prediction. This is exactly why it lets us see things accuracy does not. We could have two models that get the same amount of predictions right, but one does it doubting a lot at every step, almost choosing blindly among a bunch of options. If we ask a model to classify something for us, we want it to be sure about what it chooses.

So, on this opportunity I benchmark decision models using perplexity. Doing the benchmarking this way had three main incentives. The first one is that, even though it is a well known metric, an OpenAI article, [_Perplexity and Intelligence_](https://openai.com/index/perplexity-and-intelligence/), recently reassured us that frontier labs are treating perplexity as the core measure of model capability.

The second reason is the way decision models work. The affirmation the article did was that it is the recommended metric but for language models, so why can we assume that the same stands for these new models? LLMs have the task of, given an input, predict the next token. The model assigns probabilities to all the options of the output space (the whole vocabulary), and the chosen token comes from that probability distribution. Decision models work just the same. They have the task of, given an input (context/state and a question about it), assign probabilities to each of the labels it has to choose from. The only difference here is that the output space changes between requests. It can have just two options (yes/no question) or a couple (multiple choices or a score). But we have the same concern, we want to measure how well the model assigns probabilities to the correct output, whether it is a token from a given vocabulary or a label among a set of options. An the phenomenon of accuracy hiding aspects of the performance also stands for decision models. I show this in my experiments to confirm that we should benchmark decision models with perplexity as like we do for language models.

The third reason is that we are able to do so. For calculating perplexity we need the probabilities the model generates. Currently, most state of the art language models are closed, so we don’t have access to what happens inside them, and therefore that probability distribution the last layer produces is not available for us. But for decision models that distribution is the final output, and for now belongs to the user of the model, whether you run the model yourself or you use an API, you get those anyway. This is what enabled me to benchmark state of the art decision models even though they are not open source.

I’ll first give the mathematical idea of perplexity and an intuition on how to interpret its values, and then we’ll look at the benchmark results to see how accuracy is not enough and how OpenAI’s article ideas extend to decision models too.

## Perplexity

The name of the metric directly relates to what it is evaluating, it asks how perplexed the model was when told which was the actual correct answer, after it has given its prediction. Lower perplexity is better. If the model’s probability distribution gives low probability to the correct answer, it is bad and the model is “perplexed” when we tell it what it should have predicted. If instead the model gave high probability to the correct answer, then it is performing well, and perplexity is low.

Lets say a model gives the correct answer a probability of 0.25. Now think about a person who knows nothing and therefore picks blindly among k options. For which k would they also give their answer with 0.25 confidence? Four. This comes from calculating 1/0.25 = 4. So, giving 0.25 probability to your chosen answer is like choosing blindly among 4 options. This is the intuitive interpretation of perplexity. A perplexity of k means the model is as confused or perplexed as one choosing blindly among k options.

For benchmarking a model on perplexity we just:

- Run `N` queries. We save the correct answer and the probability `pᵢ` the model gave to each of them.
- Calculate `1/pᵢ` to get the mapping to the “blind among k” for each of the `N` queries.
- Calculate the multiplicative average of that.

```
PPL = ᴺ√((1/p₁)×(1/p₂)× … ×(1/pₙ))
```

And we get how perplexed the model is, on average.

In practice, however, we do not multiply the values and take the root just like that, because of numeric stability. Instead, we take the logarithm and exponentiate it, resulting in the same value but with safer calculations.

## The benchmark setup

We benchmark three of the most currently known decision models:

| Model | Provider |
| - | - |
| `gemini-decision-1` | Google |
| `jev-1.14.0` | TypeSafe |
| `gpt-6-luna` | OpenAI |

And we tested over two public datasets, built by different teams for different purposes:

| Dataset | Questions used | Options per question | What it asks |
| - | - | - | - |
| [DecisionBench](https://huggingface.co/datasets/Hanno-Labs/decision-bench) | 22,297 | 2 to 255 | 42 tasks across legal, finance, online safety, agent control and more[1](https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.md#user-content-fn-labels) |
| [HaluBench](https://huggingface.co/datasets/PatronusAI/HaluBench) | 14,900 | always 2 | Is this answer supported by its source passage, or is it a hallucination?[2](https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.md#user-content-fn-halubench-wording) |

Every model saw every question once, and we only scored questions that all three models answered.[3](https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.md#user-content-fn-missing) This is because not every question came back, gpt-6-luna sometimes refused to answer, and TypeSafe’s API rejected questions because of Jev’s input-token limit. You can see the details in the following table:

| Dataset | Questions | Model | Answered | Refused | Errored |
| - | - | - | - | - | - |
| DecisionBench | 22,776 | `gemini-decision-1` | 22,768 | 0 | 8 |
| | | `jev-1.14.0` | 22,525 | 0 | 251 |
| | | `gpt-6-luna` | 22,556 | 220 | 0 |
| HaluBench | 14,900 | `gemini-decision-1` | 14,900 | 0 | 0 |
| | | `jev-1.14.0` | 14,900 | 0 | 0 |
| | | `gpt-6-luna` | 14,900 | 0 | 0 |

## Benchmark results

I show the results for perplexity[4](https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.md#user-content-fn-floor) as well as accuracy and “confident and wrong”, for both datasets and the three models:

**Figure: Accuracy, confident mistakes, and perplexity**

The same three models seen three ways, for both datasets. Accuracy and the share of confident mistakes are percentages of all answers; perplexity is read on its own scale, with 1.00 (a perfect score) at the foot of the axis, so each bar's height is how far above perfect the model landed. Lower perplexity is better.

“confident and wrong” is like a complement of perplexity. In perplexity we first look at the correct answer and then check the confidence the model put on it, on “confident and wrong” we take first the cases in which the model was confident (probability over 0.9) and then calculate the percentage of those which were wrong. They both show delicate behaviours accuracy cannot catch.

We can see that on DecisionBench, by accuracy, a decrease of just 3% separates the best model from the worst. But by perplexity, the worst is 16% above the best (remember higher perplexity is worse). So the gap does not come from how often the models are right, it comes from how sure they are when they are wrong. Looking at the bar chart in the middle, gpt-6-luna makes more than two and a half times as many confident mistakes as Gemini. This showed me that effectively, we should use perplexity to benchmark decision models as well as we do for LLMs.

For HaluBench the difference is that the ranking changes, because Luna does slightly better than Jev, though it is almost a tie. As HaluBench contains tasks from six different topics I looked into them to see if I could differentiate Jev from Luna somehow. It turns out that one of the sources is halueval, which contains 67.11% of the questions. Luna is the best of the three on that source, but the worst on all the other five sources. So if we take halueval out, we get the same ranking as for DecisionBench. Anyway, the takeaway is that the main result still holds. By accuracy, a decrease of just 4.15% separates the best from the worst, while by perplexity that difference is of almost 10%.

## Benchmark conclusions

We could confirm that the same ideas we have for language models on how we should evaluate their performance, generalize to decision models too. We were able to see how accuracy is not enough and misses key behaviours perplexity do catches. This is because perplexity goes deeper in the analysis and takes into account the probability the model produces.

With decision models, this might become even more important, because of the way we are using them. They are becoming part of lots of systems, in which we use those probabilities they generate to automate decision making and classifications. So the thing we rely and depend on are specifically those probabilities they generate. We don’t just care about how accurate they are, because we don’t use binary results, we care about their confidence, because we use threshold over their probabilities. So confident mistakes are exactly the ones that hurt the most.

A related question is whether these probabilities are calibrated, whether answers marked 90% are right about 90% of the time, so that we can read the probability as a rate and set a reliable threshold on it. Calibration is a topic of its own, and one of our articles [_When, if ever, are decision models confidently wrong?_](https://labs.arize.com/pr-preview/pr-11/blog/decision-model-calibration.md) goes deep on it.

## Code and data

The [study code](https://github.com/Arize-ai/labs/tree/main/research/decision-models-perplexity) rebuilds every number in this post from the saved model answers with `make check`, without API keys. The [method](https://github.com/Arize-ai/labs/tree/main/research/decision-models-perplexity/docs/method.md) has the datasets, model versions, prompts and metric definitions.

## Footnotes

1. **Labels**. We removed one DecisionBench task whose labels did not match its texts. [↩](https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.md#user-content-fnref-labels)

2. **The HaluBench wording is ours.** The dataset has passages, answers and labels, but no instruction and no options. We wrote “Is the answer faithful to the passage?” and named the two options. Another wording could move the numbers. [↩](https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.md#user-content-fnref-halubench-wording)

3. **Missing answers.** On DecisionBench, 479 questions (2%) were left out because at least one model refused or failed. On HaluBench all three answered everything. [↩](https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.md#user-content-fnref-missing)

4. **The floor.** Perplexities are reported at a floor of 0.01. This is because Jev and Luna round their probabilities to two decimals, making them sometimes return exactly 0 for the correct option. That would make perplexity go to infinity and that is why we fix a floor. The gaps between models grow with a lower floor, though the order did not change. [↩](https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.md#user-content-fnref-floor)

## Cite this post

> Vigo Malusardi, Mora. (Dec 2026). Extending perplexity's importance to decision models. Arize Labs. https\://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity.

Or in BibTeX:

```bibtex
@article{vigomalusardi2026decision-models-perplexity,
  title   = {Extending perplexity's importance to decision models},
  author  = {Vigo Malusardi, Mora},
  journal = {Arize Labs},
  year    = {2026},
  month   = {Dec},
  url     = {https://labs.arize.com/pr-preview/pr-11/blog/decision-models-perplexity}
}
```

Tags: [evals](https://labs.arize.com/pr-preview/pr-11/blog/tags/evals), [decision-models](https://labs.arize.com/pr-preview/pr-11/blog/tags/decision-models), [perplexity](https://labs.arize.com/pr-preview/pr-11/blog/tags/perplexity), [calibration](https://labs.arize.com/pr-preview/pr-11/blog/tags/calibration)
