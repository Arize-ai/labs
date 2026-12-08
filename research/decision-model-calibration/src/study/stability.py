"""Compares two identical runs of each decision model on the same items. Writes `analysis/stability.json`."""

from typing import Any

from src import runs
from src.study.design import REPEAT, decision_models_with_run, write_summary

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
    write_summary("stability.json", summary)
