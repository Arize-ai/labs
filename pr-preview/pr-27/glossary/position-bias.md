# Position bias

The tendency of an LLM judge to favor a candidate answer because of where it appears in the prompt rather than because of its content.

Evaluation · Updated Dec 30, 2026

Also called: Order bias, positional bias.

In machine learning, **position bias** is the tendency of an [LLM judge](https://labs.arize.com/pr-preview/pr-27/glossary/llm-as-a-judge.md) to prefer a candidate answer because of where it appears in the prompt rather than what it says. The standard check is the _swap test_: ask the judge to compare answers A and B, then ask again with B first. A judge without position bias picks the same answer both times. A biased judge’s verdict follows the slot, either the first (a _primacy_ preference) or the last (a _recency_ preference).

**Figure: The swap test**

The judge sees the same pair twice, once with A in slot 1 and once with B in slot 1. An answer wins only if it wins in both orders, and any other result counts as a tie, as in Zheng et al. (2023). When the verdict follows the slot, the slot it followed gives the bias its direction: slot 1 is a primacy preference, slot 2 a recency preference. A tie in either order also scores a tie. Hover over a cell for the two picks behind it.

The direction depends on the judge, the prompt and the task. GPT-4 favored the first answer and ChatGPT the second ([Wang et al., 2024](https://arxiv.org/abs/2305.17926)). Across 15 judges, some leaned toward primacy and others toward recency, and some judges leaned different ways on different benchmarks ([Shi et al., 2025](https://arxiv.org/abs/2406.07791)).

The effect is large enough to change results. With ChatGPT as the judge, Vicuna-13B beat ChatGPT on 2 of 80 questions when shown first and on 66 when shown second ([Wang et al., 2024](https://arxiv.org/abs/2305.17926)). On pairs of similar answers to MT-Bench questions, GPT-4 gave the same verdict in both orders 65% of the time and Claude-v1 23.8%, with Claude-v1 favoring the first answer in 75% of pairs ([Zheng et al., 2023](https://arxiv.org/abs/2306.05685)). In [our tests of decision models](https://labs.arize.com/pr-preview/pr-27/blog/decision-model-calibration.md) on JudgeBench, where every pair appears in both orders, Luna picked the first response 74% of the time and Gemini 60%. Luna’s bias also showed in its [confidence](https://labs.arize.com/pr-preview/pr-27/glossary/calibration.md): 41 of its 53 errors at 95% confidence or higher were first-position picks.

Flips concentrate where the answers are close in quality. GPT-4 kept its verdict on 67.5% of GPT-3.5 and Claude-v1 pairs but 98.8% of GPT-3.5 and LLaMA-13B pairs, a far more lopsided match ([Zheng et al., 2023](https://arxiv.org/abs/2306.05685)), and consistency rises with the quality gap across judges ([Shi et al., 2025](https://arxiv.org/abs/2406.07791)). On a leaderboard, the bias therefore mostly affects the order of systems that are close in quality. More candidates make it worse: going from pairs to lists of three, Claude-3.5-Sonnet’s positional consistency fell from 0.82 to 0.67 and GPT-3.5-Turbo’s from 0.70 to 0.34 ([Shi et al., 2025](https://arxiv.org/abs/2406.07791)).

**In practice:** run every pairwise comparison in both orders, declare a win only when the same answer wins twice, and count a flip as a tie ([Zheng et al., 2023](https://arxiv.org/abs/2306.05685)). Report the flip rate with the win rate. If the judge scores each answer, average each answer’s score over both orders, called _balanced position calibration_ ([Wang et al., 2024](https://arxiv.org/abs/2305.17926)). If two calls per pair cost too much, randomize the order per item, so the bias adds noise to each verdict without systematically favoring one system. Flipped pairs mark near-ties and ambiguous items, which makes them good candidates for human review; Wang et al. send the items whose verdicts vary most across orders to annotators.

**Formally,** let $w(q, x, y)$ be the answer the judge prefers for question $q$ with $x$ in the first slot and $y$ in the second. Over $N$ pairs $(q_i, a_i, b_i)$, _positional consistency_ is the share whose verdict survives the swap ([Shi et al., 2025](https://arxiv.org/abs/2406.07791)), and its complement is Wang et al.’s _conflict rate_:

$$
\operatorname{PC} = \frac{1}{N} \sum_{i=1}^{N} \mathbf{1}\bigl(w(q_i, a_i, b_i) = w(q_i, b_i, a_i)\bigr)
$$

Balanced position calibration scores answer $a$ as the mean of its scores in each slot, $\bar{s}(a) = \tfrac{1}{2}\bigl(s_1(a) + s_2(a)\bigr)$. Shi et al. also define _preference fairness_, a score from −1 for a judge that always picks the first slot to 1 for one that always picks the last, with 0 for no preference.

## See also

**Terms**

- [LLM as a judge](https://labs.arize.com/pr-preview/pr-27/glossary/llm-as-a-judge.md)
- [Calibration](https://labs.arize.com/pr-preview/pr-27/glossary/calibration.md)
- [Inter-annotator agreement](https://labs.arize.com/pr-preview/pr-27/glossary/inter-annotator-agreement.md)

**Blog**

- [When, if ever, are decision models confidently wrong?](https://labs.arize.com/pr-preview/pr-27/blog/decision-model-calibration.md)

## Related research

- Brocai, B., and Becker, M. (2026). [Pair Difficulty Matters: Rethinking Pairwise LLM-as-a-Judge Evaluation and Consistency](https://arxiv.org/abs/2609.37577). EMNLP 2026. Argues that position bias and other consistency measures are dominated by close pairs, which matter little for ranking accuracy.
- Kumar, V., Rathore, D., and Moitra, A. (2026). [All Verdicts are Not Equal: Rethinking LLM Judge Reliability](https://arxiv.org/abs/2610.12083). AACL-IJCNLP 2026. Finds that swapping the order flips most verdicts on hard tasks, derives the ceiling this puts on a judge's accuracy, and argues for measuring reliability per item rather than per judge.

## References

- Wang, P., Li, L., Chen, L., et al. (2024). [Large Language Models are not Fair Evaluators](https://arxiv.org/abs/2305.17926). ACL 2024.
- Zheng, L., Chiang, W\.-L., Sheng, Y., et al. (2023). [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685). NeurIPS 2023 Datasets and Benchmarks Track.
- Shi, L., Ma, C., Liang, W., et al. (2025). [Judging the Judges: A Systematic Study of Position Bias in LLM-as-a-Judge](https://arxiv.org/abs/2406.07791). AACL-IJCNLP 2025.
