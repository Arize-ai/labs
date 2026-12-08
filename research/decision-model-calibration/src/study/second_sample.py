"""Tests the hypotheses in `docs/plans/second_sample.md` on the second HaluBench sample."""

import itertools
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import roc_auc_score

from src import runs
from src.stats import expected_calibration_error, fisher_exact_p, holm_adjust, wilson_interval
from src.study.design import CONFIDENT, DECISION_MODELS, FRONTIER_MODELS, write_summary

SAMPLES = {"first": "halubench", "new": "halubench-extra"}
PAIRED_BOOTSTRAP_RESAMPLES = 30_000
PAIRED_BOOTSTRAP_SEED = 20261208
FAMILY_ALPHA = 0.05


def load_sample(sample: str) -> pd.DataFrame:
    """Returns one row per item with each model's correctness and confidence. A failed call leaves both empty."""
    dataset = SAMPLES[sample]
    frame = None
    for model in DECISION_MODELS + FRONTIER_MODELS:
        run = runs.load(dataset, model).set_index("id")
        if frame is None:
            frame = pd.DataFrame({"sample": sample, "source": run["source"], "expected": run["expected"]})
        answered = run["error"].isna()
        frame[f"{model}_correct"] = run["correct"].where(answered)
        frame[f"{model}_confidence"] = run["confidence"].where(answered)
    assert frame is not None
    frame["trusted"] = frame["opus-5.5_correct"].eq(True) & frame["sol-6.1_correct"].eq(True)
    return frame


def wrong_of_confident(frame: pd.DataFrame, model: str) -> tuple[int, int]:
    confident = frame[frame[f"{model}_confidence"] >= CONFIDENT]
    return int(confident[f"{model}_correct"].eq(False).sum()), len(confident)


def summarize(frame: pd.DataFrame, model: str) -> dict[str, Any]:
    answered = frame[frame[f"{model}_correct"].notna()]
    correct = answered[f"{model}_correct"].astype(bool).to_numpy()
    confidence = answered[f"{model}_confidence"].astype(float).to_numpy()
    counts = wrong_of_confident(answered, model)
    return {
        "n": len(answered),
        "accuracy": round(float(correct.mean()), 4),
        "wrong_at_0.95_or_higher": list(counts),
        "share_at_0.95_or_higher": counts[1] / len(answered) if len(answered) else None,
        "wrong_at_0.95_or_higher_ci95": wilson_interval(counts),
        "calibration_error": round(float(expected_calibration_error(confidence, correct)), 4),
        "auroc": round(float(roc_auc_score(correct, confidence)), 4) if 0 < correct.sum() < len(correct) else None,
    }


def pairwise_confident_errors(frame: pd.DataFrame, models: list[str]) -> dict[str, Any]:
    tests = {}
    for first, second in itertools.combinations(models, 2):
        counts = wrong_of_confident(frame, first), wrong_of_confident(frame, second)
        tests[f"{first} vs {second}"] = {
            first: list(counts[0]),
            second: list(counts[1]),
            "p_fisher": fisher_exact_p(first=counts[0], second=counts[1]),
        }
    adjusted = holm_adjust({name: test["p_fisher"] for name, test in tests.items()})
    for name, test in tests.items():
        test["p_holm"] = adjusted[name]
    return tests


def paired_confident_errors(frame: pd.DataFrame, models: list[str]) -> dict[str, Any]:
    """Resamples the same items for all models within each source and label stratum."""
    confident = frame[[f"{model}_confidence" for model in models]].ge(CONFIDENT).to_numpy()
    wrong = confident & frame[[f"{model}_correct" for model in models]].eq(False).to_numpy()
    counts = np.stack((wrong, confident), axis=2)
    rng = np.random.default_rng(PAIRED_BOOTSTRAP_SEED)
    sampled_counts = np.zeros((PAIRED_BOOTSTRAP_RESAMPLES, len(models), 2), dtype=int)
    for positions in frame.groupby(["source", "expected"]).indices.values():
        draws = rng.choice(positions, size=(PAIRED_BOOTSTRAP_RESAMPLES, len(positions)))
        sampled_counts += counts[draws].sum(axis=1)

    with np.errstate(divide="ignore", invalid="ignore"):
        observed = counts.sum(axis=0)
        rates = observed[:, 0] / observed[:, 1]
        sampled_rates = sampled_counts[:, :, 0] / sampled_counts[:, :, 1]

    comparisons = list(itertools.combinations(range(len(models)), 2))
    tail = FAMILY_ALPHA / (2 * len(comparisons))
    tests = {}
    for first, second in comparisons:
        differences = sampled_rates[:, first] - sampled_rates[:, second]
        differences = differences[np.isfinite(differences)]
        tests[f"{models[first]} vs {models[second]}"] = {
            "difference": float(rates[first] - rates[second]),
            "ci95": np.quantile(differences, [FAMILY_ALPHA / 2, 1 - FAMILY_ALPHA / 2]).tolist()
            if len(differences)
            else None,
            "ci_bonferroni": np.quantile(differences, [tail, 1 - tail]).tolist() if len(differences) else None,
        }
    return {
        "num_resamples": PAIRED_BOOTSTRAP_RESAMPLES,
        "seed": PAIRED_BOOTSTRAP_SEED,
        "strata": ["source", "expected"],
        "family_confidence_level": 1 - FAMILY_ALPHA,
        "bonferroni_interval_confidence_level": 1 - 2 * tail,
        "comparisons": tests,
    }


def drop_against_other_sources(frame: pd.DataFrame, models: list[str]) -> dict[str, Any]:
    tests = {}
    for model in models:
        on_drop = wrong_of_confident(frame[frame["source"] == "DROP"], model)
        elsewhere = wrong_of_confident(frame[frame["source"] != "DROP"], model)
        tests[model] = {
            "drop": list(on_drop),
            "other": list(elsewhere),
            "p_fisher": fisher_exact_p(first=on_drop, second=elsewhere),
        }
    adjusted = holm_adjust({name: test["p_fisher"] for name, test in tests.items()})
    for name, test in tests.items():
        test["p_holm"] = adjusted[name]
    return tests


def pairwise_accuracy(frame: pd.DataFrame, models: list[str]) -> dict[str, Any]:
    tests = {}
    for first, second in itertools.combinations(models, 2):
        both = frame[[f"{first}_correct", f"{second}_correct"]].dropna().astype(bool)
        only_first = int((both[f"{first}_correct"] & ~both[f"{second}_correct"]).sum())
        only_second = int((~both[f"{first}_correct"] & both[f"{second}_correct"]).sum())
        tests[f"{first} vs {second}"] = {
            f"only_{first}_correct": only_first,
            f"only_{second}_correct": only_second,
            "p_mcnemar": float(stats.binomtest(only_first, only_first + only_second).pvalue),
        }
    return tests


def describe(frame: pd.DataFrame, models: list[str]) -> dict[str, Any]:
    trusted = frame[frame["trusted"]]
    return {
        "num_items": len(frame),
        "num_trusted": len(trusted),
        "num_both_frontier_models_reject_label": int(
            (frame["opus-5.5_correct"].eq(False) & frame["sol-6.1_correct"].eq(False)).sum()
        ),
        "all_labels": {model: summarize(frame, model) for model in models + FRONTIER_MODELS},
        "trusted_labels": {model: summarize(trusted, model) for model in models},
        "trusted_labels_by_source": {
            model: {source: list(wrong_of_confident(group, model)) for source, group in trusted.groupby("source")}
            for model in models
        },
        "confident_errors_on_trusted_labels": pairwise_confident_errors(trusted, models),
        "confident_errors_on_all_labels": pairwise_confident_errors(frame, models),
        "drop_against_other_sources_on_trusted_labels": drop_against_other_sources(trusted, models),
        "accuracy": pairwise_accuracy(frame, models),
    }


def main() -> None:
    models = [model for model in DECISION_MODELS if all(runs.exists(dataset, model) for dataset in SAMPLES.values())]
    samples = {sample: load_sample(sample) for sample in SAMPLES}
    summary = {
        "confident_threshold": CONFIDENT,
        "new_items_confirmatory": describe(samples["new"], models),
        "first_items": describe(samples["first"], models),
        "combined_items": describe(pd.concat(samples.values()), models),
    }
    new_items = samples["new"]
    summary["new_items_paired_sensitivity_on_trusted_labels"] = paired_confident_errors(
        new_items[new_items["trusted"]], models
    )
    write_summary("second_sample.json", summary)
