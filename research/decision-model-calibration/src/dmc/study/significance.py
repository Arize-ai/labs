"""Tests which differences between models are statistically significant. Writes `analysis/significance.json`.

Every model answers the same items, so the comparisons are paired. Items aren't all independent, so intervals and
bootstrap p-values resample whole clusters. See `dmc.study.design.cluster_of`.
"""

import itertools
import json
from typing import Any, Callable

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import roc_auc_score

from dmc import runs
from dmc.stats import (
    expected_calibration_error,
    fisher_exact_p,
    holm_adjust,
    rate,
    required_sample,
    wilson_interval,
)
from dmc.study.design import ANALYSIS, CONFIDENT, DECISION_MODELS, cluster_of, trusted_item_ids

DATASETS = ["proofwriter", "judgebench", "halubench"]
# Each pair is compared on every dataset where both runs exist.
COMPARISONS = [
    ("jev", "luna"),
    ("luna", "luna-llm-none"),
    ("luna", "luna-llm"),
    ("luna-llm-none", "luna-llm"),
    ("jev", "luna-llm"),
    ("jev", "gemini"),
    ("luna", "gemini"),
]
NUM_BOOTSTRAP = 2000
ALPHA = 0.05
POWER = 0.80


def load_paired(*, dataset: str, first: str, second: str) -> pd.DataFrame | None:
    """Returns one row per item that both runs answered, or None when a run is missing."""
    if not all(runs.exists(dataset, run) for run in (first, second)):
        return None
    answers_by_run = {name: runs.load(dataset, name).set_index("id") for name in (first, second)}
    base = answers_by_run[first].reset_index()
    frame = pd.DataFrame({"id": base["id"], "cluster": cluster_of(dataset=dataset, frame=base)}).set_index("id")
    for side, name in (("first", first), ("second", second)):
        run = answers_by_run[name]
        frame[f"{side}_correct"] = run["correct"].where(run["error"].isna())
        frame[f"{side}_confidence"] = run["confidence"].where(run["error"].isna())
    frame = frame.dropna().copy()
    for side in ("first", "second"):
        frame[f"{side}_correct"] = frame[f"{side}_correct"].astype(bool)
        frame[f"{side}_confidence"] = frame[f"{side}_confidence"].astype(float)
    return frame


def confident_error_rate(*, frame: pd.DataFrame, side: str, cutoff: float | None) -> tuple[int, int]:
    """Returns (wrong, confident) for one model. A cutoff of None means the model's own top quartile."""
    confidence = frame[f"{side}_confidence"].to_numpy()
    threshold = float(np.quantile(confidence, 0.75)) if cutoff is None else cutoff
    confident = confidence >= threshold
    return int((confident & ~frame[f"{side}_correct"].to_numpy()).sum()), int(confident.sum())


def auroc(*, frame: pd.DataFrame, side: str) -> float:
    correct = frame[f"{side}_correct"].to_numpy()
    if correct.all() or not correct.any():
        return float("nan")
    return float(roc_auc_score(correct, frame[f"{side}_confidence"].to_numpy()))


def calibration_error(*, frame: pd.DataFrame, side: str) -> float:
    return float(
        expected_calibration_error(frame[f"{side}_confidence"].to_numpy(), frame[f"{side}_correct"].to_numpy())
    )


STATISTICS: dict[str, Callable[[pd.DataFrame, str], float]] = {
    "accuracy": lambda frame, side: float(frame[f"{side}_correct"].mean()),
    "wrong_at_0.95_or_higher": lambda frame, side: rate(confident_error_rate(frame=frame, side=side, cutoff=CONFIDENT)),
    "wrong_in_top_quartile": lambda frame, side: rate(confident_error_rate(frame=frame, side=side, cutoff=None)),
    "auroc": lambda frame, side: auroc(frame=frame, side=side),
    "calibration_error": lambda frame, side: calibration_error(frame=frame, side=side),
}


def bootstrap_differences(*, frame: pd.DataFrame, seed: int) -> dict[str, dict[str, Any]]:
    """Resamples clusters and returns, for each statistic, the interval and p-value of first minus second."""
    rng = np.random.default_rng(seed)
    groups = [group for _, group in frame.groupby("cluster", sort=False)]
    samples: dict[str, list[float]] = {name: [] for name in STATISTICS}
    for _ in range(NUM_BOOTSTRAP):
        chosen = rng.integers(0, len(groups), len(groups))
        resampled = pd.concat([groups[index] for index in chosen])
        for name, statistic in STATISTICS.items():
            samples[name].append(statistic(resampled, "first") - statistic(resampled, "second"))
    results = {}
    for name, statistic in STATISTICS.items():
        differences = np.array(samples[name])
        differences = differences[~np.isnan(differences)]
        tail = min(float((differences <= 0).mean()), float((differences >= 0).mean()))
        results[name] = {
            "first": round(statistic(frame, "first"), 4),
            "second": round(statistic(frame, "second"), 4),
            "difference": round(statistic(frame, "first") - statistic(frame, "second"), 4),
            "ci95": [round(float(np.quantile(differences, q)), 4) for q in (0.025, 0.975)],
            # The smallest p-value the bootstrap can report is 1 / (resamples + 1).
            "p_bootstrap": round(max(2 * tail, 1 / (len(differences) + 1)), 5),
        }
    return results


def compare(*, dataset: str, first: str, second: str, frame: pd.DataFrame, seed: int) -> dict[str, Any]:
    discordant_first = int((frame["first_correct"] & ~frame["second_correct"]).sum())
    discordant_second = int((~frame["first_correct"] & frame["second_correct"]).sum())
    entry: dict[str, Any] = {
        "n": len(frame),
        "num_clusters": int(frame["cluster"].nunique()),
        "accuracy_mcnemar": {
            "only_first_correct": discordant_first,
            "only_second_correct": discordant_second,
            "p": float(stats.binomtest(discordant_first, discordant_first + discordant_second).pvalue)
            if discordant_first + discordant_second
            else None,
        },
        "bootstrap": bootstrap_differences(frame=frame, seed=seed),
    }
    for name, cutoff in (("wrong_at_0.95_or_higher", CONFIDENT), ("wrong_in_top_quartile", None)):
        counts = [confident_error_rate(frame=frame, side=side, cutoff=cutoff) for side in ("first", "second")]
        entry[name] = {
            "first": list(counts[0]),
            "second": list(counts[1]),
            "first_ci95": wilson_interval(counts[0]),
            "second_ci95": wilson_interval(counts[1]),
            "p_fisher": fisher_exact_p(first=counts[0], second=counts[1]),
            "sample_for_80pct_power": required_sample(alpha=ALPHA, power=POWER, first=counts[0], second=counts[1]),
        }
    return entry


def answers(*, dataset: str, model: str) -> pd.DataFrame:
    run = runs.load(dataset, model)
    return run[run["error"].isna()].copy()


def wrong_of_confident(frame: pd.DataFrame) -> tuple[int, int]:
    confident = frame[frame["confidence"] >= CONFIDENT]
    return int((~confident["correct"]).sum()), len(confident)


def subgroup_tests() -> dict[str, Any]:
    """Tests contrasts within one model. Each compares two groups of one model's answers."""
    tests: dict[str, Any] = {}

    def add(name: str, first: tuple[int, int], second: tuple[int, int]) -> None:
        tests[name] = {
            "first": list(first),
            "second": list(second),
            "p_fisher": fisher_exact_p(first=first, second=second),
        }

    models = [model for model in DECISION_MODELS if runs.exists("proofwriter", model)]
    for model in models:
        proofs = answers(dataset="proofwriter", model=model)
        add(
            f"proofwriter/{model}: wrong at 0.95+, 2 to 5 steps vs 0 or 1",
            wrong_of_confident(proofs[proofs["depth"] >= 2]),
            wrong_of_confident(proofs[proofs["depth"] <= 1]),
        )
        underivable = proofs[proofs["expected"] == "Unknown"]
        negated = underivable["statement_negated"]
        add(
            f"proofwriter/{model}: errors on Unknown items, negated vs positive statements",
            (int((~underivable[negated]["correct"]).sum()), int(negated.sum())),
            (int((~underivable[~negated]["correct"]).sum()), int((~negated).sum())),
        )

        pairs = answers(dataset="judgebench", model=model)
        add(
            f"judgebench/{model}: wrong at 0.95+, correct response second vs first",
            wrong_of_confident(pairs[pairs["expected"] == "B"]),
            wrong_of_confident(pairs[pairs["expected"] == "A"]),
        )
        add(
            f"judgebench/{model}: wrong at 0.95+, MMLU-Pro vs LiveBench and LiveCodeBench",
            wrong_of_confident(pairs[pairs["category"] == "mmlu"]),
            wrong_of_confident(pairs[pairs["category"] != "mmlu"]),
        )
        # A pair answered with the same letter in both orders follows position, not content.
        letters = pairs.pivot(index="pair_id", columns="order", values="label").dropna()
        both_first = int(((letters["orig"] == "A") & (letters["swap"] == "A")).sum())
        both_second = int(((letters["orig"] == "B") & (letters["swap"] == "B")).sum())
        tests[f"judgebench/{model}: pairs answered first-first vs second-second (sign test)"] = {
            "first_in_both_orders": both_first,
            "second_in_both_orders": both_second,
            "p_binomial": float(stats.binomtest(both_first, both_first + both_second).pvalue),
        }

        faithfulness = answers(dataset="halubench", model=model)
        trusted_ids = trusted_item_ids("halubench")
        trusted = faithfulness[faithfulness["id"].isin(trusted_ids)]
        add(
            f"halubench/{model}: wrong at 0.95+ on trusted labels, DROP vs other sources",
            wrong_of_confident(trusted[trusted["source"] == "DROP"]),
            wrong_of_confident(trusted[trusted["source"] != "DROP"]),
        )

    trusted_counts = {}
    trusted_ids = trusted_item_ids("halubench")
    for model in models:
        faithfulness = answers(dataset="halubench", model=model)
        trusted_counts[model] = wrong_of_confident(faithfulness[faithfulness["id"].isin(trusted_ids)])
    for first, second in itertools.combinations(models, 2):
        name = f"halubench: wrong at 0.95+ on trusted labels, {first} vs {second}"
        add(name, trusted_counts[first], trusted_counts[second])
        tests[name]["sample_for_80pct_power"] = required_sample(
            alpha=ALPHA, power=POWER, first=trusted_counts[first], second=trusted_counts[second]
        )

    flips = {}
    for model in models:
        pairs = answers(dataset="judgebench", model=model)
        letters = pairs.pivot(index="pair_id", columns="order", values="label").dropna()
        flips[model] = letters["orig"] == letters["swap"]
    both = pd.DataFrame(flips).dropna().astype(bool)
    for first, second in itertools.combinations(models, 2):
        only_first = int((both[first] & ~both[second]).sum())
        only_second = int((~both[first] & both[second]).sum())
        tests[f"judgebench: verdict flips with order, {first} vs {second} (McNemar on pairs)"] = {
            f"{first}_flips": int(both[first].sum()),
            f"{second}_flips": int(both[second].sum()),
            f"only_{first}_flips": only_first,
            f"only_{second}_flips": only_second,
            "p": float(stats.binomtest(only_first, only_first + only_second).pvalue),
        }
    return tests


def main() -> None:
    summary: dict[str, Any] = {
        "notes": {
            "bootstrap": f"{NUM_BOOTSTRAP} resamples of clusters: JudgeBench pairs, ProofWriter theories, HaluBench items",
            "difference": "first model minus second model",
            "confident": f"confidence >= {CONFIDENT}",
        },
        "comparisons": {},
    }
    seed = 20261128
    for dataset in DATASETS:
        for first, second in COMPARISONS:
            frame = load_paired(dataset=dataset, first=first, second=second)
            if frame is None:
                continue
            seed += 1
            summary["comparisons"][f"{dataset}: {first} vs {second}"] = compare(
                dataset=dataset, first=first, second=second, frame=frame, seed=seed
            )
    summary["subgroups"] = subgroup_tests()

    family = {
        f"{name} / {statistic}": entry[statistic]["p_fisher"]
        for name, entry in summary["comparisons"].items()
        for statistic in ("wrong_at_0.95_or_higher", "wrong_in_top_quartile")
    }
    family.update(
        {
            name: test.get("p_fisher", test.get("p_binomial", test.get("p")))
            for name, test in summary["subgroups"].items()
        }
    )
    adjusted = holm_adjust(family)
    summary["holm_adjusted"] = {
        name: {"p": family[name], "p_holm": adjusted[name], "significant_at_0.05": adjusted[name] < ALPHA}
        for name in sorted(family, key=lambda name: family[name])
    }
    with open(ANALYSIS / "significance.json", "w") as f:
        json.dump(summary, f, indent=2)
