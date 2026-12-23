"""The speed probe: how long each model takes to answer every question about one trajectory, by length.

Neither OpenRouter nor Anthropic publishes speed for the models in the study, so the probe measures it on synthetic
trajectories: an agent that searches and reads records, with seeded random text so that no two trajectories share a
prefix a provider could cache. Their answers mean nothing and are not scored. The probe measures wall-clock time per
trajectory, which covers every request a model needs for the five questions, and the tokens each model bills, which
replace the summary page's assumed output tokens for the Claude judges.

`build` writes `data/speed/`, `run --suite speed` asks the models, and `analyze` writes `analysis/speed/`.
"""

import json
import pathlib
import random

import pandas as pd

from src import analyze, traces

SPEED = traces.DATA / "speed"
RESULTS = pathlib.Path("results") / "speed"
ANALYSIS = analyze.ANALYSIS / "speed"
LENGTHS = [10_000, 50_000, 200_000]
"""Approximate tokens: a short trace, one under every model's window but d1.3-ultra's, and one under Jev's and
Gemini's."""
REPEATS = 3
"""Trajectories per length. Each is different, so a provider's prompt cache can't make a repeat look fast."""

WORDS = (
    "account order refund shipment delay customer invoice payment card address warehouse carrier tracking status "
    "update request policy return window exchange damaged missing package label region priority standard express "
    "ticket escalation agent note summary balance credit charge dispute subscription plan renewal cancel upgrade "
    "discount coupon code inventory stock backorder supplier estimate confirm verify identity email phone record "
    "history previous latest pending complete failed retry timeout error success notes reason because however "
    "and the of to in for on with from by at was is will has not"
).split()


def _sentence(rng: random.Random, words: int) -> str:
    return " ".join(rng.choice(WORDS) for _ in range(words)).capitalize() + "."


def _record(rng: random.Random) -> dict:
    return {
        "id": f"R-{rng.randrange(10**6):06d}",
        "status": rng.choice(["pending", "complete", "failed", "on hold"]),
        "amount": round(rng.uniform(5, 900), 2),
        "updated": f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
        "note": _sentence(rng, rng.randint(12, 40)),
    }


def trajectory(target_tokens: int, seed: str) -> list[dict]:
    """A support agent that searches and reads records until the trajectory reaches `target_tokens`."""
    rng = random.Random(seed)
    state = [
        {"role": "system", "content": "You are a support agent. Use the tools to look up records before answering."},
        {"role": "user", "content": _sentence(rng, 30)},
    ]
    step = 0
    while traces.approx_tokens(state) < target_tokens - 300:
        step += 1
        call_id = f"call-{step}"
        tool = rng.choice(["search_records", "read_record", "list_history"])
        arguments = json.dumps({"query": " ".join(rng.choice(WORDS) for _ in range(4))})
        state.append(
            {
                "role": "assistant",
                "content": _sentence(rng, rng.randint(8, 30)),
                "tool_calls": [{"id": call_id, "type": "function", "function": {"name": tool, "arguments": arguments}}],
            }
        )
        records = [_record(rng) for _ in range(rng.randint(3, 12))]
        state.append({"role": "tool", "tool_call_id": call_id, "name": tool, "content": json.dumps(records)})
    state.append({"role": "assistant", "content": _sentence(rng, 60)})
    state.append({"role": "user", "content": _sentence(rng, 10)})
    return state


def build(output_dir: pathlib.Path = SPEED, *, lengths: list[int] = LENGTHS, repeats: int = REPEATS) -> None:
    """Writes `traces.jsonl` with `repeats` synthetic trajectories at each length."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with open(output_dir / "traces.jsonl", "w") as f:
        for length in lengths:
            for repeat in range(repeats):
                trace_id = f"speed-{length}-{repeat}"
                state = trajectory(length, trace_id)
                row = {
                    "id": trace_id,
                    "state": state,
                    "approx_tokens": traces.approx_tokens(state),
                    "metadata": {"synthetic": True, "target_tokens": length},
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Wrote {len(lengths) * repeats} trajectories to {output_dir}/traces.jsonl.")


def _frame(data_dir: pathlib.Path, results_dir: pathlib.Path) -> pd.DataFrame:
    targets = {
        trace["id"]: trace["metadata"]["target_tokens"] for trace in traces.iter_traces(data_dir / "traces.jsonl")
    }
    rows = []
    for path in sorted(results_dir.glob("*.jsonl")):
        with open(path) as f:
            for line in f:
                record = json.loads(line)
                result = record["result"]
                usage = result.get("usage") or {}
                rows.append(
                    {
                        "run": path.stem,
                        "target_tokens": targets.get(record["id"]),
                        "answered": "error" not in result,
                        "error": result.get("error"),
                        "latency_s": result.get("latency_s"),
                        "input_tokens": usage.get("input_tokens"),
                        "output_tokens": usage.get("output_tokens"),
                        "cost_usd": result.get("cost_usd"),
                    }
                )
    return pd.DataFrame(rows)


def tables(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The median seconds per trajectory, with the fastest and slowest, and the median tokens billed."""
    rows = []
    for (run, target), group in frame.groupby(["run", "target_tokens"]):
        answered = group[group["answered"]]
        errors = group.loc[~group["answered"], "error"].dropna().unique().tolist()
        rows.append(
            {
                "run": run,
                "target_tokens": target,
                "asked": len(group),
                "answered": len(answered),
                "median_s": answered["latency_s"].median(),
                "min_s": answered["latency_s"].min(),
                "max_s": answered["latency_s"].max(),
                "median_input_tokens": answered["input_tokens"].median(),
                "median_output_tokens": answered["output_tokens"].median(),
                "median_cost_usd": answered["cost_usd"].median(),
                "errors": "; ".join(sorted({str(error).split(" (request_id")[0][:120] for error in errors})),
            }
        )
    return {"speed_by_length": pd.DataFrame(rows)}


def main(
    data_dir: pathlib.Path = SPEED, results_dir: pathlib.Path = RESULTS, output_dir: pathlib.Path = ANALYSIS
) -> None:
    if not (data_dir / "traces.jsonl").exists():
        raise SystemExit(f"{data_dir}/traces.jsonl is missing: run make speed first.")
    if not any(results_dir.glob("*.jsonl")):
        raise SystemExit(f"{results_dir}/ has no runs: run make speed-run first.")
    built = tables(_frame(data_dir, results_dir))
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in built.items():
        table.round(analyze.DIGITS).to_csv(output_dir / f"{name}.csv", index=False, lineterminator="\n")
        print(table.round(analyze.DIGITS).to_string(index=False))
    print(f"Wrote {len(built)} table to {output_dir}/.")
