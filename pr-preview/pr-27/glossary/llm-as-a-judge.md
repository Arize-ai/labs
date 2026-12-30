# LLM as a judge

The use of a large language model (LLM) to evaluate text, usually another model's output, against stated criteria in place of a human rater.

Evaluation · Updated Dec 30, 2026

Also called: LLM judge, LLM evaluator, model-graded eval.

In machine learning, **LLM as a judge** is the practice of using a large language model to evaluate text, usually another model’s output, in place of a human rater. The judge receives the input, the output and written criteria, and returns a label, a score or a preference. It is used for properties that code can’t check, such as whether an answer is helpful or faithful to its sources.

Zheng et al. describe three set-ups ([Zheng et al., 2023](https://arxiv.org/abs/2306.05685)). In _pairwise comparison_ the judge picks the better of two answers or calls a tie. In _single-answer grading_ it scores one answer on its own. In _reference-guided grading_ it compares the answer with a reference solution.

On MT-Bench, GPT-4’s pairwise verdicts matched expert annotators’ on 66% of first-turn comparisons when ties were counted, against 63% between two experts, and on 85% against 81% with ties left out ([Zheng et al., 2023](https://arxiv.org/abs/2306.05685)). That doesn’t hold for every task. Across 20 human-annotated datasets, 11 LLMs’ agreement with people varied widely by model, by the property judged and by whether a person or a model wrote the text ([Bavaresco et al., 2025](https://arxiv.org/abs/2406.18403)).

Judges also respond to features unrelated to quality. Shown the same pair in both orders, GPT-4 gave the same verdict in 65% of cases and favored the first answer in 30%, a [position bias](https://labs.arize.com/pr-preview/pr-27/glossary/position-bias.md). An answer padded with a reworded copy of its own list beat the original for GPT-3.5 and Claude-v1 in 91% of cases, and for GPT-4 in 9%. Grading math, GPT-4 was misled by the wrong answer in 14 of 20 cases, even on problems it could solve alone; with a reference solution in the prompt, 3 of 20 ([Zheng et al., 2023](https://arxiv.org/abs/2306.05685)). Models can also recognize their own text, and the better a model recognizes it, the more it favors it over other models’ text ([Panickssery et al., 2024](https://arxiv.org/abs/2404.13076)).

Raw agreement can hide a poor judge. Among 13 judges grading TriviaQA answers, some with high percent agreement still gave scores 10 to 20 points off the human scores, and the best reached a chance-corrected agreement (Scott’s π) of 0.88, against 0.96 between humans ([Thakur et al., 2025](https://arxiv.org/abs/2406.12624)). A judge’s confidence can route uncertain cases to people only if it is [calibrated](https://labs.arize.com/pr-preview/pr-27/glossary/calibration.md). In [our tests](https://labs.arize.com/pr-preview/pr-27/blog/jev-llm-judge-consistency.md), Jev’s probability on its label flagged its own errors with an ROC AUC of 0.95, against 0.62 to 0.84 for agreement across ten repeated calls of an LLM judge.

**In practice:** define each label of a binary or few-level scale with examples. Have several people label a representative sample, compare judge–human with [human–human agreement](https://labs.arize.com/pr-preview/pr-27/glossary/inter-annotator-agreement.md) on the same items and metric, and report precision and recall on the label that matters most ([see our guide](https://labs.arize.com/pr-preview/pr-27/blog/measuring-human-llm-judge-alignment.md)). Run pairwise comparisons in both orders and count a split verdict as a tie. Prefer a judge from a different model family than the generator, and validate again whenever the judge’s model or prompt changes.

**Formally,** if a judge and a human label the same items, the observed agreement $p_o$ is the fraction they label alike. Chance agreement is $p_e = \sum_k p_{J,k}\, p_{H,k}$, where $p_{J,k}$ and $p_{H,k}$ are the shares of items the judge and the human put in class $k$. Cohen’s kappa rescales $p_o$ so that 0 is chance and 1 is perfect agreement ([Cohen, 1960](https://doi.org/10.1177/001316446002000104)):

$$
\kappa = \frac{p_o - p_e}{1 - p_e}
$$

Scott’s π has the same form, with $p_e$ computed from the two raters’ pooled label shares.

## See also

**Terms**

- [Position bias](https://labs.arize.com/pr-preview/pr-27/glossary/position-bias.md)
- [Inter-annotator agreement](https://labs.arize.com/pr-preview/pr-27/glossary/inter-annotator-agreement.md)
- [Calibration](https://labs.arize.com/pr-preview/pr-27/glossary/calibration.md)

**Blog**

- [How to measure human-LLM judge alignment](https://labs.arize.com/pr-preview/pr-27/blog/measuring-human-llm-judge-alignment.md)
- [What Jev's probabilities reveal that repeated LLM judgments miss](https://labs.arize.com/pr-preview/pr-27/blog/jev-llm-judge-consistency.md)

## Related research

- Tan, S., Zhuang, S., Montgomery, K., et al. (2025). [JudgeBench: A Benchmark for Evaluating LLM-based Judges](https://arxiv.org/abs/2410.12784). ICLR 2025. Tests judges on hard pairs, where many strong models barely beat chance.
- Liu, Y., Iter, D., Xu, Y., et al. (2023). [G-Eval: NLG Evaluation using GPT-4 with Better Human Alignment](https://arxiv.org/abs/2303.16634). EMNLP 2023. Weights each possible score by the judge's token probability, which gives finer-grained scores than taking the single most likely one.

## References

- Zheng, L., Chiang, W\.-L., Sheng, Y., et al. (2023). [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685). NeurIPS 2023 Datasets and Benchmarks Track.
- Bavaresco, A., Bernardi, R., Bertolazzi, L., et al. (2025). [LLMs instead of Human Judges? A Large Scale Empirical Study across 20 NLP Evaluation Tasks](https://arxiv.org/abs/2406.18403). ACL 2025.
- Panickssery, A., Bowman, S. R., and Feng, S. (2024). [LLM Evaluators Recognize and Favor Their Own Generations](https://arxiv.org/abs/2404.13076). NeurIPS 2024.
- Thakur, A. S., Choudhary, K., Ramayapally, V. S., Vaidyanathan, S., and Hupkes, D. (2025). [Judging the Judges: Evaluating Alignment and Vulnerabilities in LLMs-as-Judges](https://arxiv.org/abs/2406.12624). GEM Workshop at ACL 2025.
- Cohen, J. (1960). [A Coefficient of Agreement for Nominal Scales](https://doi.org/10.1177/001316446002000104). Educational and Psychological Measurement, 20(1).
