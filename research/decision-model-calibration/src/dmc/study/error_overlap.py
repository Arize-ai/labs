"""Measures whether models get the same items wrong. Writes `analysis/error_overlap.json`.

For each dataset, compares every decision model's errors with the errors of the other decision models and of the
frontier models, on the items every compared model answered.
"""

import json
from typing import Any

import pandas as pd

from dmc import runs
from dmc.stats import phi
from dmc.study.design import ANALYSIS, DECISION_MODELS, FRONTIER_MODELS

DATASETS = ["proofwriter", "judgebench", "halubench"]


def load_wrong(dataset: str) -> pd.DataFrame:
    """Returns one boolean column per model: True where the model answered and was wrong, NaN where its call failed."""
    columns = {}
    for model in DECISION_MODELS + FRONTIER_MODELS:
        if not runs.exists(dataset, model):
            continue
        run = runs.load(dataset, model).set_index("id")
        answered = run["error"].isna() if "error" in run else pd.Series(True, index=run.index)
        columns[model] = (~run["correct"].astype(bool)).where(answered)
    return pd.DataFrame(columns)


def compare(wrong: pd.DataFrame, first: str, second: pd.Series) -> dict[str, Any]:
    both = pd.DataFrame({"first": wrong[first], "second": second}).dropna().astype(bool)
    num_first_wrong = int(both["first"].sum())
    return {
        "n": len(both),
        "phi": phi(both["first"], both["second"]),
        "num_first_wrong": num_first_wrong,
        "share_second_wrong_when_first_wrong": round(float(both["second"][both["first"]].mean()), 4)
        if num_first_wrong
        else None,
        "share_second_wrong_when_first_right": round(float(both["second"][~both["first"]].mean()), 4),
    }


def main() -> None:
    summary: dict[str, Any] = {}
    for dataset in DATASETS:
        wrong = load_wrong(dataset)
        frontier = wrong[FRONTIER_MODELS]
        any_frontier_wrong = (frontier.fillna(False).astype(bool).any(axis=1)).where(frontier.notna().all(axis=1))
        entry: dict[str, Any] = {"opus-5.5_vs_sol-6.1": compare(wrong, "opus-5.5", wrong["sol-6.1"])}
        models = [model for model in DECISION_MODELS if model in wrong]
        for model in models:
            entry[f"{model}_vs_any_frontier"] = compare(wrong, model, any_frontier_wrong)
            for other in models:
                if other > model:
                    entry[f"{model}_vs_{other}"] = compare(wrong, model, wrong[other])
        summary[dataset] = entry
    with open(ANALYSIS / "error_overlap.json", "w") as f:
        json.dump(summary, f, indent=2)
