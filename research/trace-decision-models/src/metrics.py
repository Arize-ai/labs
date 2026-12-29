"""Scoring, calibration, and evidence metrics. Pure functions over arrays, so the checks can test them directly."""

from typing import Any, Callable, Sequence

import numpy as np
import pandas as pd


def balanced_accuracy(expected: Sequence[str], predicted: Sequence[str | None]) -> float:
    """Returns the mean recall over the labels that occur in `expected`. An unanswered item counts as wrong."""
    expected, predicted = np.asarray(expected, dtype=object), np.asarray(predicted, dtype=object)
    recalls = [np.mean(predicted[expected == label] == label) for label in np.unique(expected)]
    return float(np.mean(recalls)) if recalls else float("nan")


def macro_f1(expected: Sequence[str], predicted: Sequence[str | None]) -> float:
    """Returns the mean F1 over the labels that occur in `expected`."""
    expected, predicted = np.asarray(expected, dtype=object), np.asarray(predicted, dtype=object)
    scores = []
    for label in np.unique(expected):
        true_positive = np.sum((predicted == label) & (expected == label))
        false_positive = np.sum((predicted == label) & (expected != label))
        false_negative = np.sum((predicted != label) & (expected == label))
        scores.append(2 * true_positive / (2 * true_positive + false_positive + false_negative))
    return float(np.mean(scores)) if scores else float("nan")


def binary_counts(actual: Sequence[bool], predicted: Sequence[bool]) -> dict[str, int]:
    """Counts true and false positives and negatives for one class against the rest."""
    actual, predicted = np.asarray(actual, dtype=bool), np.asarray(predicted, dtype=bool)
    return {
        "tp": int(np.sum(actual & predicted)),
        "fp": int(np.sum(~actual & predicted)),
        "fn": int(np.sum(actual & ~predicted)),
        "tn": int(np.sum(~actual & ~predicted)),
    }


def wilson_interval(successes: int, trials: int, z: float = 1.96) -> tuple[float, float]:
    """Returns the Wilson score interval for a proportion, which stays inside 0 to 1 and works for small counts."""
    if not trials:
        return float("nan"), float("nan")
    p = successes / trials
    centre = (p + z * z / (2 * trials)) / (1 + z * z / trials)
    half = z * np.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / (1 + z * z / trials)
    return float(centre - half), float(centre + half)


def matthews_correlation(tp: int, fp: int, fn: int, tn: int) -> float:
    """Returns the correlation between predicted and actual labels: 0 for chance, 1 for perfect, at any prevalence."""
    denominator = np.sqrt(float(tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return float((tp * tn - fp * fn) / denominator) if denominator else 0.0


def average_precision(scores: Sequence[float], positive: Sequence[bool]) -> float:
    """Returns the area under the precision-recall curve, as a step sum over each distinct score threshold.

    Its chance level is the prevalence, not 0.5, which makes it the honest ranking measure for a rare event.
    """
    scores, positive = np.asarray(scores, dtype=float), np.asarray(positive, dtype=bool)
    if not positive.any():
        return float("nan")
    order = np.argsort(-scores, kind="mergesort")
    scores, positive = scores[order], positive[order]
    last_of_each_threshold = np.r_[np.flatnonzero(np.diff(scores)), len(scores) - 1]
    true_positives = np.cumsum(positive)[last_of_each_threshold]
    precision = true_positives / (last_of_each_threshold + 1)
    recall = true_positives / positive.sum()
    return float(np.sum(np.diff(np.r_[0.0, recall]) * precision))


def question_score(question_type: str, expected: Sequence[str], predicted: Sequence[str | None]) -> float:
    """Scores one question the way the raven-1 report does: balanced accuracy for yes/no, macro-F1 for choice."""
    if question_type == "noul":
        return balanced_accuracy(expected, predicted)
    return macro_f1(expected, predicted)


def expected_calibration_error(confidence: np.ndarray, correct: np.ndarray, num_bins: int = 10) -> float:
    """Returns the mean gap between confidence and accuracy across equal-width confidence bins, weighted by size."""
    if not len(confidence):
        return float("nan")
    bins = np.clip((confidence * num_bins).astype(int), 0, num_bins - 1)
    total = 0.0
    for index in np.unique(bins):
        mask = bins == index
        total += mask.sum() * abs(correct[mask].mean() - confidence[mask].mean())
    return float(total / len(confidence))


def reliability_bins(confidence: np.ndarray, correct: np.ndarray, num_bins: int = 10) -> pd.DataFrame:
    """Returns the count, mean confidence, and accuracy of each non-empty confidence bin, for a reliability diagram."""
    bins = np.clip((confidence * num_bins).astype(int), 0, num_bins - 1)
    rows = [
        {
            "bin_low": index / num_bins,
            "n": int((bins == index).sum()),
            "mean_confidence": float(confidence[bins == index].mean()),
            "accuracy": float(correct[bins == index].mean()),
        }
        for index in np.unique(bins)
    ]
    return pd.DataFrame(rows, columns=["bin_low", "n", "mean_confidence", "accuracy"])


def auroc(scores: Sequence[float], positive: Sequence[bool]) -> float:
    """Returns the probability that a random positive item scores above a random negative one, ties counting half."""
    scores, positive = np.asarray(scores, dtype=float), np.asarray(positive, dtype=bool)
    num_positive, num_negative = positive.sum(), (~positive).sum()
    if not num_positive or not num_negative:
        return float("nan")
    ranks = pd.Series(scores).rank(method="average").to_numpy()
    return float((ranks[positive].sum() - num_positive * (num_positive + 1) / 2) / (num_positive * num_negative))


def macro_auroc(probabilities: Sequence[dict[str, float]], expected: Sequence[str], labels: Sequence[str]) -> float:
    """Returns the one-vs-rest AUROC averaged over the labels that have both positive and negative items.

    For a yes/no question both labels give the same value: the AUROC of the probability of "true".
    """
    expected = np.asarray(expected, dtype=object)
    values = [
        auroc([distribution.get(label, 0.0) for distribution in probabilities], expected == label) for label in labels
    ]
    values = [value for value in values if not np.isnan(value)]
    return float(np.mean(values)) if values else float("nan")


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_platt(
    confidence: np.ndarray, correct: np.ndarray, *, l2: float = 1e-2, steps: int = 100
) -> tuple[float, float]:
    """Fits `P(correct) = sigmoid(a * logit(confidence) + b)` by damped Newton steps, with a small L2 penalty.

    The penalty keeps the fit finite when a fold is all correct or all wrong.
    """
    x = np.column_stack([_logit(confidence), np.ones(len(confidence))])

    def loss(w: np.ndarray) -> float:
        z = x @ w
        return float(np.sum(np.logaddexp(0, z) - correct * z) + l2 / 2 * w @ w)

    w = np.array([1.0, 0.0])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-np.clip(x @ w, -500, 500)))
        gradient = x.T @ (p - correct) + l2 * w
        hessian = (x * (p * (1 - p))[:, None]).T @ x + l2 * np.eye(2)
        step = np.linalg.solve(hessian, gradient)
        size, current = 1.0, loss(w)
        while loss(w - size * step) > current and size > 1e-6:
            size /= 2
        w = w - size * step
        if np.abs(size * step).max() < 1e-9:
            break
    return float(w[0]), float(w[1])


def refit_calibration_error(confidence: np.ndarray, correct: np.ndarray, fold: np.ndarray) -> float:
    """Returns the calibration error after cross-fitted Platt scaling: each fold is rescaled by a fit on the other.

    This says how well the confidences rank answers once a cheap correction is learned on held-out labels. `fold`
    holds 0 or 1 for each item; give every answer about one trajectory the same fold.
    """
    if not len(confidence) or len(np.unique(fold)) < 2:
        return float("nan")
    rescaled = np.empty(len(confidence))
    for held_out in (0, 1):
        train, test = fold != held_out, fold == held_out
        a, b = fit_platt(confidence[train], correct[train])
        rescaled[test] = 1 / (1 + np.exp(-(a * _logit(confidence[test]) + b)))
    return expected_calibration_error(rescaled, correct)


def brier_score(probabilities: Sequence[dict[str, float]], expected: Sequence[str], labels: Sequence[str]) -> float:
    """Returns the mean multi-class Brier score: the squared error summed over labels, averaged over items."""
    if not len(expected):
        return float("nan")
    total = 0.0
    for distribution, answer in zip(probabilities, expected):
        total += sum((distribution.get(label, 0.0) - (label == answer)) ** 2 for label in labels)
    return float(total / len(expected))


def evidence_overlap(cited: Sequence[set[int]], reference: Sequence[set[int]]) -> dict[str, float]:
    """Compares cited message indices with reference ones, pooled over answers.

    `precision` is the share of cited messages that are in the reference. `recall` is the share of reference
    messages that were cited. `uncited` is the share of answers that cite nothing.
    """
    hits = sum(len(c & r) for c, r in zip(cited, reference))
    num_cited, num_reference = sum(len(c) for c in cited), sum(len(r) for r in reference)
    return {
        "precision": hits / num_cited if num_cited else float("nan"),
        "recall": hits / num_reference if num_reference else float("nan"),
        "uncited": float(np.mean([not c for c in cited])) if len(cited) else float("nan"),
    }


def cluster_proportion_interval(
    successes: Sequence[float], totals: Sequence[float], *, num_resamples: int = 1000, seed: int = 0
) -> tuple[float, float]:
    """Returns the 95% interval of a pooled proportion, resampling whole clusters.

    `successes[i]` and `totals[i]` are one cluster's counts, such as one needle's hits and events in the position
    test, where answers about the same needle at different depths are not independent.
    """
    successes, totals = np.asarray(successes, dtype=float), np.asarray(totals, dtype=float)
    keep = totals > 0
    successes, totals = successes[keep], totals[keep]
    if not len(totals):
        return float("nan"), float("nan")
    picked = np.random.default_rng(seed).integers(0, len(totals), (num_resamples, len(totals)))
    rates = successes[picked].sum(axis=1) / totals[picked].sum(axis=1)
    return float(np.quantile(rates, 0.025)), float(np.quantile(rates, 0.975))


def bootstrap_samples(
    frame: pd.DataFrame,
    statistic: Callable[[pd.DataFrame], Any],
    *,
    cluster: str = "id",
    num_resamples: int = 1000,
    seed: int = 0,
) -> np.ndarray:
    """Returns the statistic on each resample of whole clusters (by default, whole trajectories).

    The statistic may return a tuple, for several values from the same resamples. Resampling a frame that holds two
    runs' answers keeps each trajectory's answers together, so the comparison is paired.
    """
    rows = [np.asarray(positions) for positions in frame.groupby(cluster, sort=True).indices.values()]
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(num_resamples):
        picked = rng.integers(0, len(rows), len(rows))
        values.append(statistic(frame.iloc[np.concatenate([rows[i] for i in picked])]))
    return np.asarray(values, dtype=float)


def bootstrap_interval(
    frame: pd.DataFrame,
    statistic: Callable[[pd.DataFrame], float],
    *,
    cluster: str = "id",
    num_resamples: int = 1000,
    seed: int = 0,
) -> tuple[float, float]:
    """Returns the 95% interval of a statistic, resampling whole clusters (by default, whole trajectories)."""
    values = bootstrap_samples(frame, statistic, cluster=cluster, num_resamples=num_resamples, seed=seed)
    return float(np.nanquantile(values, 0.025)), float(np.nanquantile(values, 0.975))
