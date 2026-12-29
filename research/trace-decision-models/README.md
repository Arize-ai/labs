# Stress-testing trajectory evaluators

A trajectory evaluator reads an agent's whole run and answers questions about it. To be useful it
has to take in long runs and cost little per trace. This study stress-tests three designs against
those two demands: an LLM judge that reads everything (Claude Haiku 5.5), decision models with a
fixed window (Jev 1.14, Gemini Decision 2, GPT-6 Luna Decisions and Liquid d1.3-ultra), and
LangChain's raven-1, which retrieves the relevant messages before it reads. A cheap model reading the
trace in pieces is the baseline they have to beat. Opus 5.5 and Sonnet 5.5 cost too much to be
candidates. Their TRAIL results stay as a ceiling, and they run only when named.

Start with [the stress tests](docs/stress-tests.md): the premise, the ground rules, a review of the
work so far, each test, and the plan and budget for what's left. Then see the [study method](docs/method.md) and the [research plan][plan].

Sign off the [analysis plan](docs/analysis-plan.md) before labelling or running anything.

[plan]: https://app.notion.com/p/43a6abf4ec3c8185b9f4fa77589f9fa7

## Verify the analysis code

Install [uv](https://docs.astral.sh/uv/) and run the following command from this directory. You
don't need API keys or traces.

```sh
make check
```

The check runs the metric tests in `tests/`, which compare the metrics with scikit-learn, then analyzes the synthetic runs in `fixtures/` and compares the tables with
`fixtures/expected/`. It also rebuilds the position test from `fixtures/position/source/` and checks
its data and tables. The fixture answers are random, so their numbers mean nothing. Once real
results are published, the check will also rebuild `analysis/` from them.

## Run the benchmark

1. Label 200 to 300 traces in [Phoenix](https://github.com/Arize-ai/phoenix). Annotate each
   trace's root span with a `HUMAN` annotation for each question in
   [`src/questions.py`](src/questions.py). If you label evidence, put the supporting message
   indices in the annotation's metadata as `evidence`.
2. Export the traces and labels to `data/`, which Git ignores. If Phoenix runs at an address other
   than `http://localhost:6006`, set `PHOENIX_BASE_URL`.

   ```sh
   make datasets PROJECT=my-agent
   ```

3. Set `OPENROUTER_API_KEY` for the decision models. For the Claude judges, run `ant auth login` or set
   `ANTHROPIC_API_KEY`.
4. Run the models. With no `MODELS`, the runner asks raven-1, Jev 1.14, Gemini Decision 2, Luna,
   d1.3-ultra and Haiku 5.5. Sonnet 5.5 and Opus 5.5 run only when named. To measure repeatability, rerun a tenth of the traces
   with `ARGS="--tag repeat --limit 30"`.
   It appends to `results/<run>.jsonl` and skips trajectories that a run has already answered.

   ```sh
   make run MODELS=raven-1
   make run MODELS="d1.3-ultra jev-1.14" ARGS="--fit truncate"
   make run ARGS="--limit 5"   # Try a few trajectories first.
   ```

5. Rebuild the comparison in `analysis/`. Start with `analysis/report.md`.

   ```sh
   make analyze
   ```

## Run the position test

The position test pads short labelled trajectories with clean ones and moves the event through
them. See [the method](docs/method.md#position-test).

1. Build `data/position/` from the labelled set. The build prints how many trajectories fit each
   model and their input cost at list prices. Haiku 5.5 costs five times as much per token past
   100k tokens, so try long builds on it small first.

   ```sh
   make position
   make position ARGS="--needles 3 --lengths 16000 200000"
   ```

2. Run the models and rebuild `analysis/position/`.

   ```sh
   make position-run MODELS="raven-1 luna gemini-decision-2"
   make position-analyze
   ```

## Measure speed

No provider publishes speed for these models, so the speed probe measures it on synthetic
trajectories at 10k, 50k and 200k tokens, three of each. See [the method](docs/method.md#speed-probe).
It ran once, on December 18, for about $7 at list prices, nearly all of it on Opus 5.5 and Sonnet 5.5,
which no longer run by default.

```sh
make speed
make speed-run
make speed-analyze
```

`speed-run` asks about one trajectory at a time, so calls don't wait on each other. Run several
models at once in separate shells to save time.

## Run on TRAIL

[TRAIL](https://huggingface.co/datasets/PatronusAI/TRAIL) gives 148 public traces with expert error
labels, asked about with their own ten questions. See [the method](docs/method.md#trail-suite).
Its terms forbid resharing the data, so keep `data/trail/` local and publish only aggregate scores.

1. Accept the terms on Hugging Face, then download the two parquet files from the dataset's
   `data/` folder into `data/trail/raw/data/`.
2. Import, run, and analyze. A run of every model costs about $40: the Claude judges billed $38.96
   in December 2026, $25.75 of it on Opus 5.5. The import's estimate is low, because TRAIL's code
   and JSON take about 1.5 times the four-characters-a-token estimate.

   ```sh
   make trail
   make trail-run MODELS=raven-1
   make trail-analyze
   ```

## Stress-test evidence at length

The projection suite plants events in synthetic trajectories of 16k, 128k and 1M tokens and checks
whether a model answers right and, if it cites messages, cites them. See
[the method](docs/method.md#projection-suite). `MODEL` defaults to raven-1; any model in
`src/models.py` works, and [the stress tests](docs/stress-tests.md#run-a-stress-test-on-another-model)
give each one's cost. E0, which checks raven-1's stability, is about 120 requests; E4 is 438 a model.

```sh
make projection
make projection-run CONDITIONS="e0-base e0-repeat e0-batch1 e0-batch10"
make projection-run CONDITIONS=e4 MODEL=raven-1
make projection-analyze
```

## Track the findings

The findings dashboard is a private Claude artifact: https://claude.ai/artifact/6jm5PhthaKeLiYEz9CPvAU. It charts every table in `analysis/` and the dated log in [`docs/findings.csv`](docs/findings.csv). Its top two sections show real runs: TRAIL, from `analysis/trail/`, and raven-1's projection suite, from `analysis/projection/`. The sections below them still show the synthetic fixture tables, under a banner that marks them as sample data.

After `make analyze`, replace the dashboard's attached files with the new `analysis/*.csv` and `docs/findings.csv`, and remove the sample banner from [`dashboard/index.html`](dashboard/index.html), the page's source. Claude can do this when asked.

## Find the code

| File | Contents |
| --- | --- |
| [`src/questions.py`](src/questions.py) | The typed questions, with their scope and labels |
| [`src/traces.py`](src/traces.py) | The Phoenix export, transcript rendering, and truncation |
| [`src/models.py`](src/models.py) | The OpenRouter Decisions client and the Opus 5.5 judge |
| [`src/runs.py`](src/runs.py) | The resumable runner |
| [`src/metrics.py`](src/metrics.py) | Scores, calibration, evidence overlap, and bootstrap intervals |
| [`src/analyze.py`](src/analyze.py) | The comparison tables, cascade simulation, and report |
| [`src/position.py`](src/position.py) | The position test's builder and tables |
| [`src/speed.py`](src/speed.py) | The speed probe's trajectories and table |
| [`src/trail.py`](src/trail.py) | The TRAIL importer and its category mapping |
| [`src/projection.py`](src/projection.py) | The projection suite's topics, runner and tables |
| [`dashboard/index.html`](dashboard/index.html) | The findings dashboard's page |
| [`docs/stress-tests.md`](docs/stress-tests.md) | The premise, the three designs and every stress test, with its status |
| [`docs/findings.csv`](docs/findings.csv) | The dated findings log |

To add a decision model from OpenRouter, add a `Model` to `MODELS` in `src/models.py`. List the
available models with `curl 'https://openrouter.ai/api/v1/models?output_modalities=decisions'`.
