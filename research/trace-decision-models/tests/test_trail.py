"""The TRAIL importer, on a small synthetic trace in TRAIL's shape. No TRAIL data is checked in."""

import json

import pytest

from src import questions, trail


def _span(span_id, kind, timestamp, attributes=None, children=()):
    attributes = {"openinference.span.kind": kind, **(attributes or {})} if kind else dict(attributes or {})
    return {
        "span_id": span_id,
        "span_name": kind or "chain",
        "timestamp": timestamp,
        "span_attributes": attributes,
        "child_spans": list(children),
    }


def _llm(span_id, timestamp, inputs, output=None, tool_call=None):
    attributes = {"input.value": json.dumps({"messages": [{"role": r, "content": c} for r, c in inputs]})}
    if output is not None:
        attributes["llm.output_messages.0.message.content"] = output
    if tool_call:
        attributes["llm.output_messages.0.message.tool_calls.0.tool_call.function.name"] = tool_call[0]
        attributes["llm.output_messages.0.message.tool_calls.0.tool_call.function.arguments"] = tool_call[1]
    return _span(span_id, "LLM", timestamp, attributes)


SYSTEM, TASK = ("system", "You solve tasks with tools."), ("user", "Find the album count.")


def _trace():
    """A manager that plans, calls a tool, reads the result, and delegates to a sub-agent."""
    sub_agent = _span(
        "agent-2",
        "AGENT",
        "t07",
        children=[_llm("llm-5", "t08", [("system", "You search the web."), ("user", "Search for albums.")], "Done.")],
    )
    step_1 = _span(
        "step-1",
        "CHAIN",
        "t02",
        children=[
            _llm("llm-2", "t03", [SYSTEM, TASK], "I will search.", tool_call=("web_search", '{"q": "albums"}')),
            _span("tool-1", "TOOL", "t04"),
        ],
    )
    step_2 = _span(
        "step-2",
        "CHAIN",
        "t05",
        children=[
            _llm(
                "llm-3",
                "t06",
                [SYSTEM, TASK, ("assistant", "I will search."), ("tool-response", "Error: 403 Forbidden.")],
                "Delegating.",
            ),
            sub_agent,
        ],
    )
    plan = _llm("llm-1", "t01", [("user", "Make a plan for: Find the album count.")], "1. Search.")
    update = _llm("llm-4", "t09", [("user", "Update the plan."), ("tool-response", "Error: 403 Forbidden.")], "2.")
    root = _span("agent-1", "AGENT", "t00", children=[step_2, plan, step_1, update])
    return {"trace_id": "abc", "spans": [root]}


def test_linearize_adds_only_new_messages_and_maps_spans():
    state, where = trail.linearize(_trace())
    assert [(m["role"], m["content"]) for m in state] == [
        ("user", "Make a plan for: Find the album count."),
        ("assistant", "1. Search."),
        ("system", "You solve tasks with tools."),
        ("user", "Find the album count."),
        ("assistant", 'I will search.\nCalling tool web_search with {"q": "albums"}'),
        ("user", "Error: 403 Forbidden."),
        ("assistant", "Delegating."),
        ("system", "You search the web."),
        ("user", "Search for albums."),
        ("assistant", "Done."),
        ("user", "Update the plan."),
        ("assistant", "2."),
    ]
    assert [m.get("name") for m in state[6:]] == [None, "subagent_0", "subagent_0", "subagent_0", None, None]
    assert where["llm-2"] == [4]
    assert where["tool-1"] == [4, 5], "a tool span maps to its call and to the result its agent reads next"
    assert where["llm-4"] == [11], "a call that resends old results adds only what is new"


def test_convert_labels_every_question_with_evidence():
    annotation = {
        "errors": [
            {"category": "Authentication Errors", "location": "tool-1", "evidence": "x"},
            {"category": " goal deviation", "location": "llm-3", "evidence": "Find the album count, the task says"},
        ],
        "scores": [{"overall": 3}],
    }
    record, labels, unplaced = trail.convert("gaia", _trace(), annotation)
    by_id = {label["question"]: label for label in labels}
    assert record["id"] == "trail-gaia-abc" and record["metadata"]["scores"] == {"overall": 3}
    assert unplaced == 0
    assert len(labels) == len(questions.TRAIL_QUESTIONS)
    assert by_id["trail_execution_error"] == {
        "id": "trail-gaia-abc",
        "question": "trail_execution_error",
        "expected": "true",
        "evidence": [4, 5],
    }
    assert by_id["trail_goal_deviation"]["evidence"] == [6], "too short a quote adds nothing"
    assert by_id["trail_resource_abuse"]["expected"] == "false"
    assert by_id["trail_resource_abuse"]["evidence"] is None


def test_quoted_message_finds_the_latest_earlier_quote():
    state = [{"role": "user", "content": "Use   the FINAL_ANSWER tool to reply in one word."}] * 2
    state = [*state, {"role": "assistant", "content": "Paris is the answer"}]
    assert trail.quoted_message(state, '"use the final_answer tool to reply in one word"', 2) == 1
    assert trail.quoted_message(state, "a paraphrase that matches nothing at all", 2) is None


def test_categories_are_normalized_and_unknown_ones_stop_the_import():
    assert trail.canonical_category("Instruction non complience") == "Instruction Non-compliance"
    assert trail.canonical_category("Task Orchestration Errors") == "Task Orchestration"
    assert trail.canonical_category(" Incorrect Problem Identification") == "Incorrect Problem Identification"
    with pytest.raises(ValueError, match="Unknown TRAIL category"):
        trail.canonical_category("Cosmic Rays")


def test_every_question_has_categories_that_exist():
    known = set(trail.CATEGORY_ALIASES.values())
    assert set(trail.QUESTION_CATEGORIES) == {question.id for question in questions.TRAIL_QUESTIONS}
    for categories in trail.QUESTION_CATEGORIES.values():
        assert categories <= known | {"Rate Limiting"}
    mapped = set().union(*trail.QUESTION_CATEGORIES.values())
    assert known - mapped == {"Incorrect Problem Identification"}
    assert len(questions.TRAIL_QUESTIONS) <= 10, "raven-1 takes at most ten questions a request"


def test_loads_lenient_and_use():
    assert trail.loads_lenient('{"errors": [1, 2,], }') == {"errors": [1, 2]}
    main = questions.QUESTIONS[:]
    with questions.use(questions.TRAIL_QUESTIONS):
        assert questions.QUESTIONS == questions.TRAIL_QUESTIONS
    assert questions.QUESTIONS == main
