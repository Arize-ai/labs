# Decision model calibration

A decision model answers a choice question with a probability for each label. This project measures how well
that probability predicts whether the answer is right, and compares it with two confidence signals from an LLM:
the confidence the LLM reports, and the agreement across its repeated answers.

Three decision models (Jev, Luna, and Gemini Decision 1) and four LLM configurations answer the same items from
three benchmarks. [`docs/method.md`](docs/method.md) has the datasets, models, definitions, and tests. This
folder has no commentary on the results.

## What's here

| Path | Contents |
| --- | --- |
| `src/` | The code. See [Reusable modules](#reusable-modules). |
| `results/` | Every model's raw answer to every item: label, probabilities, model ID, token usage, and latency. |
| `labels/` | Each item's ID, expected label, and metadata. No dataset text. |
| `analysis/` | The numbers computed from `results/` and `labels/`. |
| `checks/` | A second implementation of the numbers, and the output it must print. |
| `docs/method.md` | The method. `docs/plans/` has the tests that were fixed before a run. |

## Verify the numbers

You don't need an API key or the dataset text. Install [uv](https://docs.astral.sh/uv/), then run this command:

```sh
make check
```

`check` rebuilds `analysis/` from `results/` and `labels/` and fails if a file differs from the commit. It then
runs each script in `checks/` and fails if the output differs from `checks/expected/`. The scripts in `checks/`
share no code with `src/`. The run takes about eight minutes, most of it in the bootstrap resampling.

## Rerun the study

Run every command from this folder.

1. To download the benchmarks and rebuild the datasets, run this command. The build is seeded and the benchmark
   revisions are pinned, so it produces the items that `results/` refers to.

   ```sh
   make datasets
   ```

2. Start a [Phoenix](https://github.com/Arize-ai/phoenix) server and set `PHOENIX_BASE_URL` to its address. Each
   run is recorded as a Phoenix experiment. Default: `http://localhost:6006`.

3. Set the API key for each model you run:

   | Model | Environment variable |
   | --- | --- |
   | `jev` | `TYPESAFE_API_KEY` |
   | `luna`, `sol-6.1`, `luna-llm`, `luna-llm-none` | `OPENAI_API_KEY` |
   | `opus-5.5` | `ANTHROPIC_API_KEY` |
   | `gemini` | `GOOGLE_GENERATIVE_AI_API_KEY` |

4. To ask a model every question the study plans for it, run this command:

   ```sh
   make run MODELS="jev"
   ```

   `run` skips a run whose file in `results/` is complete. To call the model again, delete or rename that file.
   To try a model on a few items without recording anything in Phoenix, run
   `uv run python -m src run jev --limit 2`.

5. To rebuild `analysis/` and draw the charts into `figures/`, run these commands:

   ```sh
   make analyze
   ```

   ```sh
   make figures
   ```

## Reusable modules

Four modules know nothing about this study. To reuse one in another project, copy it and name this project as
its source. A lint rule stops them from importing `src.study`.

| Module | Interface | What it does |
| --- | --- | --- |
| `src/models.py` | `ask(model, item)` | Asks a decision model or an LLM one choice question and returns the answer in one shape for every provider. |
| `src/datasets/` | `build_all()`, `load_items(name)`, `load_labels(name)` | Downloads pinned benchmark revisions and builds seeded samples of ProofWriter, JudgeBench, and HaluBench as choice questions. |
| `src/runs.py` | `run(model, dataset, variant)`, `load(dataset, run)` | Runs a model on a dataset as a resumable Phoenix experiment, and loads a run joined to its labels. |
| `src/stats.py` | Functions | Calibration error, Wilson and cluster-bootstrap intervals, Fisher exact tests, Holm adjustment, and out-of-fold recalibration. |

`src/study/` is specific to this project. `design.py` holds the models, datasets, variants, and definitions. Each
other file answers one question and writes one file in `analysis/`:

| File | Question |
| --- | --- |
| `calibration.py` | How well does each model's confidence predict that it is right, and does rescaling the confidence help? |
| `order_bias.py` | Does a verdict change with the order or names of the answer options? |
| `faithfulness.py` | How do the models do on a typical judge task with noisy labels? |
| `error_overlap.py` | Do the models get the same items wrong? |
| `error_patterns.py` | Which kinds of question draw confident errors? |
| `significance.py` | Which differences between models are statistically significant? |
| `repeats.py` | How does an LLM's reported confidence compare with the agreement across its repeated answers? |
| `second_sample.py` | Does a larger, preregistered sample rank the decision models? |
| `stability.py` | Does a decision model give the same answer twice? |

## Add a decision model

Add a function to `src/models.py` that returns a label and a probability for each label, register it in
`MODELS`, and add its name to `DECISION_MODELS` in `src/study/design.py`. `_ask_gemini` shows the shape.

## Datasets and licenses

This folder holds item IDs, labels, and model outputs, not the dataset text. JudgeBench is MIT licensed and
HaluBench is CC BY-NC 2.0. Check each dataset's page before you reuse it.
