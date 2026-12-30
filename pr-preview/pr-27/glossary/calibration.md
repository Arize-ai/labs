# Calibration

The degree to which a model's predicted probabilities match the observed frequency of correct predictions.

Evaluation · Updated Dec 30, 2026

Also called: Confidence calibration.

In machine learning, **calibration** is how well a model’s confidence matches how often it’s actually right. Weather forecasting is the classic example: of all the days a well-calibrated forecaster gives a 70% chance of rain, it rains on about 70%. US weather forecasters’ chances of rain come close to this ([Murphy and Winkler, 1977](https://doi.org/10.2307/2346866)).

**Figure: Three forecasts for the same 20 days**

Illustrative data: three forecasters each give one chance of rain for the same 20 days, and it rains on 14 (70%). Only Forecaster A's forecast matches how often it rained. Swap the forecaster for a model and rain for a correct answer, and this is calibration.

A forecaster, or a model, that’s right less often than its confidence suggests is _overconfident_. One that’s right more often is _underconfident_. Calibration is separate from accuracy: a model that’s right 60% of the time and always says it’s 60% sure is perfectly calibrated, just not very accurate.

Calibration matters whenever confidence decides what happens next. A common setup is to accept an [LLM judge’s](https://labs.arize.com/pr-preview/pr-27/glossary/llm-as-a-judge.md) verdicts automatically when it’s confident and send the rest to people. If the judge is overconfident, far more errors get through than its confidence promised. Language models tend to be overconfident when asked how sure they are ([Xiong et al., 2024](https://arxiv.org/abs/2306.13063)), and in [our tests of decision models](https://labs.arize.com/pr-preview/pr-27/blog/decision-model-calibration.md), one model was wrong on about 17% of its answers at 95% confidence or higher on two benchmarks.

**Figure: Auto-accepting an LLM judge's confident verdicts**

Illustrative data: two judges give the same confidence scores to 1,000 verdicts, so at any cutoff they accept the same ones and promise the same number of errors. The calibrated judge is right as often as it says. The overconfident judge is right only about 80% of the time even at 95% confidence or higher. Pick a cutoff to compare what gets through.

**In practice:** first decide which confidence you’re measuring. An LLM’s can be the probability of its answer’s tokens, a number it states when asked, or how often the same answer comes back across several samples, and each calibrates differently ([Xiong et al., 2024](https://arxiv.org/abs/2306.13063)). For chat models tuned with human feedback, the stated number is often better calibrated than the token probabilities ([Tian et al., 2023](https://arxiv.org/abs/2305.14975)). Then group the predictions by confidence and check how often each group was right. Plotted, that’s a _reliability diagram_. A calibrated model’s groups lie on the diagonal, and the average distance from it is the _expected calibration error_ (ECE).

**Figure: Reliability diagram**

Illustrative data: 100 predictions in five equal-width confidence bins of 20. Each square is one prediction, and each row of two is 10 percentage points of accuracy. Switch models to see each bin fill to its accuracy, and hover over or focus a bin for its statistics.

A low ECE isn’t enough. The 60% model above has an ECE of 0, but its confidence is the same for every answer, so it can’t pick out the answers to check. The Brier score, the mean squared difference between confidence and outcome, splits into a calibration term and a resolution term, which rewards confidence that separates right answers from wrong ones ([Murphy, 1973](https://doi.org/10.1175/1520-0450\(1973\)012%3C0595:ANVPOT%3E2.0.CO;2)).

**Formally,** a model that makes prediction $\hat{Y}$ with confidence $\hat{P}$ is perfectly calibrated if it’s correct with probability $p$ whenever its confidence is $p$ ([Guo et al., 2017](https://arxiv.org/abs/1706.04599)):

$$
\mathbb{P}\left(\hat{Y} = Y \mid \hat{P} = p\right) = p, \quad \forall p \in [0, 1]
$$

To estimate it, sort the $n$ predictions into $M$ bins by confidence. For each bin $B_m$, compare its accuracy with its mean confidence, where $\hat{p}_i$ is prediction $i$’s confidence and $\mathbf{1}(\cdot)$ is 1 when the prediction is correct and 0 otherwise:

$$
\begin{gathered} \operatorname{acc}(B_m) = \frac{1}{\lvert B_m \rvert} \sum_{i \in B_m} \mathbf{1}(\hat{y}_i = y_i) \\ \operatorname{conf}(B_m) = \frac{1}{\lvert B_m \rvert} \sum_{i \in B_m} \hat{p}_i \end{gathered}
$$

ECE weights each bin’s gap by its share of the predictions and sums them. It’s 0 for a perfectly calibrated model:

$$
\operatorname{ECE} = \sum_{m=1}^{M} \frac{\lvert B_m \rvert}{n} \, \bigl\lvert \operatorname{acc}(B_m) - \operatorname{conf}(B_m) \bigr\rvert
$$

The estimate depends on the bins. More bins give a finer but noisier estimate, and overconfident and underconfident predictions in the same bin cancel out. Bins that each hold the same number of predictions, rather than spanning the same width, rank models more consistently as the bin count changes ([Nixon et al., 2019](https://arxiv.org/abs/1904.01685)). The Brier score needs no bins ([Brier, 1950](https://doi.org/10.1175/1520-0493\(1950\)078%3C0001:VOFEIT%3E2.0.CO;2)):

$$
\operatorname{BS} = \frac{1}{n} \sum_{i=1}^{n} \bigl(\hat{p}_i - \mathbf{1}(\hat{y}_i = y_i)\bigr)^2
$$

Adjusting a model’s scores to match its accuracy is also called calibration. Temperature scaling divides the logits $z$ by one constant $T$ fit on labeled held-out data, so $\hat{p} = \max_k \operatorname{softmax}(z / T)_k$. It never changes which answer is chosen, so accuracy stays the same. Platt scaling and isotonic regression instead fit a logistic curve or a monotone step function from score to accuracy ([Guo et al., 2017](https://arxiv.org/abs/1706.04599)). A fit on one distribution needn’t hold on another: as inputs drift from the held-out data, calibration error rises, and post-hoc calibration can make it worse ([Ovadia et al., 2019](https://arxiv.org/abs/1906.02530)).

## See also

**Terms**

- [LLM as a judge](https://labs.arize.com/pr-preview/pr-27/glossary/llm-as-a-judge.md)
- [Inter-annotator agreement](https://labs.arize.com/pr-preview/pr-27/glossary/inter-annotator-agreement.md)

**Blog**

- [When, if ever, are decision models confidently wrong?](https://labs.arize.com/pr-preview/pr-27/blog/decision-model-calibration.md)
- [What Jev's probabilities reveal that repeated LLM judgments miss](https://labs.arize.com/pr-preview/pr-27/blog/jev-llm-judge-consistency.md)

## Related research

- Kadavath, S., Conerly, T., Askell, A., et al. (2022). [Language Models (Mostly) Know What They Know](https://arxiv.org/abs/2207.05221). arXiv. Finds that large pretrained language models are well calibrated on multiple-choice and true/false questions posed in the right format.

## References

- Murphy, A. H., and Winkler, R. L. (1977). [Reliability of Subjective Probability Forecasts of Precipitation and Temperature](https://doi.org/10.2307/2346866). Journal of the Royal Statistical Society, Series C (Applied Statistics).
- Xiong, M., Hu, Z., Lu, X., et al. (2024). [Can LLMs Express Their Uncertainty? An Empirical Evaluation of Confidence Elicitation in LLMs](https://arxiv.org/abs/2306.13063). ICLR 2024.
- Tian, K., Mitchell, E., Zhou, A., et al. (2023). [Just Ask for Calibration: Strategies for Eliciting Calibrated Confidence Scores from Language Models Fine-Tuned with Human Feedback](https://arxiv.org/abs/2305.14975). EMNLP 2023.
- Murphy, A. H. (1973). [A New Vector Partition of the Probability Score](https://doi.org/10.1175/1520-0450\(1973\)012%3C0595:ANVPOT%3E2.0.CO;2). Journal of Applied Meteorology.
- Guo, C., Pleiss, G., Sun, Y., and Weinberger, K. Q. (2017). [On Calibration of Modern Neural Networks](https://arxiv.org/abs/1706.04599). ICML 2017.
- Nixon, J., Dusenberry, M., Jerfel, G., et al. (2019). [Measuring Calibration in Deep Learning](https://arxiv.org/abs/1904.01685). arXiv.
- Brier, G. W. (1950). [Verification of Forecasts Expressed in Terms of Probability](https://doi.org/10.1175/1520-0493\(1950\)078%3C0001:VOFEIT%3E2.0.CO;2). Monthly Weather Review.
- Ovadia, Y., Fertig, E., Ren, J., et al. (2019). [Can You Trust Your Model's Uncertainty? Evaluating Predictive Uncertainty Under Dataset Shift](https://arxiv.org/abs/1906.02530). NeurIPS 2019.
