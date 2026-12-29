"""Writes the data behind the summary page to `dashboard/.build/summary/`, one JSON file per dataset.

Every price, context window, and length comes from `src/models.py` and OpenRouter's public model listing, fetched
when this runs. Run `uv run --frozen python -m dashboard.summary_data` from the study directory.
"""

import datetime
import json
import math
import pathlib

import httpx
import pandas as pd

from src import position, speed
from src.models import MODELS, QUESTION_TOKEN_RESERVE

OUT = pathlib.Path("dashboard/.build/summary")
ASSUMED_JUDGE_OUTPUT_TOKENS = 5_000
"""Output tokens per trace assumed for a Claude judge: five answers with quotes, plus adaptive thinking at effort
high, which bills as output. Replace it with the measured median once runs exist."""
LENGTHS = [5_000, 10_000, 25_000, 50_000, 100_000, 200_000, 500_000, 1_000_000, 2_000_000, 5_000_000]
SAMPLE_SIZES = [100, 150, 200, 250, 300, 400, 500, 750, 1000]
PREVALENCES = [0.1, 0.2, 0.4]
MAIN_RUN_TRACES = 250
MAIN_RUN_LENGTHS = {10_000: 0.5, 50_000: 0.25, 150_000: 0.15, 500_000: 0.07, 2_000_000: 0.03}
"""An assumed mix of trace lengths for a 250-trace labelled set, for the main run's cost only. Replace it with the
real mix after `make datasets`."""
PROVIDER = {"decision": "OpenRouter Decisions API", "llm": "Anthropic Messages API"}


def _write(name: str, rows: list[dict], meta: list[dict]) -> None:
    code = pathlib.Path(__file__).read_text()
    meta = [{"label": "summary_data.py", "value": code, "type": "code", "lang": "python"}, *meta]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, indent=1))


def _budget(name: str) -> int:
    return MODELS[name].context_tokens - QUESTION_TOKEN_RESERVE


def _measured_output_tokens() -> dict[str, int]:
    """Each Claude judge's median output tokens per trace on the speed probe, where it ran."""
    measured = {}
    for name, model in MODELS.items():
        path = speed.RESULTS / f"{name}.jsonl"
        if model.kind != "llm" or not path.exists():
            continue
        with open(path) as f:
            tokens = [
                (result.get("usage") or {}).get("output_tokens")
                for result in (json.loads(line)["result"] for line in f)
                if "error" not in result
            ]
        tokens = sorted(t for t in tokens if t)
        if tokens:
            measured[name] = int(pd.Series(tokens).median())
    return measured


MEASURED_OUTPUT_TOKENS = _measured_output_tokens()


def _output_tokens(name: str) -> int:
    if MODELS[name].kind != "llm":
        return 0
    return MEASURED_OUTPUT_TOKENS.get(name, ASSUMED_JUDGE_OUTPUT_TOKENS)


def _output_note() -> str:
    measured = ", ".join(f"{name} {tokens:,}" for name, tokens in MEASURED_OUTPUT_TOKENS.items())
    if not measured:
        return f"{ASSUMED_JUDGE_OUTPUT_TOKENS:,} per trace assumed for Claude judges"
    return (
        f"Claude judges' median per trace on the speed probe: {measured}; "
        f"{ASSUMED_JUDGE_OUTPUT_TOKENS:,} assumed for any judge not yet probed"
    )


def _trace_cost(name: str, tokens: int) -> float:
    model = MODELS[name]
    return model.price.cost(tokens, _output_tokens(name), model.requests_per_trace())


def models() -> None:
    fetched = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for name, model in MODELS.items():
        snapshot, uptime = None, None
        if model.kind == "decision":
            listing = httpx.get(f"https://openrouter.ai/api/v1/models/{model.model_id}/endpoints", timeout=30).json()
            endpoints = (listing.get("data") or {}).get("endpoints") or []
            if endpoints:
                snapshot = endpoints[0]["name"].split("|")[-1].strip()
                uptime = endpoints[0].get("uptime_last_1d")
        price = model.price
        rows.append(
            {
                "run": name,
                "model_id": model.model_id,
                "kind": "decision model" if model.kind == "decision" else "Claude judge",
                "provider": PROVIDER[model.kind],
                "snapshot": snapshot or model.model_id,
                "uptime_last_day_pct": uptime,
                "context_tokens": model.context_tokens,
                "reads": "message list" if model.state_format == "messages" else "transcript",
                "cites_evidence": model.returns_evidence,
                "input_usd_per_mtok": price.input_per_mtok,
                "output_usd_per_mtok": price.output_per_mtok,
                "usd_per_request": price.per_request,
                "long_prompt_rule": (
                    f"tokens past {price.long_prompt_tokens:,} at ${price.long_input_per_mtok}/M"
                    if price.marginal
                    else f"prompts over {price.long_prompt_tokens:,} at ${price.long_input_per_mtok}/M in, "
                    f"${price.long_output_per_mtok}/M out"
                    if price.long_prompt_tokens
                    else ""
                ),
                "output_tokens_per_trace": _output_tokens(name) if model.kind == "llm" else None,
                "output_tokens_from": (
                    None
                    if model.kind != "llm"
                    else "speed probe median"
                    if name in MEASURED_OUTPUT_TOKENS
                    else "assumed"
                ),
                "default_run": name in ("raven-1", "jev-1.14", "gemini-decision-2", "luna", "d1.3-ultra")
                or model.kind == "llm",
            }
        )
    _write(
        "models",
        rows,
        [
            {"label": "Prices and windows", "value": "src/models.py, list prices on 2026-12-18"},
            {"label": "Snapshots and uptime", "value": f"OpenRouter /api/v1/models/<id>/endpoints, fetched {fetched}"},
            {"label": "raven-1 price", "value": "Paid price; the free tier ends 2027-01-01 00:00 UTC"},
        ],
    )


def cost_by_length() -> None:
    rows = []
    for name in MODELS:
        for tokens in LENGTHS:
            fits = tokens <= _budget(name)
            rows.append(
                {
                    "run": name,
                    "trace_tokens": tokens,
                    "fits": fits,
                    "usd_per_trace": round(_trace_cost(name, tokens), 6) if fits else None,
                    "usd_per_1k_traces": round(1000 * _trace_cost(name, tokens), 3) if fits else None,
                }
            )
    opus = {r["trace_tokens"]: r["usd_per_trace"] for r in rows if r["run"] == "opus-5.5"}
    for row in rows:
        frontier = opus.get(row["trace_tokens"])
        row["opus_cost_multiple"] = (
            round(frontier / row["usd_per_trace"], 1) if frontier and row["usd_per_trace"] else None
        )
    _write(
        "cost_by_length",
        rows,
        [
            {"label": "Output tokens", "value": _output_note()},
            {"label": "Fits", "value": f"trace length at most the context window minus {QUESTION_TOKEN_RESERVE:,}"},
        ],
    )


def power() -> None:
    """Analytic precision of balanced accuracy at accuracy 0.8, and the paired gap detectable at 80% power."""
    rows = []
    for n in SAMPLE_SIZES:
        for prevalence in PREVALENCES:
            se = 0.5 * math.sqrt(0.16 / (n * prevalence) + 0.16 / (n * (1 - prevalence)))
            rows.append(
                {
                    "traces": n,
                    "prevalence": prevalence,
                    "ci_half_width": round(1.96 * se, 4),
                    "detectable_gap": round(2.8 * se * math.sqrt(2 * (1 - 0.5)), 4),
                }
            )
    _write(
        "power",
        rows,
        [
            {"label": "Assumptions", "value": "accuracy 0.8 on both labels; two models' correctness correlated 0.5"},
            {"label": "Detectable gap", "value": "80% power, 5% two-sided, paired on the same traces"},
        ],
    )


def study_cost() -> None:
    """The cost of the main run and the full position test, per model, at list prices."""
    needles = 2 * position.NEEDLES
    rows = []
    for name in MODELS:
        main = sum(
            share * MAIN_RUN_TRACES * _trace_cost(name, tokens)
            for tokens, share in MAIN_RUN_LENGTHS.items()
            if tokens <= _budget(name)
        )
        grid = sum(
            needles * len(position.DEPTHS) * _trace_cost(name, length)
            for length in position.LENGTHS
            if length <= _budget(name)
        )
        rows.append({"run": name, "main_run_usd": round(main, 2), "position_test_usd": round(grid, 2)})
    _write(
        "study_cost",
        rows,
        [
            {"label": "Main run", "value": f"{MAIN_RUN_TRACES} traces in an assumed length mix: {MAIN_RUN_LENGTHS}"},
            {
                "label": "Position test",
                "value": f"{needles} needles x {len(position.DEPTHS)} depths x lengths {position.LENGTHS}, "
                "each model only at the lengths it fits; the needle-alone baseline is left out",
            },
            {"label": "Output tokens", "value": _output_note()},
        ],
    )


def speed_table() -> None:
    """The speed probe's table, `analysis/speed/speed_by_length.csv`, with the code that measured it."""
    path = speed.ANALYSIS / "speed_by_length.csv"
    if not path.exists():
        return
    frame = pd.read_csv(path).drop(columns=["errors"])
    rows = json.loads(frame.to_json(orient="records"))
    with open(speed.SPEED / "traces.jsonl") as f:
        built = [json.loads(line) for line in f]
    _write(
        "speed",
        rows,
        [
            {"label": "speed.py", "value": pathlib.Path(speed.__file__).read_text(), "type": "code", "lang": "python"},
            {
                "label": "Trajectories",
                "value": f"{len(built)} synthetic, {speed.REPEATS} at each of {speed.LENGTHS} approximate tokens",
            },
            {"label": "Measure", "value": "wall-clock seconds for all five questions, one trajectory at a time"},
            {
                "label": "Measured",
                "value": datetime.datetime.fromtimestamp(path.stat().st_mtime, datetime.UTC).strftime("%Y-%m-%d"),
            },
        ],
    )


if __name__ == "__main__":
    models()
    cost_by_length()
    power()
    study_cost()
    speed_table()
    print(f"Wrote {len(list(OUT.glob('*.json')))} datasets to {OUT}/.")
