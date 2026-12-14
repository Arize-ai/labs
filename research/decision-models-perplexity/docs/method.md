# Method

The study reads each decision model's probability on the correct option and scores
it. Every number in the article is rebuilt from the saved answers by
[`src/study/analysis.py`](../src/study/analysis.py); this document records the
choices behind those numbers.

## Datasets

Each example is a decision: some context, a question, and a fixed list of options,
with one option marked correct (the "gold" option). The builders are in
[`src/datasets/`](../src/datasets/).

| Dataset | Source | Options | What it asks |
| --- | --- | --- | --- |
| DecisionBench | [`Hanno-Labs/decision-bench`](https://huggingface.co/datasets/Hanno-Labs/decision-bench) | 2 to 255 | 42 tasks across legal, finance, online safety, agent control and more |
| HaluBench | [`PatronusAI/HaluBench`](https://huggingface.co/datasets/PatronusAI/HaluBench) | always 2 | Is an answer faithful to its source passage, or a hallucination? |
| JevBench | [`fstandhartinger/jevbench`](https://github.com/fstandhartinger/jevbench) | 2 to 6 | A small independent benchmark that compares decision models |

- **DecisionBench** is used with `split="eval"`. One task,
  `online_safety/guardrails_moderation/ordinal_scoring/toxicity_severity`, is left
  out because its labels do not match its texts (`EXCLUDED_TASKS` in
  [`src/config.py`](../src/config.py)).
- **HaluBench** has passages, answers and labels but no instruction and no options,
  because it was built to test LLM judges. We turn each row into a decision: the
  passage, question and answer are the context, the instruction asks whether the
  answer is faithful, and the two options are *Faithful* and *Hallucinated*. The
  exact wording is in [`src/datasets/_halubench.py`](../src/datasets/_halubench.py).
  Its six sources are DROP, FinanceBench, RAGTruth, covidQA, halueval and pubmedQA;
  halueval holds 10,000 of the 14,900 questions.
- **JevBench** is read from GitHub at commit `609a664e81f46e03731600bd7bd9f1b7a61257c5`,
  so the data cannot change. *Not included in the current results* (see Limits).

A few rows whose option names exceed Gemini's 128-character limit, or carry
surrounding spaces, are dropped for every model so all models see the same rows
(`labels_are_valid`).

## Models

Three decision models, each queried through its provider's decisions API. All answer
in one pass and return a probability per option.

| Model | Model ID | Provider |
| --- | --- | --- |
| Jev | `jev-1.14.0` | TypeSafe (System One) |
| Luna | `gpt-6-luna` | OpenAI (Decisions) |
| Gemini Decision 1 | `gemini-decision-1` | Google (Decisions) |

Each provider is asked a *choice* question for unordered options (binary
classification and candidate selection) and a *score* question for an ordered scale
(ordinal scoring). The clients are in [`src/models.py`](../src/models.py).

## Runs

Every model answered every example once. For each answer we store the probability on
the correct option (`p_gold`), whether the highest-probability option was correct
(`correct`), the highest probability (`confidence`), and the full probability list.
A failed request stores its error message instead of stopping the run; a refusal is
one kind of failure. Answers are saved one file per dataset.

## How models are compared

Within each dataset, only the questions that **every answering model** got through
are scored; a question any model refused or failed is dropped for all of them
(`_fair` in [`src/study/analysis.py`](../src/study/analysis.py)). A model whose run
failed on an entire dataset is left out of that dataset rather than emptying it.

The **blind guesser** is a reference "model" that gives every option `1 / n`. A
useful model must beat it clearly. The blind guess is reported next to every
perplexity.

## Definitions

- **Confidence**: the highest probability the model put on any one option.
- **Confident and wrong**: a share of all answers where confidence is `0.9` or more
  and the chosen option was not correct.
- **Reliability band**: answers grouped by confidence into
  50–60, 60–70, 70–80, 80–90, 90–95, 95–99 and 99–100%. A calibrated model's accuracy
  within a band equals the band.

## Statistics

- **Perplexity**: `exp(-mean(ln p_gold))`. `1` is perfect; a value of `k` means the
  model was, on average, as unsure as a blind pick among `k` options.
- **Remaining uncertainty**: `mean(ln(1/p_gold) / ln(n_options))`. `0` is certain of
  the correct option, `1` is a blind guess. Unlike perplexity it is on the same scale
  whatever the number of options, so it may be averaged across questions and
  datasets. It is a proposal, not a standard metric.
- **The floor.** A probability below `0.01` is raised to `0.01` before scoring, so an
  exact zero (two of the three models round to two decimals) scores like a blind pick
  among 100 options rather than making perplexity infinite. The model ranking is the
  same at floors of `0.01`, `0.001` and `0.0001` (`analysis/floor_sensitivity.json`).
  The **blind guess itself is scored without the floor**, because `1 / n` is an exact
  probability, not a rounded API output; so on DecisionBench it is 7.42, where
  applying the floor would give 7.14.

## Limits of the design

- **JevBench is not in the current results.** The Jev run stopped partway when the
  TypeSafe API credits ran out, leaving JevBench without a complete set of three
  models. It will be rerun and added before the answers are published.
- **The HaluBench wording is ours.** A different instruction or option naming could
  move the numbers.
- **One version of each model, one prompt per task,** answered once. Fresh calls can
  differ.
- **Labels are taken as given,** apart from the one excluded DecisionBench task.

## Dataset licenses

Arize Labs publishes its original results under CC BY 4.0. DecisionBench, HaluBench
and JevBench each carry their own licenses and terms; see their dataset pages before
reusing their contents.
