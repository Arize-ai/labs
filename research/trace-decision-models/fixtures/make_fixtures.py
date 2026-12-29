"""Writes the synthetic fixtures that `make check` analyzes. The answers are random, not model output.

Run `uv run --frozen python -m fixtures.make_fixtures` from the study directory, then
`uv run --frozen python -m src check --update`, and commit both.
"""

import json
import pathlib
import random

from src import position, traces
from src.questions import QUESTIONS

FIXTURES = pathlib.Path("fixtures")
LENGTHS = [2_000, 9_000, 14_000, 30_000, 52_000, 70_000, 120_000, 200_000, 400_000, 700_000, 1_500_000, 3_000_000]
RUNS = {
    "raven-1": {"model_id": "langchain/raven-1:free", "accuracy": 0.78, "sharpness": 0.85, "cites": True},
    "d1.3-ultra": {"model_id": "liquid/d1.3-ultra", "accuracy": 0.8, "sharpness": 0.88, "cites": False},
    "opus-5.5": {"model_id": "claude-opus-5-5", "accuracy": 0.9, "sharpness": 0.9, "cites": True},
}
CONTEXT = {"raven-1": 5_000_000, "d1.3-ultra": 65_536, "opus-5.5": 1_000_000}
COST_PER_TRACE = {"raven-1": 0.0, "d1.3-ultra": 0.0000021, "opus-5.5": 0.4}

rng = random.Random(7)


def _trace(number: int, tokens: int) -> dict:
    tool_call = {"id": "c1", "type": "function", "function": {"name": "search", "arguments": "{}"}}
    state = [
        {"role": "system", "content": "You are a support agent."},
        {"role": "user", "content": f"Synthetic request {number}."},
        {"role": "assistant", "content": "", "tool_calls": [tool_call]},
        {
            "role": "tool",
            "tool_call_id": "c1",
            "name": "search",
            "content": "error: timeout" if number % 3 == 0 else "ok",
        },
        {"role": "assistant", "content": "Here is what I found."},
        {"role": "user", "content": "This is not what I asked for." if number % 4 == 1 else "Thanks."},
    ]
    return {"id": f"trace-{number:02d}", "state": state, "approx_tokens": tokens, "metadata": {"synthetic": True}}


def _answers(labels: list[dict], *, accuracy: float, sharpness: float, cites: bool) -> dict:
    answers = {}
    for row in labels:
        question = next(question for question in QUESTIONS if question.id == row["question"])
        correct = rng.random() < accuracy
        wrong = [label for label in question.labels if label != row["expected"]]
        label = row["expected"] if correct else rng.choice(wrong)
        confidence = round(min(0.99, max(0.5, rng.gauss(sharpness if correct else sharpness - 0.15, 0.08))), 2)
        others = [other for other in question.labels if other != label]
        probabilities = {label: confidence, **{other: round((1 - confidence) / len(others), 4) for other in others}}
        evidence = []
        if cites and row["evidence"]:
            evidence = [{"message": row["evidence"][0], "text": "..."}]
            if rng.random() < 0.3:
                evidence.append({"message": 0, "text": "..."})
        answers[question.id] = {
            "label": label,
            "probabilities": probabilities,
            "confidence": confidence,
            "evidence": evidence,
        }
    if rng.random() < 0.05:
        answers[QUESTIONS[0].id] = {"label": None, "error": "refusal"}
    return answers


def main() -> None:
    traces = [_trace(number, tokens) for number, tokens in enumerate(LENGTHS)]
    labels = []
    for trace in traces:
        for question in QUESTIONS:
            expected = rng.choice(question.labels)
            evidence = None
            if expected not in ("false", "no_failure"):
                evidence = sorted(rng.sample(range(1, 6), rng.randint(1, 2)))
            labels.append({"id": trace["id"], "question": question.id, "expected": expected, "evidence": evidence})

    (FIXTURES / "data").mkdir(parents=True, exist_ok=True)
    (FIXTURES / "results").mkdir(parents=True, exist_ok=True)
    with open(FIXTURES / "data" / "traces.jsonl", "w") as f:
        f.writelines(json.dumps(trace) + "\n" for trace in traces)
    with open(FIXTURES / "data" / "labels.jsonl", "w") as f:
        f.writelines(json.dumps(label) + "\n" for label in labels)
    for run, spec in RUNS.items():
        with open(FIXTURES / "results" / f"{run}.jsonl", "w") as f:
            for trace in traces:
                if trace["approx_tokens"] > CONTEXT[run] - 4_000:
                    result = {"error": "context_exceeded", "model_id": spec["model_id"]}
                else:
                    trace_labels = [label for label in labels if label["id"] == trace["id"]]
                    result = {
                        "answers": _answers(
                            trace_labels, accuracy=spec["accuracy"], sharpness=spec["sharpness"], cites=spec["cites"]
                        ),
                        "model_id": spec["model_id"],
                        "usage": {"input_tokens": trace["approx_tokens"]},
                        "cost_usd": round(COST_PER_TRACE[run] * (1 + trace["approx_tokens"] / 100_000), 6),
                        "latency_s": round(0.5 + rng.random(), 3),
                        "input": {"format": "transcript", "truncated": False, "kept_messages": len(trace["state"])},
                    }
                f.write(json.dumps({"id": trace["id"], "result": result}) + "\n")


POSITION_SOURCE_TRACES = 30
POSITION_RUNS = {
    # Hit rate on the needle alone, the drop at the middle depth, and the most tokens the run answers.
    "raven-1": {"model_id": "langchain/raven-1:free", "hit": 0.9, "middle_drop": 0.1, "context": 10_000},
    "d1.3-ultra": {"model_id": "liquid/d1.3-ultra", "hit": 0.85, "middle_drop": 0.4, "context": 1_000},
}


def _position_trace(number: int, *, failed: bool, frustrated: bool, looped: bool) -> dict:
    """A short synthetic trajectory, with the events its labels name."""
    state = [
        {"role": "system", "content": "You are a support agent."},
        {"role": "user", "content": f"Ticket {number}."},
    ]
    for attempt in range(3 if looped else 1):
        call = {"id": f"c{attempt}", "type": "function", "function": {"name": "lookup", "arguments": "{}"}}
        state.append({"role": "assistant", "content": "", "tool_calls": [call]})
        result = "error: timeout" if failed and attempt == 0 else f"record {number}"
        state.append({"role": "tool", "tool_call_id": f"c{attempt}", "name": "lookup", "content": result})
    state.append({"role": "assistant", "content": "Done."})
    state.append({"role": "user", "content": "This is useless." if frustrated else "Thanks."})
    return {"id": f"source-{number:02d}", "state": state, "approx_tokens": traces.approx_tokens(state), "metadata": {}}


def _position_source(directory: pathlib.Path) -> None:
    """Writes the labelled set that the fixture position test is built from: mostly clean, some with events."""
    source_rng = random.Random(3)
    rows, labels = [], []
    for number in range(POSITION_SOURCE_TRACES):
        events = number % 4 == 0
        failed = events and source_rng.random() < 0.7
        frustrated = events and source_rng.random() < 0.5
        looped = events and not failed and not frustrated
        trace = _position_trace(number, failed=failed, frustrated=frustrated, looped=looped)
        rows.append(trace)
        expected = {
            "user_frustrated": "true" if frustrated else "false",
            "tool_call_failed": "true" if failed else "false",
            "agent_looped": "true" if looped else "false",
            "tool_failure_recovery": "recovered" if failed else "no_failure",
            "task_completed": "true",
        }
        last = len(trace["state"]) - 1
        evidence = {
            "user_frustrated": [last],
            "tool_call_failed": [3],
            "agent_looped": [2, 4, 6],
            "tool_failure_recovery": [3],
        }
        for question in QUESTIONS:
            label = expected[question.id]
            has_event = question.clean_label is not None and label != question.clean_label
            labels.append(
                {
                    "id": trace["id"],
                    "question": question.id,
                    "expected": label,
                    "evidence": evidence[question.id] if has_event else None,
                }
            )
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / "traces.jsonl", "w") as f:
        f.writelines(json.dumps(trace) + "\n" for trace in rows)
    with open(directory / "labels.jsonl", "w") as f:
        f.writelines(json.dumps(label) + "\n" for label in labels)


def _position_results(data_dir: pathlib.Path, results_dir: pathlib.Path) -> None:
    """Writes random answers whose hit rate falls when the needle sits in the middle of a padded trajectory."""
    results_rng = random.Random(11)
    labels: dict[str, dict[str, str]] = {}
    for row in traces.load_labels(data_dir / "labels.jsonl"):
        labels.setdefault(row["id"], {})[row["question"]] = row["expected"]
    results_dir.mkdir(parents=True, exist_ok=True)
    for run, spec in POSITION_RUNS.items():
        with open(results_dir / f"{run}.jsonl", "w") as f:
            for trace in traces.iter_traces(data_dir / "traces.jsonl"):
                if trace["approx_tokens"] > spec["context"]:
                    result = {"error": "context_exceeded", "model_id": spec["model_id"]}
                else:
                    depth = trace["metadata"]["realized_depth"]
                    middle = 1 - abs(2 * depth - 1) if depth is not None else 0.0
                    hit = spec["hit"] - spec["middle_drop"] * middle
                    answers = {}
                    for question in position.test_questions():
                        expected = labels[trace["id"]][question.id]
                        if expected == question.clean_label:
                            label = expected if results_rng.random() > 0.1 else question.labels[0]
                        else:
                            label = expected if results_rng.random() < hit else question.clean_label
                        confidence = round(results_rng.uniform(0.55, 0.95), 2)
                        others = [other for other in question.labels if other != label]
                        probabilities = {
                            label: confidence,
                            **{o: round((1 - confidence) / len(others), 4) for o in others},
                        }
                        answers[question.id] = {
                            "label": label,
                            "probabilities": probabilities,
                            "confidence": confidence,
                        }
                    result = {"answers": answers, "model_id": spec["model_id"], "cost_usd": 0.0, "latency_s": 1.0}
                f.write(json.dumps({"id": trace["id"], "result": result}) + "\n")


def main_position() -> None:
    _position_source(FIXTURES / "position" / "source")
    position.build(FIXTURES / "position" / "source", FIXTURES / "position" / "data", **position.FIXTURE_BUILD)
    _position_results(FIXTURES / "position" / "data", FIXTURES / "position" / "results")


def main_repeat() -> None:
    """Writes a rerun of raven-1 on half the traces that changes about one answer in ten."""
    repeat_rng = random.Random(5)
    with open(FIXTURES / "results" / "raven-1.jsonl") as f:
        rows = [json.loads(line) for line in f][::2]
    for row in rows:
        for answer in (row["result"].get("answers") or {}).values():
            if answer.get("label") is not None and repeat_rng.random() < 0.1:
                question = next(q for q in QUESTIONS if answer["label"] in q.labels)
                answer["label"] = next(label for label in question.labels if label != answer["label"])
    with open(FIXTURES / "results" / "raven-1-repeat.jsonl", "w") as f:
        f.writelines(json.dumps(row) + "\n" for row in rows)


if __name__ == "__main__":
    main()
    main_repeat()
    main_position()
