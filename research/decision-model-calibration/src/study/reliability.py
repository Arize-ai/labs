"""Measures calibration across the full range of confidence, for decision models and LLMs on the same items."""

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src import runs
from src.models import LLM, MODELS
from src.stats import (
    calibration_error_if_calibrated,
    cluster_bootstrap_mean_interval,
    cluster_bootstrap_ratio_interval,
    expected_calibration_error,
    wilson_interval,
)
from src.study.design import CONFIDENT, DECISION_MODELS, FRONTIER_MODELS, REPEATED_LLMS, cluster_of, write_summary

# Each sample names the datasets whose items it pools. A model appears in a sample when it answered all of them.
SAMPLES = {
    "proofwriter": ["proofwriter"],
    "judgebench": ["judgebench"],
    "halubench": ["halubench", "halubench-extra"],
    "halubench_first_sample": ["halubench"],
}
# Opus and Sol define these subsets, so the subsets can't score Opus or Sol.
LABEL_SUBSETS = ["halubench_excluding_disputed_labels", "halubench_agreement_subset"]
# A bin holds confidences from its lower edge up to, but not including, the next edge. The last bin includes 1.0.
BIN_EDGES = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0]
CUTOFFS = [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99]
NUM_BOOTSTRAP = 2000
NUM_SIMULATIONS = 2000
SEED = 20261209


def load_answers(datasets: list[str], model: str, *, root: Path = runs.RESULTS) -> pd.DataFrame | None:
    """Returns the model's main-run rows on every dataset of a sample, or None when a run is missing."""
    if not all(runs.path_of(dataset, model, root=root).exists() for dataset in datasets):
        return None
    frames = []
    for dataset in datasets:
        frame = runs.load(dataset, model, root=root)
        frame["cluster"] = cluster_of(dataset=dataset, frame=frame)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def _counts(answered: pd.DataFrame) -> dict[str, Any]:
    num_wrong = int((~answered["correct"]).sum())
    return {
        "n": len(answered),
        "num_wrong": num_wrong,
        "mean_confidence": float(answered["confidence"].mean()) if len(answered) else None,
        # A calibrated model is wrong on 1 - confidence of its answers, on average.
        "expected_wrong_if_calibrated": float((1 - answered["confidence"]).sum()),
    }


def summarize_bins(answered: pd.DataFrame) -> list[dict[str, Any]]:
    bins = np.searchsorted(BIN_EDGES[1:-1], answered["confidence"].to_numpy(dtype=float), side="right")
    rows = []
    for index, (low, high) in enumerate(zip(BIN_EDGES, BIN_EDGES[1:])):
        group = answered[bins == index]
        counts = _counts(group)
        num_correct = counts["n"] - counts["num_wrong"]
        rows.append(
            {
                "low": low,
                "high": high,
                **counts,
                "accuracy": num_correct / counts["n"] if counts["n"] else None,
                "accuracy_ci95_wilson": wilson_interval((num_correct, counts["n"])),
            }
        )
    return rows


def summarize_cutoffs(answered: pd.DataFrame) -> dict[str, dict[str, Any]]:
    """Scores the answers at or above each cutoff, the group that a review policy would accept unchecked."""
    summary = {}
    for cutoff in CUTOFFS:
        accepted = answered["confidence"] >= cutoff
        counts = _counts(answered[accepted])
        flags = pd.DataFrame(
            {"cluster": answered["cluster"], "accepted": accepted, "wrong": accepted & ~answered["correct"]}
        )
        summary[str(cutoff)] = {
            **counts,
            "share_of_answers": counts["n"] / len(answered),
            "error_rate": counts["num_wrong"] / counts["n"] if counts["n"] else None,
            "error_rate_ci95_wilson": wilson_interval((counts["num_wrong"], counts["n"])),
            "error_rate_ci95_cluster_bootstrap": cluster_bootstrap_ratio_interval(
                flags, numerator="wrong", denominator="accepted", num_resamples=NUM_BOOTSTRAP, seed=SEED
            ),
        }
    return summary


def provider_confidence_field(answered: pd.DataFrame) -> dict[str, Any] | None:
    """Compares the `confidence` field that a Decisions API returns with the probability of the chosen label.

    The study defines confidence as the probability. Jev and Luna return a field that is 0 at chance and 1 at
    certainty, so the same cutoff on that field selects fewer answers.
    """
    field = answered["provider_confidence"]
    if field.isna().all():
        return None
    probability = answered["confidence"].to_numpy(dtype=float)
    chance = 1 / answered["expected"].nunique()
    accepted = answered[field >= CONFIDENT]
    num_wrong = int((~accepted["correct"]).sum())
    return {
        "max_abs_difference_from_probability": round(float(np.abs(field - probability).max()), 4),
        "max_abs_difference_from_chance_adjusted_probability": round(
            float(np.abs(field - (probability - chance) / (1 - chance)).max()), 4
        ),
        f"at_or_above_{CONFIDENT}": {
            "n": len(accepted),
            "num_wrong": num_wrong,
            "error_rate": num_wrong / len(accepted) if len(accepted) else None,
            "error_rate_ci95_wilson": wilson_interval((num_wrong, len(accepted))),
        },
    }


def summarize(frame: pd.DataFrame, model: str) -> dict[str, Any]:
    answered = frame[frame["error"].isna()].copy()
    answered["confidence"] = answered["confidence"].astype(float)
    answered["correct"] = answered["correct"].astype(bool)
    confidence, correct = answered["confidence"].to_numpy(), answered["correct"].to_numpy()
    answered["gap"] = confidence - correct
    is_llm = isinstance(MODELS[model], LLM)
    summary: dict[str, Any] = {
        "kind": "llm" if is_llm else "decision",
        "confidence": "self-reported" if is_llm else "probability of chosen label",
        "n": len(answered),
        "num_failed_calls": len(frame) - len(answered),
        "accuracy": float(correct.mean()),
        "mean_confidence": float(confidence.mean()),
        # Positive when the model is overconfident on average.
        "mean_confidence_minus_accuracy": {
            "value": float(answered["gap"].mean()),
            "ci95": cluster_bootstrap_mean_interval(answered, "gap", num_resamples=NUM_BOOTSTRAP, seed=SEED),
        },
        "calibration_error": {
            "value": expected_calibration_error(confidence, correct),
            "if_calibrated": calibration_error_if_calibrated(confidence, num_simulations=NUM_SIMULATIONS, seed=SEED),
        },
        "brier_score": float(((confidence - correct) ** 2).mean()),
        "num_distinct_confidences": int(answered["confidence"].nunique()),
        "bins": summarize_bins(answered),
        "at_or_above": summarize_cutoffs(answered),
    }
    if not is_llm:
        summary["provider_confidence_field"] = provider_confidence_field(answered)
    return summary


def halubench_label_subsets() -> tuple[dict[str, int], dict[str, set[str]]]:
    """Splits the pooled HaluBench items by whether Opus and Sol match the benchmark label."""
    frontier = [load_answers(SAMPLES["halubench"], model).set_index("id") for model in FRONTIER_MODELS]
    both_answered = frontier[0]["error"].isna() & frontier[1]["error"].isna()
    both_match = both_answered & frontier[0]["correct"] & frontier[1]["correct"]
    both_reject = both_answered & ~frontier[0]["correct"] & ~frontier[1]["correct"]
    counts = {
        "num_items": len(both_answered),
        "both_match_label": int(both_match.sum()),
        "both_reject_label": int(both_reject.sum()),
        "one_matches_label": int((both_answered & ~both_match & ~both_reject).sum()),
        "a_call_failed": int((~both_answered).sum()),
    }
    subsets = {
        "halubench_excluding_disputed_labels": set(both_reject.index[~both_reject]),
        "halubench_agreement_subset": set(both_match.index[both_match]),
    }
    return counts, subsets


def main() -> None:
    models = DECISION_MODELS + REPEATED_LLMS
    summary: dict[str, Any] = {
        "notes": {
            "confidence": "Probability of the chosen label for a decision model. Self-reported for an LLM.",
            "bins": "From the lower edge up to, but not including, the upper edge. The last bin includes 1.0.",
            "at_or_above": "Answers with confidence at or above each cutoff.",
            "calibration_error": "Expected calibration error over 10 equal-width bins, as in calibration.json.",
            "if_calibrated": f"The same error for {NUM_SIMULATIONS} simulated calibrated models. Draws are independent.",
            "cluster_bootstrap": f"{NUM_BOOTSTRAP} resamples of JudgeBench pairs, ProofWriter theories, or HaluBench items.",
            "label_subsets": "Opus and Sol define the HaluBench label subsets, so the subsets don't score them.",
        },
        "bin_edges": BIN_EDGES,
        "cutoffs": CUTOFFS,
        "samples": {},
    }
    frames = {
        sample: {model: load_answers(datasets, model) for model in models} for sample, datasets in SAMPLES.items()
    }
    for sample, by_model in frames.items():
        summary["samples"][sample] = {
            "datasets": SAMPLES[sample],
            "models": {model: summarize(frame, model) for model, frame in by_model.items() if frame is not None},
        }
    counts, subsets = halubench_label_subsets()
    summary["halubench_label_agreement"] = counts
    for name in LABEL_SUBSETS:
        summary["samples"][name] = {
            "datasets": SAMPLES["halubench"],
            "models": {
                model: summarize(frame[frame["id"].isin(subsets[name])], model)
                for model, frame in frames["halubench"].items()
                if frame is not None and model not in FRONTIER_MODELS
            },
        }
    write_summary("reliability.json", summary)
