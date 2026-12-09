"""Calibration metrics, confidence intervals, and statistical tests."""

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

Counts = tuple[int, int]
"""A number of events and the number of trials they came from, for example (wrong answers, confident answers)."""


def expected_calibration_error(confidence: np.ndarray, correct: np.ndarray, num_bins: int = 10) -> float:
    """Returns the mean gap between confidence and accuracy across equal-width confidence bins, weighted by size."""
    bins = np.clip((confidence * num_bins).astype(int), 0, num_bins - 1)
    total = 0.0
    for index in np.unique(bins):
        mask = bins == index
        total += mask.sum() * abs(correct[mask].mean() - confidence[mask].mean())
    return round(float(total / len(confidence)), 4)


def rate(counts: Counts) -> float:
    return counts[0] / counts[1] if counts[1] else float("nan")


def wilson_interval(counts: Counts) -> list[float] | None:
    """Returns the 95% Wilson score interval for a proportion, or None when there are no trials."""
    if not counts[1]:
        return None
    interval = stats.binomtest(counts[0], counts[1]).proportion_ci(method="wilson")
    return [round(float(interval.low), 4), round(float(interval.high), 4)]


def cluster_bootstrap_mean_interval(frame: pd.DataFrame, column: str, *, num_resamples: int, seed: int) -> list[float]:
    """Returns the 95% interval of a column's mean, resampling whole clusters named by the `cluster` column."""
    per_cluster = frame.groupby("cluster")[column].agg(["sum", "count"]).to_numpy()
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(per_cluster), size=(num_resamples, len(per_cluster)))
    sums = per_cluster[indices]
    means = sums[:, :, 0].sum(axis=1) / sums[:, :, 1].sum(axis=1)
    return [round(float(np.quantile(means, 0.025)), 4), round(float(np.quantile(means, 0.975)), 4)]


def cluster_bootstrap_ratio_interval(
    frame: pd.DataFrame, *, numerator: str, denominator: str, num_resamples: int, seed: int
) -> list[float] | None:
    """Returns the 95% interval of sum(numerator) / sum(denominator), resampling whole clusters.

    Use it for a rate whose denominator changes between resamples, such as wrong answers among confident ones.
    Returns None when the denominator is zero. When the numerator is zero in every cluster, the interval is
    [0, 0], so report a Wilson interval instead.
    """
    per_cluster = frame.groupby("cluster")[[numerator, denominator]].sum().to_numpy(dtype=float)
    if not per_cluster[:, 1].sum():
        return None
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(per_cluster), size=(num_resamples, len(per_cluster)))
    sums = per_cluster[indices].sum(axis=1)
    ratios = sums[sums[:, 1] > 0, 0] / sums[sums[:, 1] > 0, 1]
    return [round(float(np.quantile(ratios, 0.025)), 4), round(float(np.quantile(ratios, 0.975)), 4)]


def calibration_error_if_calibrated(
    confidence: np.ndarray, *, num_simulations: int, seed: int, num_bins: int = 10
) -> dict[str, float]:
    """Returns the calibration error that a perfectly calibrated model would score on these confidences.

    Each simulation draws every answer as correct with a probability equal to its confidence, then measures the
    expected calibration error the same way as `expected_calibration_error`. The estimate is above zero on a
    finite sample even when the model is calibrated, so compare a measured error with this range. The draws are
    independent, so the range is slightly narrow for clustered items.
    """
    bins = np.clip((confidence * num_bins).astype(int), 0, num_bins - 1)
    membership = np.zeros((len(confidence), num_bins))
    membership[np.arange(len(confidence)), bins] = 1.0
    confidence_totals = np.bincount(bins, weights=confidence, minlength=num_bins)
    rng = np.random.default_rng(seed)
    draws = rng.random((num_simulations, len(confidence))) < confidence
    gaps = np.abs(draws.astype(float) @ membership - confidence_totals)
    errors = gaps.sum(axis=1) / len(confidence)
    return {"mean": round(float(errors.mean()), 4), "p95": round(float(np.quantile(errors, 0.95)), 4)}


def fisher_exact_p(*, first: Counts, second: Counts) -> float:
    """Returns the two-sided p-value."""
    table = [[first[0], first[1] - first[0]], [second[0], second[1] - second[0]]]
    return float(stats.fisher_exact(table).pvalue)


def holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    """Returns Holm-adjusted p-values, which control the chance of any false positive across the family."""
    ordered = sorted(p_values, key=lambda name: p_values[name])
    adjusted, running = {}, 0.0
    for rank, name in enumerate(ordered):
        running = max(running, min(1.0, (len(ordered) - rank) * p_values[name]))
        adjusted[name] = running
    return adjusted


def required_sample(*, first: Counts, second: Counts, alpha: float, power: float) -> dict[str, Any] | None:
    """Returns the trials per group needed to detect the observed gap between two proportions.

    Returns None when a group has no trials or the two proportions are equal.
    """
    first_rate, second_rate = rate(first), rate(second)
    if not first[1] or not second[1] or first_rate == second_rate:
        return None
    z_total = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    variance = first_rate * (1 - first_rate) + second_rate * (1 - second_rate)
    needed = z_total**2 * variance / (first_rate - second_rate) ** 2
    return {"needed_per_model": int(np.ceil(needed)), "have": [first[1], second[1]]}


def phi(first: pd.Series, second: pd.Series) -> float | None:
    """Returns the correlation of two boolean series, or None when either is constant."""
    if first.nunique() < 2 or second.nunique() < 2:
        return None
    return round(float(np.corrcoef(first.astype(float), second.astype(float))[0, 1]), 3)


def recalibrate_out_of_fold(
    confidence: np.ndarray, correct: np.ndarray, groups: pd.Series, *, num_folds: int
) -> dict[str, np.ndarray]:
    """Returns each item's recalibrated confidence from a map fitted on the folds that don't contain the item.

    Items that share a group stay in the same fold. `platt` fits a logistic regression on the log-odds of the
    confidence, and `isotonic` fits a monotonic step function.
    """
    clipped = np.clip(confidence, 1e-4, 1 - 1e-4)
    log_odds = np.log(clipped / (1 - clipped)).reshape(-1, 1)
    platt, isotonic = np.zeros_like(confidence), np.zeros_like(confidence)
    for train, test in GroupKFold(n_splits=num_folds).split(log_odds, correct, groups):
        platt[test] = LogisticRegression().fit(log_odds[train], correct[train]).predict_proba(log_odds[test])[:, 1]
        isotonic[test] = (
            IsotonicRegression(out_of_bounds="clip").fit(confidence[train], correct[train]).predict(confidence[test])
        )
    return {"platt": platt, "isotonic": isotonic}
