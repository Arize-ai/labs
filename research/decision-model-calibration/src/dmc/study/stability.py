"""Compares two identical runs of each decision model on the same items. Writes `analysis/stability.json`."""

import json
from typing import Any

from dmc import runs
from dmc.study.design import ANALYSIS, REPEAT, decision_models_with_run

DATASETS = ["proofwriter", "judgebench"]


def compare_with_repeat(*, dataset: str, model: str) -> dict[str, Any]:
    first = runs.load(dataset, model).set_index("id")[["label", "confidence"]]
    second = runs.load(dataset, f"{model}{REPEAT.tag}").set_index("id")[["label", "confidence"]]
    both = first.join(second, lsuffix="_1", rsuffix="_2", how="inner")
    delta = (both["confidence_1"] - both["confidence_2"]).abs()
    return {
        "n": len(both),
        "same_label": round(float((both["label_1"] == both["label_2"]).mean()), 4),
        "identical_confidence": round(float((delta == 0).mean()), 4),
        "mean_abs_confidence_delta": round(float(delta.mean()), 4),
        "max_abs_confidence_delta": round(float(delta.max()), 4),
        "p95_abs_confidence_delta": round(float(delta.quantile(0.95)), 4),
    }


def main() -> None:
    summary = {
        dataset: {
            model: compare_with_repeat(dataset=dataset, model=model)
            for model in decision_models_with_run(dataset)
            if runs.exists(dataset, f"{model}{REPEAT.tag}")
        }
        for dataset in DATASETS
    }
    with open(ANALYSIS / "stability.json", "w") as f:
        json.dump(summary, f, indent=2)
