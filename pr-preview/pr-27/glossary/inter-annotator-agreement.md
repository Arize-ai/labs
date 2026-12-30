# Inter-annotator agreement

The degree to which independent annotators assign the same labels to the same items.

Annotation · Updated Dec 30, 2026

Also called: IAA, inter-rater reliability, inter-coder reliability.

In statistics and machine learning, **inter-annotator agreement** is the degree to which independent annotators assign the same labels to the same items. It is usually reported as a chance-corrected coefficient such as Cohen’s kappa (κ), which is 1 when annotators always agree and 0 when they agree only as often as chance predicts ([Cohen, 1960](https://doi.org/10.1177/001316446002000104)).

The correction matters because two annotators agree often by luck when one label is common. Suppose two people label 100 LLM responses as pass or fail and give the same label to 90. If half the responses pass, annotators labelling independently at their own rates would agree on about 50 by chance, and κ is 0.80. If 90% pass, chance alone gives 82 agreements, and the same 90 give κ = 0.44 (Figure 1). This is the prevalence paradox: high agreement with a low κ when one label dominates ([Feinstein and Cicchetti, 1990](https://pubmed.ncbi.nlm.nih.gov/2348207/)). At the extreme, an annotator who marks every item “pass” in a set with five failures agrees with a careful colleague 95% of the time, and κ is 0.

**Figure: Same agreement, different kappa**

Illustrative data: annotators A and B label the same 100 items and disagree on 10, in both tables. When 90% of items pass, two annotators who each say "pass" 90% of the time would agree on 82 items by chance alone, so the same 90% agreement is only 8 of the 18 points available above chance: κ = 0.44, against 0.80 for balanced labels. Hover over or focus a cell or bar for the arithmetic.

Agreement between people is the reference point for an [LLM judge](https://labs.arize.com/pr-preview/pr-27/glossary/llm-as-a-judge.md). On the first turn of MT-Bench conversations, GPT-4’s pairwise verdicts agreed with expert human judges 66% of the time, against 63% between the experts themselves, with votes that flipped when the two answers were swapped ([position bias](https://labs.arize.com/pr-preview/pr-27/glossary/position-bias.md)) counted as ties. Excluding ties, the figures were 85% and 81%, where chance is 50% ([Zheng et al., 2023](https://arxiv.org/abs/2306.05685)). Human agreement does not cap a judge’s accuracy, though: in simulations, a model can agree with the true labels more often than noisy annotators agree with each other ([Richie et al., 2022](https://aclanthology.org/2022.bionlp-1.26/)). Low agreement often traces to the rubric: vague criteria, missing context or a label that combines several concepts. Some items have more than one defensible answer, and treating that variation as noise discards information ([Plank, 2022](https://arxiv.org/abs/2211.02570)).

**In practice:** have at least two people label a representative subset independently. Report raw agreement, κ or α, the label counts and the confusion matrix together, since κ alone hides prevalence and which labels people confuse. Compare the judge with each annotator separately, using the same items and the same metric as for human–human agreement, rather than adding the judge to the pool and reporting one coefficient for the mixed panel. Read the disagreements, revise the rubric, and measure again; [our guide to human–LLM judge alignment](https://labs.arize.com/pr-preview/pr-27/blog/measuring-human-llm-judge-alignment.md) walks through this loop. The common verbal scale, in which κ from 0.61 to 0.80 is “substantial” and above 0.80 “almost perfect” ([Landis and Koch, 1977](https://doi.org/10.2307/2529310)), is a convention without empirical grounding. How much is enough depends on the task’s ambiguity and the cost of a wrong label.

**Formally,** for two annotators labelling $n$ items into categories $c = 1, \dots, k$, let $p_o$ be the proportion of items given the same label, and $p_{A,c}$ and $p_{B,c}$ the proportions each annotator assigns to category $c$. If the annotators labelled independently at those rates, they would agree with probability $p_e$, and Cohen’s κ is the share of the possible improvement over chance that they achieve:

$$
\begin{gathered} p_e = \sum_{c=1}^{k} p_{A,c}\, p_{B,c} \\ \kappa = \frac{p_o - p_e}{1 - p_e} \end{gathered}
$$

κ is negative when annotators agree less often than chance. Fleiss’ κ applies the same correction to any fixed number of raters per item ([Fleiss, 1971](https://doi.org/10.1037/h0031619)). Krippendorff’s α allows any number of annotators, missing labels and ordinal or interval scales, and is defined from observed and expected disagreement, $\alpha = 1 - D_o / D_e$ ([Hayes and Krippendorff, 2007](https://doi.org/10.1080/19312450709336664)).

## See also

**Terms**

- [LLM as a judge](https://labs.arize.com/pr-preview/pr-27/glossary/llm-as-a-judge.md)
- [Calibration](https://labs.arize.com/pr-preview/pr-27/glossary/calibration.md)
- [Position bias](https://labs.arize.com/pr-preview/pr-27/glossary/position-bias.md)

**Blog**

- [How to measure human-LLM judge alignment](https://labs.arize.com/pr-preview/pr-27/blog/measuring-human-llm-judge-alignment.md)

## Related research

- Artstein, R., and Poesio, M. (2008). [Inter-Coder Agreement for Computational Linguistics](https://aclanthology.org/J08-4004/). Computational Linguistics, 34(4). The standard survey of agreement coefficients for language data, and of how to choose and interpret them.
- Cicchetti, D. V., and Feinstein, A. R. (1990). [High agreement but low kappa: II. Resolving the paradoxes](https://pubmed.ncbi.nlm.nih.gov/2189948/). Journal of Clinical Epidemiology, 43(6). Proposes reporting agreement on positive and on negative labels separately, next to kappa.
- Calderon, N., Reichart, R., and Dror, R. (2025). [The Alternative Annotator Test for LLM-as-a-Judge: How to Statistically Justify Replacing Human Annotators with LLMs](https://arxiv.org/abs/2501.10970). arXiv. A statistical test for whether a model can stand in for a human annotator.

## References

- Cohen, J. (1960). [A Coefficient of Agreement for Nominal Scales](https://doi.org/10.1177/001316446002000104). Educational and Psychological Measurement, 20(1).
- Feinstein, A. R., and Cicchetti, D. V. (1990). [High agreement but low Kappa: I. The problems of two paradoxes](https://pubmed.ncbi.nlm.nih.gov/2348207/). Journal of Clinical Epidemiology, 43(6).
- Zheng, L., Chiang, W\.-L., Sheng, Y., et al. (2023). [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685). NeurIPS 2023 Datasets and Benchmarks.
- Richie, R., Grover, S., and Tsui, F. R. (2022). [Inter-annotator agreement is not the ceiling of machine learning performance: Evidence from a comprehensive set of simulations](https://aclanthology.org/2022.bionlp-1.26/). BioNLP 2022.
- Plank, B. (2022). [The 'Problem' of Human Label Variation: On Ground Truth in Data, Modeling and Evaluation](https://arxiv.org/abs/2211.02570). EMNLP 2022.
- Landis, J. R., and Koch, G. G. (1977). [The Measurement of Observer Agreement for Categorical Data](https://doi.org/10.2307/2529310). Biometrics, 33(1).
- Fleiss, J. L. (1971). [Measuring Nominal Scale Agreement Among Many Raters](https://doi.org/10.1037/h0031619). Psychological Bulletin, 76(5).
- Hayes, A. F., and Krippendorff, K. (2007). [Answering the Call for a Standard Reliability Measure for Coding Data](https://doi.org/10.1080/19312450709336664). Communication Methods and Measures, 1(1).
