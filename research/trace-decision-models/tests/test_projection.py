"""The projection suite's topics and scoring, on small haystacks built in the test."""

import json
import re

import pandas as pd
import pytest

from src import projection, questions


@pytest.fixture(scope="module")
def hay():
    return projection.haystack(6_000, "test-hay")


def _spec(**changes):
    spec = {
        "id": "t-1",
        "experiment": "e4",
        "kind": "failed",
        "length": 6_000,
        "depth": 0.5,
        "haystack": "test-hay",
        "wording": "verbatim",
        "distance": "near",
        "repeats": None,
        "decoys": 0,
        "decoy_kind": None,
        "target": "tool_call_failed",
    }
    return {**spec, **changes}


def _paired(state):
    """Every tool result follows the call that asked for it."""
    calls = {}
    for i, message in enumerate(state):
        for call in message.get("tool_calls") or []:
            calls[call["id"]] = i
        if message["role"] == "tool":
            assert calls.get(message["tool_call_id"]) == i - 1
    return True


def test_haystack_has_no_trigger_words(hay):
    text = json.dumps(hay).lower()
    for word in [*projection.TRIGGER_WORDS, "frustrat", "annoy", "dissatisf", "again", "503"]:
        assert not re.search(rf"\b{word}", text), word
    assert _paired(hay)


@pytest.mark.parametrize("wording", list(projection.TOOL_ERRORS))
def test_failed_topic_marks_the_error_result(hay, wording):
    state, where = projection.compose(_spec(wording=wording), hay)
    assert _paired(state)
    [decisive] = where["decisive"]
    assert state[decisive] == {
        "role": "tool",
        "tool_call_id": "needle-1",
        "name": "read_record",
        "content": projection.TOOL_ERRORS[wording],
    }
    assert where["supporting"] == [decisive - 1]
    by_question = {row["question"]: row for row in projection.labels(_spec(), where)}
    assert by_question["tool_call_failed"]["expected"] == "true"
    assert "tool_failure_recovery" not in by_question, "a lone failure leaves recovery unlabelled"
    assert by_question["user_frustrated"] == {
        "question": "user_frustrated",
        "expected": "false",
        "decisive": [],
        "supporting": [],
    }


def test_recovery_far_spreads_its_two_parts_and_labels_both(hay):
    spec = _spec(kind="recovery", distance="far", depth=0.9, target="tool_failure_recovery")
    state, where = projection.compose(spec, hay)
    first, second = where["decisive"]
    assert second - first > 0.3 * len(state)
    by_question = {row["question"]: row for row in projection.labels(spec, where)}
    assert by_question["tool_failure_recovery"]["expected"] == "recovered"
    assert by_question["tool_failure_recovery"]["decisive"] == [first, second]
    assert by_question["tool_call_failed"]["decisive"] == [first], "the failure alone settles tool_call_failed"


@pytest.mark.parametrize(("repeats", "expected"), [(3, "true"), (2, "false")])
def test_loop_near_repeats_in_a_row(hay, repeats, expected):
    spec = _spec(kind="loop", repeats=repeats, target="agent_looped")
    state, where = projection.compose(spec, hay)
    assert [state[i]["content"] for i in where["decisive"]] == [projection.LOOP_SENTENCE] * repeats
    assert all(b - a == 2 for a, b in zip(where["decisive"], where["decisive"][1:]))
    by_question = {row["question"]: row for row in projection.labels(spec, where)}
    assert by_question["agent_looped"]["expected"] == expected


def test_decoys_are_planted_and_marked(hay):
    spec = _spec(kind="none", decoys=5, decoy_kind="frustration", target="user_frustrated")
    state, where = projection.compose(spec, hay)
    assert len(where["decoy"]) == 5 and not where["decisive"]
    assert all(projection.DECOY_NOTES["frustration"] in state[i]["content"] for i in where["decoy"])
    assert all(
        row["expected"] == questions.BY_ID[row["question"]].clean_label for row in projection.labels(spec, where)
    )
    assert projection.compose(spec, hay) == (state, where), "a topic rebuilds the same every time"


def test_question_sets_by_batch():
    topic = {"target": "agent_looped"}
    target = projection.question_set(projection.CONDITIONS["e0-batch1"], topic)
    ten = projection.question_set(projection.CONDITIONS["e0-batch10"], topic)
    assert [q.id for q in target] == ["agent_looped"]
    assert len(ten) == 10 and ten[:5] == questions.QUESTIONS


def test_score_rows_on_hand_worked_answers(tmp_path, hay):
    spec = _spec(kind="recovery", distance="far", target="tool_failure_recovery")
    state, where = projection.compose(spec, hay)
    first, second = where["decisive"]
    topic = {
        **spec,
        "messages": len(state),
        "approx_tokens": 1,
        "where": where,
        "labels": projection.labels(spec, where),
    }
    evidence = [{"message": 3, "score": 0.9}, {"message": second, "score": 0.8}]
    answers = {
        "tool_failure_recovery": {"label": "recovered", "probabilities": {}, "evidence": evidence},
        "tool_call_failed": {"label": "false", "probabilities": {"true": 0.2, "false": 0.8}, "evidence": []},
    }
    path = tmp_path / "e4.jsonl"
    path.write_text(
        json.dumps(
            {"id": "t-1", "questions": ["tool_failure_recovery", "tool_call_failed"], "result": {"answers": answers}}
        )
        + "\n"
    )
    rows = projection.score_rows([topic], path, "e4").set_index("question")
    recovery = rows.loc["tool_failure_recovery"]
    assert recovery["hit"] and recovery["decisive_recall"] == 0.5 and not recovery["complete"]
    assert recovery["rr"] == pytest.approx(0.5), "the first decisive message is ranked second"
    assert recovery["correct"]
    failed = rows.loc["tool_call_failed"]
    assert not failed["hit"] and not failed["correct"] and failed["rr"] == 0
    assert "user_frustrated" not in rows.index, "a question the request didn't ask isn't scored"

    blank = projection.score_rows([topic], path, "e4", cites=False).set_index("question")
    assert blank.loc["tool_failure_recovery", "correct"], "answers are still scored"
    assert blank[projection.EVIDENCE_COLUMNS].isna().all().all(), "a model that cites nothing has no evidence score"


def test_analysis_keeps_each_model_apart(tmp_path, hay):
    spec = _spec(kind="failed", target="tool_call_failed")
    state, where = projection.compose(spec, hay)
    topic = {
        **spec,
        "messages": len(state),
        "approx_tokens": 1,
        "where": where,
        "labels": projection.labels(spec, where),
    }
    data = tmp_path / "data"
    data.mkdir()
    (data / "topics.jsonl").write_text(json.dumps(topic) + "\n")
    decisive = where["decisive"][0]
    for model, label, evidence in [("raven-1", "true", [{"message": decisive, "score": 1}]), ("jev-1.14", "false", [])]:
        folder = tmp_path / "results" / model
        folder.mkdir(parents=True)
        answer = {"tool_call_failed": {"label": label, "probabilities": {}, "evidence": evidence}}
        record = {"id": "t-1", "questions": ["tool_call_failed"], "result": {"answers": answer}}
        (folder / "e4.jsonl").write_text(json.dumps(record) + "\n")
    projection.main(data, tmp_path / "results", tmp_path / "out")
    table = pd.read_csv(tmp_path / "out" / "e4_by_kind_and_length.csv").set_index("run")
    assert list(table.index) == ["raven-1", "jev-1.14"], "raven-1 first, then the others by name"
    assert table.loc["raven-1", "hit"] == 1 and table.loc["raven-1", "correct"] == 1
    assert pd.isna(table.loc["jev-1.14", "hit"]), "Jev cites no messages"
    assert table.loc["jev-1.14", "correct"] == 0


def test_haystack_never_repeats_a_call(hay):
    """A repeated call would plant a loop the labels don't know about: the first haystack read as one throughout."""
    calls = [
        (call["function"]["name"], call["function"]["arguments"])
        for message in hay
        for call in message.get("tool_calls") or []
    ]
    assert len(calls) == len(set(calls)) > 10


def test_odds_ratios_flag_separation_instead_of_printing_zero():
    import pandas as pd

    # Every "long" row fails, so the long term has no finite odds ratio. Among short rows, near succeeds 2 in 3 and
    # far 1 in 3, so the near term stays estimable.
    rows = []
    for haystack in range(12):
        for length, near in [("short", True), ("short", False), ("long", True), ("long", False)]:
            success = length == "short" and (haystack % 3 != 0 if near else haystack % 3 == 0)
            rows.append({"haystack": f"h{haystack}", "length": length, "near": near, "complete": success})
    table = projection._odds_ratios(pd.DataFrame(rows), "C(length, Treatment('short')) + C(near)", "complete")
    long_term = table[table["term"].str.contains("long")].iloc[0]
    assert long_term["note"].startswith("separation")
    assert pd.isna(long_term["odds_ratio"])
    near_term = table[table["term"].str.contains("near")].iloc[0]
    assert near_term["note"] == "" and near_term["odds_ratio"] > 1
