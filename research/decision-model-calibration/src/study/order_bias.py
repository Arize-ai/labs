"""Tests for option order and label bias. The order analysis uses the CSV from `calibration.py`."""

from typing import Any

import numpy as np
import pandas as pd

from src import runs
from src.study.calibration import read_all_runs, summarize_confidence, summarize_run
from src.study.design import DECISION_MODELS, decision_models_with_run, write_summary


def order_average(frame: pd.DataFrame, model: str) -> dict[str, Any]:
    """Scores each JudgeBench pair once, from the mean probability the model gives the correct response."""
    own = frame[frame["model"] == model]
    probability_correct = own["confidence"].where(own["correct"], 1 - own["confidence"])
    per_pair = probability_correct.groupby(own["pair_id"]).mean()
    correct = (per_pair > 0.5).to_numpy()
    ties = int((per_pair == 0.5).sum())
    confidence = np.maximum(per_pair, 1 - per_pair).to_numpy()
    summary = summarize_confidence(confidence, correct.astype(float))
    summary.update({"num_pairs": len(per_pair), "accuracy": round(float(correct.mean()), 4), "ties": ties})
    return summary


def option_variants() -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for model in decision_models_with_run("judgebench"):
        summary[model] = {}
        for run in (model, f"{model}-reversed", f"{model}-xy"):
            if not runs.exists("judgebench", run):
                continue
            frame = runs.load("judgebench", run)
            wide = frame.pivot(index="pair_id", columns="order", values="correct")
            entry = summarize_run(frame)
            entry["share_first_response"] = round(float((frame["label"] == "A").mean()), 4)
            entry["pairs_flipping_with_order"] = int((wide["orig"] != wide["swap"]).sum())
            summary[model][run] = entry
    return summary


def main() -> None:
    judgebench = read_all_runs("judgebench")
    summary = {
        "option_variants": option_variants(),
        "order_average": {
            model: order_average(judgebench, model) for model in DECISION_MODELS if model in set(judgebench["model"])
        },
    }
    write_summary("order_bias.json", summary)
