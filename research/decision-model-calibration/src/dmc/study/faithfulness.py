"""Summarizes every model on HaluBench, a typical judge task. Writes `analysis/faithfulness.json`.

HaluBench labels are noisy, so each decision model is reported on three nested sets of items: every item, the items
that the frontier models don't both reject, and the items where both frontier models agree with the label. It also
writes one table per decision model of its confident errors.
"""

import json
from typing import Any

import numpy as np

from dmc import runs
from dmc.study.calibration import summarize_run
from dmc.study.design import ANALYSIS, FRONTIER_MODELS, decision_models_with_run


def halubench() -> dict[str, Any]:
    answers = {
        model: runs.load("halubench", model) for model in decision_models_with_run("halubench") + FRONTIER_MODELS
    }
    summary: dict[str, Any] = {"models": {model: summarize_run(frame) for model, frame in answers.items()}}
    summary["by_source"] = {
        model: frame.groupby("source")
        .agg(n=("correct", "size"), accuracy=("correct", "mean"), mean_confidence=("confidence", "mean"))
        .round(3)
        .reset_index()
        .to_dict(orient="records")
        for model, frame in answers.items()
        if model not in FRONTIER_MODELS
    }
    llm_correct = {model: answers[model].set_index("id")["correct"] for model in FRONTIER_MODELS}
    llm_answered = {model: answers[model].set_index("id")["error"].isna() for model in FRONTIER_MODELS}
    confident_errors = {}
    for model in decision_models_with_run("halubench"):
        frame = answers[model]
        cutoff = frame["confidence"].quantile(0.75)
        flagged = frame[(frame["confidence"] >= cutoff) & ~frame["correct"]].copy()
        for llm in llm_correct:
            flagged[f"{llm}_correct"] = flagged["id"].map(llm_correct[llm])
            flagged[f"{llm}_answered"] = flagged["id"].map(llm_answered[llm])
        both_answered = flagged["opus-5.5_answered"] & flagged["sol-6.1_answered"]
        flagged.to_csv(ANALYSIS / f"halubench_{model}_confident_wrong_top_quartile.csv", index=False)
        confident_errors[model] = {
            "n": len(flagged),
            "by_source": flagged["source"].value_counts().to_dict(),
            "by_model_label": flagged["label"].value_counts().to_dict(),
            "both_llms_correct": int((both_answered & flagged["opus-5.5_correct"] & flagged["sol-6.1_correct"]).sum()),
            "both_llms_side_with_decision_model": int(
                (both_answered & ~flagged["opus-5.5_correct"] & ~flagged["sol-6.1_correct"]).sum()
            ),
        }
    summary["confident_errors"] = confident_errors
    both_wrong = llm_answered["opus-5.5"] & llm_answered["sol-6.1"] & ~llm_correct["opus-5.5"] & ~llm_correct["sol-6.1"]
    both_right = llm_answered["opus-5.5"] & llm_answered["sol-6.1"] & llm_correct["opus-5.5"] & llm_correct["sol-6.1"]
    subsets = {
        "all_items": ~both_wrong | both_wrong,
        "not_rejected_by_both_llms": ~both_wrong,
        "both_llms_agree": both_right,
    }
    summary["by_label_agreement"] = {
        name: {
            model: summarize_run(answers[model][answers[model]["id"].map(mask).to_numpy()])
            for model in decision_models_with_run("halubench")
        }
        for name, mask in subsets.items()
    }
    summary["num_items_both_llms_reject_label"] = int(both_wrong.sum())
    return summary


def main() -> None:
    with open(ANALYSIS / "faithfulness.json", "w") as f:
        # `value_counts().to_dict()` holds NumPy integers, which `json` can't write.
        json.dump(
            halubench(),
            f,
            indent=2,
            default=lambda value: value.item() if isinstance(value, np.generic) else str(value),
        )
