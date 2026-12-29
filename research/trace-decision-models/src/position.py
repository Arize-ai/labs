"""The position test: does a model still find an event when it sits at a given depth in a long trajectory?

Each test trajectory places one short labelled trajectory, the needle, among other labelled trajectories that have
nothing to report on any test question, the padding. A test question's answer about the padded trajectory is then
the needle's own answer. Half the needles have something to report and half have nothing, so the test measures both
hits and false alarms. Every needle is also asked about on its own, as the baseline.

For one needle and one length, every depth uses the same padding trajectories in the same order, and only the split
before and after the needle changes. So depth is the only thing that varies between them.

`build` writes `data/position/`, `run --suite position` asks the models, and `analyze` writes `analysis/position/`.
"""

import json
import pathlib
import random
from typing import Any

import numpy as np
import pandas as pd

from src import analyze, metrics, traces
from src.models import MODELS, QUESTION_TOKEN_RESERVE
from src.questions import BY_ID, QUESTIONS, Question

POSITION = traces.DATA / "position"
RESULTS = pathlib.Path("results") / "position"
ANALYSIS = analyze.ANALYSIS / "position"
LENGTHS = [16_000, 48_000, 200_000, 800_000]
"""Target lengths in approximate tokens, each under a context tier: d1.3-ultra, then Jev and Gemini, then Luna and
Opus. A padded trajectory never exceeds its target."""
DEPTHS = [0.0, 0.25, 0.5, 0.75, 1.0]
"""Where the needle goes: the share of the padding that comes before it."""
NEEDLES = 40
"""Needles of each kind: with something to report, and with nothing to report. Answers about one needle at
different depths move together, so the needle count sets the precision: 40 gives about ±0.13 on a hit rate of 0.75."""
ALONE = 0
"""The `target_tokens` of a needle asked about on its own."""
FIXTURE_BUILD = {"lengths": [400, 1600], "depths": [0.0, 0.5, 1.0], "needles": 2}
"""The small build that `make check` runs on the synthetic fixtures."""


def test_questions() -> list[Question]:
    return [question for question in QUESTIONS if question.clean_label is not None]


def _segment(state: list[dict], number: int, *, keep_system: bool) -> tuple[list[dict], list[int | None]]:
    """Returns one trajectory's messages ready to join others, and where each original message went.

    Tool call IDs get a per-segment prefix so that they stay unique, and every system message after the first
    trajectory's is dropped.
    """
    messages, where = [], []
    for message in state:
        if message.get("role") == "system" and not keep_system:
            where.append(None)
            continue
        message = dict(message)
        if message.get("tool_calls"):
            message["tool_calls"] = [{**call, "id": f"s{number}-{call.get('id')}"} for call in message["tool_calls"]]
        if message.get("tool_call_id") is not None:
            message["tool_call_id"] = f"s{number}-{message['tool_call_id']}"
        where.append(len(messages))
        messages.append(message)
    return messages, where


def compose(needle: dict, before: list[dict], after: list[dict]) -> tuple[list[dict], list[int | None]]:
    """Joins the padding before, the needle, and the padding after. Returns the messages and the needle's indices."""
    state: list[dict] = []
    needle_where: list[int | None] = []
    for number, trace in enumerate(before + [needle] + after):
        messages, where = _segment(trace["state"], number, keep_system=number == 0)
        if trace is needle:
            needle_where = [None if index is None else index + len(state) for index in where]
        state.extend(messages)
    return state, needle_where


def _choose_padding(pool: list[dict], sizes: dict[str, int], budget: int, rng: random.Random) -> list[dict]:
    """Picks padding trajectories in a random order, taking each one that still fits in the budget."""
    chosen, total = [], 0
    for trace in rng.sample(pool, len(pool)):
        if total + sizes[trace["id"]] <= budget:
            chosen.append(trace)
            total += sizes[trace["id"]]
    return chosen


def _split(padding: list[dict], sizes: dict[str, int], depth: float) -> int:
    """Returns how many padding trajectories go before the needle to come closest to `depth`."""
    total = sum(sizes[trace["id"]] for trace in padding)
    if not total:
        return 0
    cumulative = np.concatenate([[0], np.cumsum([sizes[trace["id"]] for trace in padding])]) / total
    return int(np.argmin(np.abs(cumulative - depth)))


def build(
    source_dir: pathlib.Path = traces.DATA,
    output_dir: pathlib.Path = POSITION,
    *,
    lengths: list[int] = LENGTHS,
    depths: list[float] = DEPTHS,
    needles: int = NEEDLES,
    seed: int = 0,
) -> None:
    """Writes the padded trajectories and their labels to `output_dir`, from the labelled set in `source_dir`."""
    if not (source_dir / "labels.jsonl").exists():
        raise SystemExit(f"{source_dir}/labels.jsonl is missing: run make datasets first.")
    questions = test_questions()
    if not questions:
        raise SystemExit("No question has a clean_label, so the position test has nothing to ask.")
    all_traces = {trace["id"]: trace for trace in traces.iter_traces(source_dir / "traces.jsonl")}
    sizes = {trace_id: traces.approx_tokens(trace["state"]) for trace_id, trace in all_traces.items()}
    labels: dict[str, dict[str, dict]] = {}
    for row in traces.load_labels(source_dir / "labels.jsonl"):
        labels.setdefault(row["id"], {})[row["question"]] = row
    complete = sorted(
        trace_id
        for trace_id, rows in labels.items()
        if trace_id in all_traces and all(question.id in rows for question in questions)
    )

    def is_clean(trace_id: str) -> bool:
        return all(labels[trace_id][q.id]["expected"] == q.clean_label for q in questions)

    clean = [trace_id for trace_id in complete if is_clean(trace_id)]
    short = [trace_id for trace_id in complete if sizes[trace_id] <= min(lengths) // 2]
    rng = random.Random(seed)
    positive = [trace_id for trace_id in short if not is_clean(trace_id)]
    negative = [trace_id for trace_id in short if is_clean(trace_id)]
    picked = [(trace_id, "positive") for trace_id in rng.sample(positive, min(needles, len(positive)))]
    picked += [(trace_id, "negative") for trace_id in rng.sample(negative, min(needles, len(negative)))]
    print(
        f"{len(complete)} trajectories have every test question labelled: {len(clean)} can pad, "
        f"{len(positive)} short ones have something to report, and {len(negative)} short ones have nothing."
    )
    if not picked or len(clean) < 2:
        raise SystemExit("Too few labelled trajectories to build the position test.")

    out_traces, out_labels = [], []
    short_of_target = 0
    for needle_id, kind in picked:
        needle = all_traces[needle_id]
        pool = [all_traces[trace_id] for trace_id in clean if trace_id != needle_id]
        layouts: list[tuple[int, float | None, list[dict], int]] = [(ALONE, None, [], 0)]
        for target in lengths:
            padding = _choose_padding(
                pool, sizes, target - sizes[needle_id], random.Random(f"{seed}:{needle_id}:{target}")
            )
            if sum(sizes[t["id"]] for t in padding) < 0.9 * (target - sizes[needle_id]):
                short_of_target += 1
            layouts += [(target, depth, padding, _split(padding, sizes, depth)) for depth in depths]
        for target, depth, padding, cut in layouts:
            before, after = padding[:cut], padding[cut:]
            state, where = compose(needle, before, after)
            tokens_before = sum(sizes[t["id"]] for t in before)
            tokens_padding = tokens_before + sum(sizes[t["id"]] for t in after)
            trace_id = f"{needle_id}@alone" if target == ALONE else f"{needle_id}@{target}@{depth:g}"
            out_traces.append(
                {
                    "id": trace_id,
                    "state": state,
                    "approx_tokens": traces.approx_tokens(state),
                    "metadata": {
                        "needle": needle_id,
                        "needle_kind": kind,
                        "target_tokens": target,
                        "depth": depth,
                        "realized_depth": tokens_before / tokens_padding if tokens_padding else None,
                        "padding": [t["id"] for t in padding],
                    },
                }
            )
            for question in questions:
                row = labels[needle_id][question.id]
                evidence = row.get("evidence")
                if evidence is not None:
                    evidence = [where[i] for i in evidence if i < len(where) and where[i] is not None]
                out_labels.append(
                    {"id": trace_id, "question": question.id, "expected": row["expected"], "evidence": evidence}
                )

    output_dir.mkdir(parents=True, exist_ok=True)
    with open(output_dir / "traces.jsonl", "w") as f:
        f.writelines(json.dumps(trace, ensure_ascii=False) + "\n" for trace in out_traces)
    with open(output_dir / "labels.jsonl", "w") as f:
        f.writelines(json.dumps(label, ensure_ascii=False) + "\n" for label in out_labels)
    print(f"Wrote {len(out_traces)} trajectories from {len(picked)} needles to {output_dir}/.")
    if short_of_target:
        print(f"{short_of_target} needle and length pairs have less than 90% of their padding: label more traces.")
    _print_estimate(out_traces)


def _print_estimate(out_traces: list[dict]) -> None:
    """Prints how many trajectories fit each model and what their input would cost at list prices."""
    print("Model: trajectories that fit, input tokens, estimated cost at list prices without output tokens")
    for name, model in MODELS.items():
        fits = [t for t in out_traces if t["approx_tokens"] <= model.context_tokens - QUESTION_TOKEN_RESERVE]
        tokens = sum(t["approx_tokens"] for t in fits)
        cost = sum(model.price.cost(t["approx_tokens"], requests=model.requests_per_trace()) for t in fits)
        print(f"  {name}: {len(fits)}, {tokens / 1e6:.1f}M, ${cost:,.2f}")


def _frame(data_dir: pathlib.Path, results_dir: pathlib.Path) -> pd.DataFrame:
    frame, _ = analyze.load(data_dir, results_dir)
    metadata = pd.DataFrame(
        [
            {
                "id": t["id"],
                **{k: t["metadata"][k] for k in ("needle", "needle_kind", "target_tokens", "depth", "realized_depth")},
            }
            for t in traces.iter_traces(data_dir / "traces.jsonl")
        ]
    )
    frame = frame.merge(metadata, on="id", how="left")
    clean = frame["question"].map(lambda q: BY_ID[q].clean_label)
    frame["positive"] = frame["expected"] != clean
    frame["detected"] = frame["answered"] & (frame["label"] != clean)
    return frame


def _rate_interval(pairs: pd.DataFrame) -> tuple[float, float]:
    """The 95% interval of the share detected, resampling whole needles."""
    counts = pairs.groupby("needle")["detected"].agg(["sum", "count"])
    return metrics.cluster_proportion_interval(counts["sum"], counts["count"], num_resamples=analyze.NUM_RESAMPLES)


def _summary(group: pd.DataFrame) -> dict[str, Any]:
    """Hit rate, false alarm rate, and accuracy are over answered pairs; coverage says how many those are.

    The intervals resample whole needles, since answers about one needle at different depths move together.
    """
    answered = group[group["answered"]]
    positive, negative = answered[answered["positive"]], answered[~answered["positive"]]
    nan = (float("nan"), float("nan"))
    hit_low, hit_high = _rate_interval(positive) if len(positive) else nan
    alarm_low, alarm_high = _rate_interval(negative) if len(negative) else nan
    return {
        "pairs": len(group),
        "needles": group["needle"].nunique(),
        "coverage": group["answered"].mean(),
        "hit_rate": positive["detected"].mean() if len(positive) else float("nan"),
        "hit_low": hit_low,
        "hit_high": hit_high,
        "false_alarm": negative["detected"].mean() if len(negative) else float("nan"),
        "false_alarm_low": alarm_low,
        "false_alarm_high": alarm_high,
        "accuracy": answered["correct"].mean() if len(answered) else float("nan"),
    }


def tables(frame: pd.DataFrame) -> dict[str, pd.DataFrame]:
    by_cell, by_length, by_question = [], [], []
    for (run, target, depth), group in frame.groupby(["run", "target_tokens", "depth"], dropna=False):
        depth = None if pd.isna(depth) else depth
        by_cell.append(
            {
                "run": run,
                "target_tokens": int(target),
                "depth": depth,
                "realized_depth": group["realized_depth"].mean() if depth is not None else None,
                **_summary(group),
            }
        )
    for (run, target), group in frame.groupby(["run", "target_tokens"]):
        by_length.append({"run": run, "target_tokens": int(target), **_summary(group)})
    for (run, question, target), group in frame.groupby(["run", "question", "target_tokens"]):
        by_question.append({"run": run, "question": question, "target_tokens": int(target), **_summary(group)})
    return {
        "position_by_cell": pd.DataFrame(by_cell),
        "position_by_length": pd.DataFrame(by_length),
        "position_by_question": pd.DataFrame(by_question),
    }


def main(
    data_dir: pathlib.Path = POSITION,
    results_dir: pathlib.Path = RESULTS,
    output_dir: pathlib.Path = ANALYSIS,
) -> None:
    if not (data_dir / "labels.jsonl").exists():
        raise SystemExit(f"{data_dir}/labels.jsonl is missing: run make position first.")
    if not any(results_dir.glob("*.jsonl")):
        raise SystemExit(f"{results_dir}/ has no runs: run make position-run first.")
    built = tables(_frame(data_dir, results_dir))
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in built.items():
        table.round(analyze.DIGITS).to_csv(output_dir / f"{name}.csv", index=False, lineterminator="\n")
    print(f"Wrote {len(built)} tables to {output_dir}/.")
