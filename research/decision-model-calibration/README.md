# Decision model calibration

This study measures how often a decision model is right at a given confidence.
It compares the probability that Jev, Luna, or Gemini Decision 1 assigns to its
chosen label with two signals from large language models (LLMs). One is the
confidence an LLM reports with its answer. The other is how often it gives the
same answer across repeated calls. See the [study method](docs/method.md) for
the datasets, model versions, and statistical tests.

## Verify the results

Install [uv](https://docs.astral.sh/uv/) and run the following command from this
directory. You don't need API keys or the benchmark text.

```sh
make check
```

If `results/` is missing, the check downloads the
[published model answers][published-results] from Hugging Face at revision
`324c815183c8485b48dc9d1ac64669dfcba0c0e8`. The check rebuilds `analysis/`
from those answers and the expected labels in `labels/`. It also runs the
independent scripts in `checks/` and compares their output with
`checks/expected/`.

Arize Labs publishes its original results under CC BY 4.0. The benchmark
datasets have their own licenses. See the [dataset card][dataset-card] for
details.

## December 23 model refresh

The [refresh metrics](refresh-2026-12-23/metrics.json) compare the published
runs with `jev-1.16.0` and `gemini-decision-2` on the same 4,360 items. The
[model version notes](refresh-2026-12-23/model-versions.md) describe the two
releases and the GPT-6 Luna reference. The refresh uses the original prompts
and the same 202 disputed HaluBench labels.

To repeat the model calls, build the samples with `make datasets`, then run
the following commands with the corresponding API keys in your environment.
The runner stores the new answers under `data/refresh-2026-12-23/results/`
and can resume from answers already saved there.

```sh
JEV_DECISION_MODEL=jev-1.16.0 PYTHONPATH=. \
  uv run --frozen python refresh-2026-12-23/run.py jev
GEMINI_DECISION_MODEL=gemini-decision-2 PYTHONPATH=. \
  uv run --frozen python refresh-2026-12-23/run.py gemini
```

With the published answers in `results/` and the refresh answers in
`data/refresh-2026-12-23/results/`, run
`uv run --frozen python -m src.study.refresh` to rebuild the refresh metrics
and [cross-model accuracy comparisons](refresh-2026-12-23/accuracy-comparisons.json).

[published-results]: https://huggingface.co/datasets/arize-ai/labs-decision-model-calibration/resolve/324c815183c8485b48dc9d1ac64669dfcba0c0e8/decision-model-calibration-results.zip
[dataset-card]: https://huggingface.co/datasets/arize-ai/labs-decision-model-calibration

## Run models on the benchmark samples

Use `make check` to reproduce the committed analysis. Fresh API calls can return different answers.
Check the model IDs in the new results and the inputs in Phoenix if a run reuses an existing dataset.

1. From this directory, run `make datasets` to rebuild the benchmark samples.
2. Start [Phoenix](https://github.com/Arize-ai/phoenix) to record the runs as
   experiments. If Phoenix runs at an address other than `http://localhost:6006`,
   set `PHOENIX_BASE_URL`.
3. Set the API key for each model configuration you want to run.

   | Model configuration | Environment variable |
   | --- | --- |
   | `jev` | `TYPESAFE_API_KEY` |
   | `luna`, `sol-6.1`, `luna-llm`, `luna-llm-none` | `OPENAI_API_KEY` |
   | `opus-5.5` | `ANTHROPIC_API_KEY` |
   | `gemini` | `GOOGLE_GENERATIVE_AI_API_KEY` |

4. Run the planned configurations for your chosen model. For example, to run Jev,
   use `make run MODELS=jev`. The runner skips complete results files. To rerun
   one configuration, move its results file out of `results/` first.
5. Run `make analyze` to rebuild `analysis/`.
6. Run `make figures` to write charts to `figures/`.

## Find the code

The model clients are in [`src/models.py`](src/models.py), the dataset builders
are in [`src/datasets/`](src/datasets/), and the Phoenix experiment runner is
in [`src/runs.py`](src/runs.py). [`src/stats.py`](src/stats.py) contains the
statistical tests and calibration functions. Ruff prevents these modules from
importing the study code.

[`src/study/design.py`](src/study/design.py) specifies the runs. To add a
decision model, use `_ask_gemini` in `src/models.py` as an example and register
the model in `MODELS` and `DECISION_MODELS`. The analysis scripts are in
[`src/study/`](src/study/).
