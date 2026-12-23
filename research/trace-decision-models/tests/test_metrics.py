"""Checks the study's metrics against scikit-learn and against values worked out by hand."""

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, f1_score, roc_auc_score

from src import metrics
from src.models import Price

rng = np.random.default_rng(42)


def _labels(n: int, choices: list[str]) -> np.ndarray:
    return rng.choice(choices, n)


@pytest.mark.parametrize("seed", range(5))
def test_balanced_accuracy_matches_sklearn(seed: int) -> None:
    local = np.random.default_rng(seed)
    expected = local.choice(["true", "false"], 200, p=[0.2, 0.8])
    predicted = np.where(local.random(200) < 0.8, expected, local.choice(["true", "false"], 200))
    assert metrics.balanced_accuracy(expected, predicted) == pytest.approx(balanced_accuracy_score(expected, predicted))


def test_balanced_accuracy_counts_unanswered_as_wrong() -> None:
    expected = ["true", "true", "false", "false"]
    predicted = ["true", None, "false", None]
    assert metrics.balanced_accuracy(expected, predicted) == pytest.approx(0.5)


@pytest.mark.parametrize("seed", range(5))
def test_macro_f1_matches_sklearn(seed: int) -> None:
    local = np.random.default_rng(seed)
    labels = ["recovered", "did_not_recover", "no_failure"]
    expected = local.choice(labels, 150, p=[0.2, 0.1, 0.7])
    predicted = np.where(local.random(150) < 0.7, expected, local.choice(labels, 150))
    present = sorted(set(expected))
    assert metrics.macro_f1(expected, predicted) == pytest.approx(
        f1_score(expected, predicted, labels=present, average="macro", zero_division=0)
    )


@pytest.mark.parametrize("seed", range(5))
def test_auroc_matches_sklearn(seed: int) -> None:
    local = np.random.default_rng(seed)
    positive = local.random(300) < 0.3
    scores = np.round(np.clip(positive * 0.3 + local.normal(0.4, 0.2, 300), 0, 1), 2)  # Rounded, so with ties.
    assert metrics.auroc(scores, positive) == pytest.approx(roc_auc_score(positive, scores))


def test_auroc_is_undefined_with_one_class() -> None:
    assert np.isnan(metrics.auroc([0.2, 0.9], [True, True]))


def test_macro_auroc_matches_sklearn_one_vs_rest() -> None:
    labels = ["a", "b", "c"]
    expected = rng.choice(labels, 400)
    raw = rng.random((400, 3)) + np.eye(3)[[labels.index(e) for e in expected]] * 0.5
    probabilities = raw / raw.sum(axis=1, keepdims=True)
    rows = [dict(zip(labels, row)) for row in probabilities]
    reference = roc_auc_score(expected, probabilities, multi_class="ovr", average="macro", labels=labels)
    assert metrics.macro_auroc(rows, expected, labels) == pytest.approx(reference)


def test_binary_brier_is_twice_sklearn() -> None:
    """The study sums the squared error over both labels, so a yes/no question scores twice sklearn's value."""
    expected = rng.choice(["true", "false"], 200)
    p_true = rng.random(200)
    rows = [{"true": p, "false": 1 - p} for p in p_true]
    reference = brier_score_loss(expected == "true", p_true)
    assert metrics.brier_score(rows, expected, ["true", "false"]) == pytest.approx(2 * reference)


def test_expected_calibration_error_by_hand() -> None:
    confidence = np.array([0.55, 0.55, 0.95, 0.95])
    correct = np.array([1.0, 0.0, 1.0, 1.0])
    # Bin 5: confidence 0.55, accuracy 0.5. Bin 9: confidence 0.95, accuracy 1. Each holds half the items.
    assert metrics.expected_calibration_error(confidence, correct) == pytest.approx(0.5 * 0.05 + 0.5 * 0.05)


def test_platt_fit_matches_sklearn() -> None:
    confidence = rng.uniform(0.5, 0.99, 3000)
    correct = (rng.random(3000) < 0.3 + 0.6 * confidence).astype(float)
    a, b = metrics.fit_platt(confidence, correct, l2=1e-6)
    logit = np.log(confidence / (1 - confidence)).reshape(-1, 1)
    reference = LogisticRegression(C=1e6).fit(logit, correct)
    assert a == pytest.approx(reference.coef_[0][0], rel=1e-3)
    assert b == pytest.approx(reference.intercept_[0], rel=1e-3, abs=1e-3)


def test_refit_fixes_overconfidence_and_keeps_calibration() -> None:
    true_p = rng.uniform(0.5, 1.0, 4000)
    correct = (rng.random(4000) < true_p).astype(float)
    fold = rng.integers(0, 2, 4000)
    overconfident = np.clip(0.6 * true_p + 0.45, 0, 0.995)
    assert metrics.expected_calibration_error(overconfident, correct) > 0.1
    assert metrics.refit_calibration_error(overconfident, correct, fold) < 0.03
    assert metrics.refit_calibration_error(true_p, correct, fold) < 0.03


def test_bootstrap_keeps_clusters_whole() -> None:
    frame = pd.DataFrame({"id": ["a", "a", "b", "b", "c", "c"], "value": [1, 1, 2, 2, 3, 3]})
    # Each cluster has two rows, so a resample that keeps clusters whole has an even count for every id.
    odd = metrics.bootstrap_samples(frame, lambda part: (part.groupby("id").size() % 2).sum(), num_resamples=50)
    assert not odd.any()


def test_cluster_proportion_interval_contains_the_rate() -> None:
    low, high = metrics.cluster_proportion_interval([3, 4, 2, 5], [5, 5, 5, 5])
    assert low <= 14 / 20 <= high


def test_raven_price_bills_long_prompts_at_a_fifth() -> None:
    price = Price(0.0025, per_request=0.00075, long_prompt_tokens=200_000, long_input_per_mtok=0.0005, marginal=True)
    assert price.cost(100_000) == pytest.approx(0.00075 + 0.1 * 0.0025)
    assert price.cost(1_200_000) == pytest.approx(0.00075 + 0.2 * 0.0025 + 1.0 * 0.0005)


def test_haiku_price_bills_the_whole_long_request_at_the_long_rate() -> None:
    price = Price(0.10, 0.50, long_prompt_tokens=100_000, long_input_per_mtok=0.50, long_output_per_mtok=2.50)
    assert price.cost(50_000, 1_000) == pytest.approx(0.05 * 0.10 + 0.001 * 0.50)
    assert price.cost(200_000, 1_000) == pytest.approx(0.2 * 0.50 + 0.001 * 2.50)


def test_precision_recall_and_mcc_match_sklearn():
    from sklearn.metrics import matthews_corrcoef, precision_score, recall_score

    rng = np.random.default_rng(3)
    actual = rng.random(200) < 0.2
    predicted = np.where(rng.random(200) < 0.8, actual, ~actual)
    counts = metrics.binary_counts(actual, predicted)
    assert counts["tp"] / (counts["tp"] + counts["fp"]) == pytest.approx(precision_score(actual, predicted))
    assert counts["tp"] / (counts["tp"] + counts["fn"]) == pytest.approx(recall_score(actual, predicted))
    assert metrics.matthews_correlation(**counts) == pytest.approx(matthews_corrcoef(actual, predicted))


def test_average_precision_matches_sklearn_with_ties():
    from sklearn.metrics import average_precision_score

    rng = np.random.default_rng(4)
    positive = rng.random(300) < 0.1
    scores = np.round(np.clip(positive * 0.3 + rng.random(300) * 0.7, 0, 1), 1)  # rounding makes many ties
    assert metrics.average_precision(scores, positive) == pytest.approx(average_precision_score(positive, scores))


def test_wilson_interval_matches_the_textbook_value():
    low, high = metrics.wilson_interval(8, 10)
    assert (low, high) == pytest.approx((0.4902, 0.9433), abs=1e-4)
    assert metrics.wilson_interval(0, 0) != metrics.wilson_interval(0, 0)  # NaN when there are no trials
