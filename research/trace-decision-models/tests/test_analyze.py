import pandas as pd
import pytest

from src import analyze
from src.questions import QUESTIONS


def _frame(question_id: str, expected: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"question": question_id, "expected": expected, "label": expected})


def test_chance_score_is_one_half_on_a_yes_no_question():
    question = next(q for q in QUESTIONS if q.type == "noul")
    assert analyze.chance_score(_frame(question.id, ["true"] * 2 + ["false"] * 8)) == pytest.approx(0.5)


def test_chance_score_on_a_choice_question_is_the_majority_f1_over_the_labels():
    question = next(q for q in QUESTIONS if q.type == "choice")
    majority, other = question.labels[:2]
    expected = [majority] * 6 + [other] * 4
    # Always `majority`: its F1 is 2 * 0.6 / 1.6 = 0.75, every other label scores 0, averaged over the labels present.
    present = len(set(expected) | {majority})
    assert analyze.chance_score(_frame(question.id, expected)) == pytest.approx(0.75 / present)


def _runs_frame(long_correct: float) -> pd.DataFrame:
    """Opus 5.5 always right; raven-1 always right on short traces and right on `long_correct` of the long ones."""
    question = next(q for q in QUESTIONS if q.type == "noul")
    rows = []
    for number in range(80):
        tokens = 10_000 if number < 40 else 200_000
        expected = "true" if number % 2 else "false"
        wrong = "false" if expected == "true" else "true"
        raven_right = tokens < analyze.LONG_TRACE_TOKENS or (number % 40) < long_correct * 40
        for run, label in (("opus-5.5", expected), ("raven-1", expected if raven_right else wrong)):
            rows.append(
                {
                    "run": run,
                    "id": f"t{number}",
                    "question": question.id,
                    "expected": expected,
                    "label": label,
                    "answered": True,
                    "approx_tokens": tokens,
                    "length_bucket": analyze.length_bucket(tokens),
                }
            )
    return pd.DataFrame(rows)


def test_length_trend_finds_a_share_that_falls_on_long_traces():
    row = analyze.length_trend(_runs_frame(long_correct=0.5)).set_index("run").loc["raven-1"]
    assert row["short_share"] == pytest.approx(1.0)
    assert row["long_share"] < 0.8
    assert row["trend"] == "shrinks"


def test_length_trend_is_unresolved_when_nothing_changes():
    assert analyze.length_trend(_runs_frame(long_correct=1.0)).set_index("run").loc["raven-1", "trend"] == "unresolved"


def test_pairwise_by_length_has_a_row_per_length_group():
    table = analyze.pairwise_by_length(_runs_frame(long_correct=0.5))
    assert table["length_bucket"].tolist() == ["<16k", "64k-256k"]


def test_classification_scores_every_choice_label_and_counts_skips_in_recall_all():
    question = next(q for q in QUESTIONS if q.type == "choice")
    first, second = question.labels[:2]
    frame = pd.DataFrame(
        {
            "run": "raven-1",
            "id": [f"t{i}" for i in range(4)],
            "question": question.id,
            "expected": [first, first, second, second],
            "label": [first, None, second, first],
            "answered": [True, False, True, True],
            "probabilities": [{first: 0.9}, None, {first: 0.2}, {first: 0.6}],
        }
    )
    table = analyze.classification(frame).set_index("positive")
    assert list(table.index) == question.labels
    row = table.loc[first]
    assert (row["tp"], row["fp"], row["fn"], row["tn"]) == (1, 1, 0, 1)
    assert row["recall"] == 1.0 and row["recall_all"] == 0.5 and row["precision"] == 0.5
