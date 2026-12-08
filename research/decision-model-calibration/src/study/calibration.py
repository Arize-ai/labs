"""Measures how well each model's confidence predicts whether it is right.

Writes `analysis/calibration.json`, one table of every answer per dataset (`<dataset>_all_runs.csv`), one table of
confident errors per dataset, model, and cutoff, and `analysis/recalibration.json`.

High confidence is defined two ways. Relative to a model's own confidence distribution on a dataset: at or above
its 75th percentile (top quartile) or 90th percentile (top decile). And by absolute cutoffs: 0.95 and 0.99.

The recalibration asks whether rescaling a decision model's probabilities, with a map fitted on other items,
removes its confident errors.
"""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src import datasets, runs
from src.stats import (
    cluster_bootstrap_mean_interval,
    expected_calibration_error,
    recalibrate_out_of_fold,
    wilson_interval,
)
from src.study.design import ANALYSIS, CONFIDENT, DECISION_MODELS, FRONTIER_MODELS, write_summary

DATASETS = ["proofwriter", "judgebench"]
RELATIVE_QUANTILES = {"top_quartile": 0.75, "top_decile": 0.90}
ABSOLUTE_CUTOFFS = [CONFIDENT, 0.99]
NUM_BOOTSTRAP = 2000
BOOTSTRAP_SEED = 20261126
NUM_FOLDS = 5


def load_main_runs(dataset: str, tag: str = "") -> pd.DataFrame:
    """Returns one row per model and item, for every decision and frontier model that has the run."""
    frames = []
    for model in DECISION_MODELS + FRONTIER_MODELS:
        if not runs.exists(dataset, f"{model}{tag}"):
            continue
        frame = runs.load(dataset, f"{model}{tag}")
        frame.insert(1, "model", model)
        frames.append(frame)
    frame = pd.concat(frames, ignore_index=True)
    frame["cluster"] = frame["pair_id"] if "pair_id" in frame else frame["id"]
    return frame


def read_all_runs(dataset: str) -> pd.DataFrame:
    """Returns the answered rows of the table that `write_calibration` wrote for a dataset."""
    frame = pd.read_csv(ANALYSIS / f"{dataset}_all_runs.csv")
    return frame[frame["error"].isna()]


def summarize_model(frame: pd.DataFrame) -> dict[str, Any]:
    num_failed_calls = int(frame["error"].notna().sum())
    # A refused or failed call has no label or confidence, so it is reported separately.
    frame = frame[frame["error"].isna()]
    num_items = len(frame)
    num_wrong = int((~frame["correct"]).sum())
    summary: dict[str, Any] = {
        "n": num_items,
        "accuracy": round(float(frame["correct"].mean()), 4),
        "accuracy_ci": cluster_bootstrap_mean_interval(
            frame, "correct", num_resamples=NUM_BOOTSTRAP, seed=BOOTSTRAP_SEED
        ),
        "num_wrong": num_wrong,
        "num_failed_calls": num_failed_calls,
        "confidence_quantiles": {
            str(q): round(float(frame["confidence"].quantile(q)), 3) for q in (0.05, 0.25, 0.5, 0.75, 0.9, 0.95)
        },
        "mean_confidence": round(float(frame["confidence"].mean()), 4),
        "mean_confidence_when_wrong": round(float(frame.loc[~frame["correct"], "confidence"].mean()), 4),
        "mean_confidence_when_correct": round(float(frame.loc[frame["correct"], "confidence"].mean()), 4),
        "ece": expected_calibration_error(frame["confidence"].to_numpy(), frame["correct"].to_numpy()),
        "auroc_confidence_predicts_correct": (
            round(float(roc_auc_score(frame["correct"], frame["confidence"])), 4) if 0 < num_wrong < num_items else None
        ),
        "high_confidence": {},
    }
    cutoffs = {name: float(frame["confidence"].quantile(q)) for name, q in RELATIVE_QUANTILES.items()}
    cutoffs.update({f"abs_{cutoff}": cutoff for cutoff in ABSOLUTE_CUTOFFS})
    for name, cutoff in cutoffs.items():
        high = frame[frame["confidence"] >= cutoff]
        num_high_wrong = int((~high["correct"]).sum())
        summary["high_confidence"][name] = {
            "cutoff": round(cutoff, 3),
            "n": len(high),
            "num_wrong": num_high_wrong,
            "error_rate": round(num_high_wrong / len(high), 4) if len(high) else None,
            "error_rate_ci": wilson_interval((num_high_wrong, len(high))),
            "share_of_all_errors": round(num_high_wrong / num_wrong, 4) if num_wrong else None,
        }
    return summary


def confident_errors(frame: pd.DataFrame, model: str, quantile: float) -> pd.DataFrame:
    """Rows where `model` is wrong at or above its own confidence quantile, with every model's answer."""
    own = frame[frame["model"] == model]
    cutoff = own["confidence"].quantile(quantile)
    flagged = own[(own["confidence"] >= cutoff) & ~own["correct"]].copy()
    for other in frame["model"].unique():
        if other == model:
            continue
        other_rows = frame[frame["model"] == other].set_index("id")
        flagged[f"{other}_label"] = flagged["id"].map(other_rows["label"])
        flagged[f"{other}_confidence"] = flagged["id"].map(other_rows["confidence"])
        flagged[f"{other}_correct"] = flagged["id"].map(other_rows["correct"])
    # Many rows tie on confidence, and a one-column sort orders ties differently on each CPU.
    return flagged.sort_values(["confidence", "id"], ascending=[False, True])


def overlap_with_llms(flagged: pd.DataFrame, model_label_column: str = "label") -> dict[str, Any]:
    llms = [llm for llm in FRONTIER_MODELS if f"{llm}_correct" in flagged]
    overlap: dict[str, Any] = {"n": len(flagged)}
    for llm in llms:
        overlap[f"{llm}_also_wrong"] = int((flagged[f"{llm}_correct"] == False).sum())  # noqa: E712
    if len(llms) == 2:
        both_wrong = (flagged[f"{llms[0]}_correct"] == False) & (flagged[f"{llms[1]}_correct"] == False)  # noqa: E712
        same_label = (flagged[f"{llms[0]}_label"] == flagged[model_label_column]) & (
            flagged[f"{llms[1]}_label"] == flagged[model_label_column]
        )
        overlap["both_llms_wrong"] = int(both_wrong.sum())
        overlap["both_llms_agree_with_decision_model"] = int((both_wrong & same_label).sum())
        overlap["both_llms_correct"] = int(
            ((flagged[f"{llms[0]}_correct"] == True) & (flagged[f"{llms[1]}_correct"] == True)).sum()  # noqa: E712
        )
    return overlap


def judgebench_pairs(frame: pd.DataFrame, model: str) -> dict[str, Any]:
    """Pair-level view: a pair is robustly wrong when the model picks the incorrect response in both orders."""
    own = frame[frame["model"] == model]
    # A refused call has no verdict, so its pair is left out instead of counted as wrong.
    own = own[~own["pair_id"].isin(own.loc[own["error"].notna(), "pair_id"])]
    cutoff = own["confidence"].quantile(RELATIVE_QUANTILES["top_quartile"])
    wide = own.pivot(index="pair_id", columns="order", values=["correct", "confidence", "label"])
    both_wrong = (wide[("correct", "orig")] == False) & (wide[("correct", "swap")] == False)  # noqa: E712
    both_correct = (wide[("correct", "orig")] == True) & (wide[("correct", "swap")] == True)  # noqa: E712
    min_confidence = wide["confidence"].min(axis=1)
    robust = both_wrong & (min_confidence >= cutoff)
    return {
        "num_pairs": len(wide),
        "share_label_a": round(float((own["label"] == "A").mean()), 4),
        "both_orders_correct": int(both_correct.sum()),
        "both_orders_wrong": int(both_wrong.sum()),
        "flipped_with_order": int((~both_wrong & ~both_correct).sum()),
        "top_quartile_cutoff": round(float(cutoff), 3),
        "robust_confident_wrong_pairs": int(robust.sum()),
        "robust_confident_wrong_pair_ids": sorted(wide.index[robust]),
    }


def proofwriter_by_depth(frame: pd.DataFrame, model: str) -> list[dict[str, Any]]:
    own = frame[frame["model"] == model]
    cutoff = own["confidence"].quantile(RELATIVE_QUANTILES["top_quartile"])
    rows = []
    for depth, group in own.groupby("depth"):
        high = group[group["confidence"] >= cutoff]
        rows.append(
            {
                "depth": int(depth),
                "n": len(group),
                "accuracy": round(float(group["correct"].mean()), 4),
                "mean_confidence": round(float(group["confidence"].mean()), 4),
                "num_high_confidence": len(high),
                "num_high_confidence_wrong": int((~high["correct"]).sum()),
            }
        )
    return rows


def compare_prompt_forms(native: pd.DataFrame, drop_in: pd.DataFrame, model: str) -> dict[str, Any]:
    """Checks whether confident errors survive the phoenix-evals style drop-in prompt."""
    first = native[native["model"] == model].set_index("id")
    second = drop_in[drop_in["model"] == model].set_index("id")
    quantile = RELATIVE_QUANTILES["top_quartile"]
    first_flagged = set(
        first.index[(first["confidence"] >= first["confidence"].quantile(quantile)) & ~first["correct"]]
    )
    second_flagged = set(
        second.index[(second["confidence"] >= second["confidence"].quantile(quantile)) & ~second["correct"]]
    )
    return {
        "drop_in": summarize_model(drop_in[drop_in["model"] == model]),
        "label_agreement_with_native": round(float((first["label"] == second["label"].reindex(first.index)).mean()), 4),
        "confident_wrong_native": len(first_flagged),
        "confident_wrong_drop_in": len(second_flagged),
        "confident_wrong_in_both_forms": len(first_flagged & second_flagged),
        "native_confident_wrong_still_wrong_in_drop_in": int((~second.loc[sorted(first_flagged), "correct"]).sum()),
    }


def summarize_confidence(confidence: np.ndarray, correct: np.ndarray) -> dict[str, Any]:
    cutoff = float(np.quantile(confidence, 0.75))
    high = confidence >= cutoff
    return {
        "ece": expected_calibration_error(confidence, correct),
        "auroc": round(float(roc_auc_score(correct, confidence)), 4),
        "top_quartile_cutoff": round(cutoff, 3),
        "top_quartile_n": int(high.sum()),
        "top_quartile_wrong": int((~correct[high].astype(bool)).sum()),
        "num_at_or_above_0.95": int((confidence >= CONFIDENT).sum()),
        "wrong_at_or_above_0.95": int((~correct[confidence >= CONFIDENT].astype(bool)).sum()),
    }


def easy_regime(frame: pd.DataFrame, model: str) -> dict[str, Any]:
    result = {}
    for name, depths in (("depth_0_to_1", [0, 1]), ("depth_2_to_5", [2, 3, 4, 5])):
        own = frame[(frame["model"] == model) & frame["depth"].isin(depths)]
        confidence, correct = own["confidence"].to_numpy(), own["correct"].to_numpy().astype(float)
        result[name] = {
            "n": len(own),
            "accuracy": round(float(correct.mean()), 4),
            "mean_confidence": round(float(confidence.mean()), 4),
            **summarize_confidence(confidence, correct),
        }
    return result


def summarize_run(frame: pd.DataFrame) -> dict[str, Any]:
    answered = frame[frame["error"].isna()]
    confidence, correct = answered["confidence"].to_numpy(), answered["correct"].to_numpy().astype(float)
    summary = {
        "n": len(answered),
        "num_failed_calls": int(frame["error"].notna().sum()),
        "accuracy": round(float(correct.mean()), 4),
        **summarize_confidence(confidence, correct),
    }
    for cutoff in (0.9, 0.99):
        mask = confidence >= cutoff
        summary[f"num_at_or_above_{cutoff}"] = int(mask.sum())
        summary[f"wrong_at_or_above_{cutoff}"] = int((1 - correct[mask]).sum())
    return summary


def recalibrate(frame: pd.DataFrame, model: str) -> dict[str, Any]:
    own = frame[frame["model"] == model].reset_index(drop=True)
    confidence = own["confidence"].to_numpy()
    correct = own["correct"].to_numpy().astype(float)
    recalibrated = recalibrate_out_of_fold(confidence, correct, own["cluster"], num_folds=NUM_FOLDS)
    return {
        "raw": summarize_confidence(confidence, correct),
        "platt": summarize_confidence(recalibrated["platt"], correct),
        "isotonic": summarize_confidence(recalibrated["isotonic"], correct),
        "max_confidence_after_platt": round(float(recalibrated["platt"].max()), 3),
        "max_confidence_after_isotonic": round(float(recalibrated["isotonic"].max()), 3),
    }


def write_calibration() -> None:
    summary: dict[str, Any] = {}
    for dataset in DATASETS:
        frame = load_main_runs(dataset)
        if dataset == "judgebench":
            label_check = pd.read_csv(datasets.JUDGEBENCH_LABEL_CHECK).set_index("pair_id")["label_check"]
            frame["label_check"] = frame["pair_id"].map(label_check)
        frame.to_csv(ANALYSIS / f"{dataset}_all_runs.csv", index=False)
        dataset_summary: dict[str, Any] = {"models": {}, "confident_errors": {}}
        for model, group in frame.groupby("model"):
            dataset_summary["models"][model] = summarize_model(group)
        for model in [model for model in DECISION_MODELS if model in set(frame["model"])]:
            entry: dict[str, Any] = {}
            for name, quantile in RELATIVE_QUANTILES.items():
                flagged = confident_errors(frame, model, quantile)
                flagged.to_csv(ANALYSIS / f"{dataset}_{model}_confident_wrong_{name}.csv", index=False)
                entry[name] = overlap_with_llms(flagged)
                if "label_check" in flagged:
                    entry[name]["by_label_check"] = flagged["label_check"].value_counts().to_dict()
            if runs.exists(dataset, f"{model}-dropin"):
                entry["prompt_forms"] = compare_prompt_forms(frame, load_main_runs(dataset, tag="-dropin"), model)
            if dataset == "judgebench":
                entry["pairs"] = judgebench_pairs(frame, model)
                entry["by_category"] = (
                    frame[frame["model"] == model]
                    .groupby("category")
                    .agg(n=("correct", "size"), accuracy=("correct", "mean"), mean_confidence=("confidence", "mean"))
                    .round(4)
                    .reset_index()
                    .to_dict(orient="records")
                )
            else:
                entry["by_depth"] = proofwriter_by_depth(frame, model)
            dataset_summary["confident_errors"][model] = entry
        if dataset == "judgebench":
            dataset_summary["llm_pairs"] = {
                llm: judgebench_pairs(frame, llm) for llm in FRONTIER_MODELS if llm in set(frame["model"])
            }
        else:
            dataset_summary["llm_by_depth"] = {
                llm: proofwriter_by_depth(frame, llm) for llm in FRONTIER_MODELS if llm in set(frame["model"])
            }
        summary[dataset] = dataset_summary
    write_summary("calibration.json", summary)


def write_recalibration() -> None:
    frames = {dataset: read_all_runs(dataset) for dataset in DATASETS}
    models = [model for model in DECISION_MODELS if all(model in set(frame["model"]) for frame in frames.values())]
    summary = {
        "recalibration": {
            dataset: {model: recalibrate(frame, model) for model in models} for dataset, frame in frames.items()
        },
        "easy_regime": {model: easy_regime(frames["proofwriter"], model) for model in models},
    }
    write_summary("recalibration.json", summary)


def main() -> None:
    ANALYSIS.mkdir(exist_ok=True)
    write_calibration()
    write_recalibration()
