# Decision model perplexity

This study measures how sure three decision models are when they decide, not just
how often they are right. For every decision it reads the probability the model put
on the correct option and scores it with **perplexity**, a metric that rewards
justified confidence and punishes confident mistakes. It compares Jev, Luna, and
Gemini Decision 1 across public benchmarks, and proposes **remaining uncertainty**, a
reading of perplexity that accounts for how many options each question offered.

See the [study method](docs/method.md) for the datasets, model versions, the floor,
and the metric definitions.

## Verify the results

Install [uv](https://docs.astral.sh/uv/) and run the following from this directory.
You don't need API keys.

```sh
make check
```

The check lints the code, rebuilds `analysis/` from the saved model answers, and
confirms it matches the committed JSON byte for byte.

> **Status.** The answers are not yet published to Hugging Face, and `RESULTS_SHA`
> in [`src/config.py`](src/config.py) is empty, so the check reads the answers from a
> local `data/` directory (git-ignored). Once the answers are published, pin
> `RESULTS_SHA` to the full commit SHA and the check will download them on its own,
> keyless, in CI. JevBench is not included yet: the Jev run was cut off when the
> TypeSafe credits ran out, and will be completed before the answers are published.

## Run the models on the benchmark samples

Fresh API calls can return different answers, so use `make check` to reproduce the
committed analysis. To run the models yourself:

1. Set the API key for each model you want to run.

   | Model configuration | Environment variable |
   | --- | --- |
   | `jev-1.14.0` | `TYPESAFE_API_KEY` |
   | `gpt-6-luna` | `OPENAI_API_KEY` |
   | `gemini-decision-1` | `GEMINI_API_KEY` |

2. Run `make run` to answer every dataset with every model, or `make run MODELS="gpt-6-luna gemini-decision-1"`
   for a subset. Answers are written to `data/`, one file per dataset, and a file
   that already exists is left in place.
3. Run `make analyze` to rebuild `analysis/` from the answers.
4. Run `make figures` to write PNG previews to `figures/`.

## Find the code

The metrics are in [`src/stats.py`](src/stats.py): `perplexity`,
`remaining_uncertainty`, and the geometric mean behind the blind guess. The model
clients are in [`src/models.py`](src/models.py), the dataset builders in
[`src/datasets/`](src/datasets/), and the runner in [`src/runs.py`](src/runs.py).
Ruff prevents these reusable modules from importing the study.

The analysis is in [`src/study/analysis.py`](src/study/analysis.py). `compute_all`
is a pure function from the answers table to every analysis object, so `make analyze`
and `make check` share one source of truth. Settings live in
[`src/config.py`](src/config.py).

Arize Labs publishes its original results under CC BY 4.0. The benchmark datasets
have their own licenses; see the [method](docs/method.md).
