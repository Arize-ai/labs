"""Imports Patronus AI's TRAIL benchmark as a labelled suite with its own questions.

TRAIL ([dataset](https://huggingface.co/datasets/PatronusAI/TRAIL), [paper](https://arxiv.org/abs/2505.08638)) has
148 OpenInference traces: GAIA runs of the OpenDeepResearch agent on o3-mini, and SWE-Bench Lite runs of a CodeAct
agent on Claude 3.7 Sonnet. Expert annotators went through every LLM and tool span and marked each error with a
category from TRAIL's taxonomy and the span it happened in.

The importer turns each trace into the study's message list, and each question in `TRAIL_QUESTIONS` into a trace-level
label: `true` when the trace has at least one error in the question's categories, with those errors' spans mapped to
message indices as evidence, and `false` otherwise.

TRAIL's terms forbid resharing it outside a gated or private place, so `data/trail/` stays local and only aggregate
scores may leave this machine. Download the parquet files into `data/trail/raw/data/` after accepting the terms on
Hugging Face.
"""

import json
import pathlib
import re
import statistics
from collections import Counter, defaultdict
from typing import Any, Iterator

import pandas as pd

from src import traces
from src.questions import TRAIL_QUESTIONS

TRAIL = traces.DATA / "trail"
RAW = TRAIL / "raw"
RESULTS = pathlib.Path("results") / "trail"
ANALYSIS = pathlib.Path("analysis") / "trail"

CATEGORY_ALIASES: dict[str, str] = {
    "authentication error": "Authentication Errors",
    "context handling failure": "Context Handling Failures",
    "environment setup error": "Environment Setup Errors",
    "formatting error": "Formatting Errors",
    "goal deviation": "Goal Deviation",
    "incorrect memory usage": "Context Handling Failures",
    "incorrect problem identification": "Incorrect Problem Identification",
    "instruction non complience": "Instruction Non-compliance",
    "instruction non-compliance": "Instruction Non-compliance",
    "language-only": "Language-only",
    "poor information retrieval": "Poor Information Retrieval",
    "rate limiting": "Rate Limiting",
    "resource abuse": "Resource Abuse",
    "resource exhaustion": "Resource Exhaustion",
    "resource not found": "Resource Not Found",
    "service error": "Service Errors",
    "task orchestration": "Task Orchestration",
    "task orchestration error": "Task Orchestration",
    "timeout issue": "Timeout Issues",
    "tool definition issue": "Tool Definition Issues",
    "tool output misinterpretation": "Tool Output Misinterpretation",
    "tool selection": "Tool Selection Errors",
    "tool selection error": "Tool Selection Errors",
    "tool-related": "Tool-related",
}
"""Maps each category spelling in the TRAIL labels, lowercased and without a plural `s`, to TRAIL's category name.

"Incorrect Memory Usage" isn't in TRAIL's taxonomy; its two errors describe forgotten context, so it joins Context
Handling Failures. An unknown spelling stops the import, so a new label can't be dropped without notice.
"""

QUESTION_CATEGORIES: dict[str, set[str]] = {
    "trail_execution_error": {
        "Tool Definition Issues",
        "Environment Setup Errors",
        "Rate Limiting",
        "Authentication Errors",
        "Service Errors",
        "Resource Not Found",
        "Resource Exhaustion",
        "Timeout Issues",
    },
    "trail_resource_abuse": {"Resource Abuse"},
    "trail_goal_deviation": {"Goal Deviation"},
    "trail_task_orchestration": {"Task Orchestration"},
    "trail_context_handling": {"Context Handling Failures"},
    "trail_hallucination": {"Language-only", "Tool-related"},
    "trail_information_processing": {"Poor Information Retrieval", "Tool Output Misinterpretation"},
    "trail_tool_selection": {"Tool Selection Errors"},
    "trail_formatting_error": {"Formatting Errors"},
    "trail_instruction_noncompliance": {"Instruction Non-compliance"},
}
"""The TRAIL categories behind each question. TRAIL's "Tool-related" is a hallucination about tools, not a failed
call, so it belongs to `trail_hallucination`. Incorrect Problem Identification has no question: it is TRAIL's
vaguest category, and ten questions is raven-1's limit for one request."""

ROLES = {"tool-call": "assistant", "tool-response": "user"}
"""smolagents' roles for tool calls and results, mapped as smolagents itself maps them before calling a model."""


def loads_lenient(text: str) -> Any:
    """Parses JSON, retrying without trailing commas: one TRAIL label has one."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return json.loads(re.sub(r",\s*([\]}])", r"\1", text))


def canonical_category(raw: str) -> str:
    key = re.sub(r"\s+", " ", raw.strip().lower())
    key = re.sub(r"s$", "", key)
    if key not in CATEGORY_ALIASES:
        raise ValueError(f"Unknown TRAIL category {raw!r}: add it to CATEGORY_ALIASES.")
    return CATEGORY_ALIASES[key]


def _kind(span: dict[str, Any]) -> str | None:
    return (span.get("span_attributes") or {}).get("openinference.span.kind")


def _walk(span: dict[str, Any], agent: str | None = None) -> Iterator[tuple[dict[str, Any], str | None]]:
    """Yields every span with the id of the agent span it runs under, depth first in start order."""
    yield span, agent
    inner = span["span_id"] if _kind(span) == "AGENT" else agent
    for child in sorted(span.get("child_spans") or [], key=lambda s: s.get("timestamp") or ""):
        yield from _walk(child, inner)


def _text(content: Any) -> str:
    if isinstance(content, list):
        return "\n".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return "" if content is None else str(content)


def _llm_messages(attributes: dict[str, Any]) -> tuple[list[tuple[str, str]], str]:
    """Returns an LLM span's input messages as (role, text) pairs, and its output text."""
    inputs: list[tuple[str, str]] = []
    try:
        value = json.loads(attributes.get("input.value") or "{}")
    except json.JSONDecodeError:
        value = {}
    for message in value.get("messages") or [] if isinstance(value, dict) else []:
        role = str(message.get("role", "user"))
        inputs.append((ROLES.get(role, role), _text(message.get("content"))))
    output = attributes.get("llm.output_messages.0.message.content")
    if output is None:
        try:
            output = _text(json.loads(attributes.get("output.value") or "{}").get("content"))
        except (json.JSONDecodeError, AttributeError):
            output = attributes.get("output.value") or ""
    calls = []
    prefix = "llm.output_messages.0.message.tool_calls"
    for i in range(sum(1 for key in attributes if key.startswith(prefix) and key.endswith(".function.name"))):
        name = attributes.get(f"{prefix}.{i}.tool_call.function.name")
        arguments = attributes.get(f"{prefix}.{i}.tool_call.function.arguments")
        calls.append(f"Calling tool {name} with {arguments}")
    return inputs, "\n".join(part for part in [_text(output), *calls] if part)


def linearize(trace: dict[str, Any]) -> tuple[list[traces.Message], dict[str, list[int]]]:
    """Turns a TRAIL trace into one message list, and maps each LLM and tool span to the messages that show it.

    Each LLM call resends its agent's history, so the call adds only the input messages past the longest prefix it
    shares with an earlier call of the same agent, and then its output. Assistant messages in that new input are the
    agent's earlier outputs, which are already in the list. A call that doesn't extend an earlier call, such as a
    planning or summary call with its own prompt, adds only the messages its agent hasn't been sent yet. Tool calls that a model returns
    outside its content are written into the content. Messages of a sub-agent are named `subagent_<n>`.
    A tool span maps to the assistant message that called it and the next message its agent receives, which holds
    its result.
    """
    messages: list[traces.Message] = []
    where: dict[str, list[int]] = {}
    seen: dict[str | None, list[list[tuple[str, str]]]] = defaultdict(list)
    sent: dict[str | None, set[tuple[str, str]]] = defaultdict(set)
    names: dict[str | None, str | None] = {}
    waiting: dict[str | None, list[str]] = defaultdict(list)
    last_assistant: dict[str | None, int] = {}
    root_agent: str | None = None

    def emit(agent: str | None, role: str, text: str) -> int:
        message: traces.Message = {"role": role, "content": text}
        if names.get(agent):
            message["name"] = names[agent]
        messages.append(message)
        index = len(messages) - 1
        if role == "assistant":
            last_assistant[agent] = index
        else:
            for span_id in waiting.pop(agent, []):
                where[span_id].append(index)
        return index

    for top in sorted(trace["spans"], key=lambda s: s.get("timestamp") or ""):
        for span, agent in _walk(top):
            kind = _kind(span)
            if kind == "AGENT" and agent is not None and span["span_id"] not in names:
                names[span["span_id"]] = f"subagent_{sum(1 for name in names.values() if name)}"
            if kind == "AGENT" and agent is None and root_agent is None:
                root_agent = span["span_id"]
            if kind == "LLM":
                inputs, output = _llm_messages(span.get("span_attributes") or {})
                earlier = seen[agent]
                shared, extends = 0, False
                for previous in earlier:
                    common = next(
                        (i for i, (a, b) in enumerate(zip(previous, inputs)) if a != b), min(len(previous), len(inputs))
                    )
                    if common >= shared:
                        shared, extends = common, common == len(previous)
                for role, text in inputs[shared:]:
                    if earlier and (role == "assistant" or (not extends and (role, text) in sent[agent])):
                        continue
                    sent[agent].add((role, text))
                    emit(agent, role, text)
                earlier.append(inputs)
                where[span["span_id"]] = [emit(agent, "assistant", output)]
            elif kind == "TOOL":
                where[span["span_id"]] = [last_assistant[agent]] if agent in last_assistant else []
                waiting[agent].append(span["span_id"])
    return messages, where


def _splits(raw_dir: pathlib.Path) -> Iterator[tuple[str, pd.DataFrame]]:
    for path in sorted((raw_dir / "data").glob("*.parquet")):
        yield path.name.split("-")[0], pd.read_parquet(path, columns=["trace", "labels"])


QUOTE_CHARS = 50
"""How much of an error's evidence, from its start, must appear in a message for that message to count as quoted."""


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def quoted_message(state: list[traces.Message], evidence: str, up_to: int) -> int | None:
    """Returns the latest message at or before `up_to` that contains the start of an error's evidence, if any.

    Annotators often quote the input that led an LLM call astray rather than its output, so the quoted message joins
    the evidence. About a third of the evidence is paraphrased and matches nothing.
    """
    fragment = _squash(evidence.strip("\"'"))[:QUOTE_CHARS]
    if len(fragment) < 20:
        return None
    for index in range(min(up_to, len(state) - 1), -1, -1):
        if fragment in _squash(state[index]["content"]):
            return index
    return None


def convert(split: str, trace: dict[str, Any], annotation: dict[str, Any]) -> tuple[traces.Trace, list[dict], int]:
    """Returns the study's trajectory and labels for one TRAIL trace, and how many errors had no message to cite."""
    state, where = linearize(trace)
    trace_id = f"trail-{split}-{trace['trace_id']}"
    by_question: dict[str, set[int]] = {question.id: set() for question in TRAIL_QUESTIONS}
    flagged: set[str] = set()
    unplaced = 0
    for error in annotation.get("errors") or []:
        category = canonical_category(error["category"])
        indices = where.get(error.get("location") or "", [])
        unplaced += not indices
        quoted = quoted_message(state, error.get("evidence") or "", max(indices) if indices else len(state) - 1)
        indices = sorted({*indices, *([quoted] if quoted is not None else [])})
        for question_id, categories in QUESTION_CATEGORIES.items():
            if category in categories:
                flagged.add(question_id)
                by_question[question_id].update(indices)
    models = Counter(
        (span.get("span_attributes") or {}).get("llm.model_name")
        for top in trace["spans"]
        for span, _ in _walk(top)
        if _kind(span) == "LLM"
    )
    record = {
        "id": trace_id,
        "state": state,
        "approx_tokens": traces.approx_tokens(state),
        "metadata": {
            "source": "trail",
            "split": split,
            "agent_model": models.most_common(1)[0][0] if models else None,
            "spans": sum(1 for top in trace["spans"] for _ in _walk(top)),
            "scores": (annotation.get("scores") or [{}])[0] if isinstance(annotation.get("scores"), list) else None,
        },
    }
    labels = [
        {
            "id": trace_id,
            "question": question.id,
            "expected": "true" if question.id in flagged else "false",
            "evidence": sorted(by_question[question.id]) if question.id in flagged else None,
        }
        for question in TRAIL_QUESTIONS
    ]
    return record, labels, unplaced


def build(raw_dir: pathlib.Path = RAW, output_dir: pathlib.Path = TRAIL) -> None:
    """Writes `traces.jsonl` and `labels.jsonl` to `output_dir` and prints counts, never trace text."""
    from src.position import _print_estimate

    out_traces, out_labels, unplaced, errors = [], [], 0, 0
    for split, frame in _splits(raw_dir):
        for raw_trace, raw_labels in zip(frame["trace"], frame["labels"]):
            annotation = loads_lenient(raw_labels)
            record, labels, missing = convert(split, loads_lenient(raw_trace), annotation)
            out_traces.append(record)
            out_labels += labels
            unplaced += missing
            errors += len(annotation.get("errors") or [])
    if not out_traces:
        raise SystemExit(f"No TRAIL parquet files in {raw_dir / 'data'}/.")
    output_dir.mkdir(parents=True, exist_ok=True)
    with open(output_dir / "traces.jsonl", "w") as f:
        f.writelines(json.dumps(trace, ensure_ascii=False) + "\n" for trace in out_traces)
    with open(output_dir / "labels.jsonl", "w") as f:
        f.writelines(json.dumps(label, ensure_ascii=False) + "\n" for label in out_labels)

    splits = Counter(trace["metadata"]["split"] for trace in out_traces)
    sizes = sorted(trace["approx_tokens"] for trace in out_traces)
    print(f"Wrote {len(out_traces)} trajectories ({dict(splits)}) and {len(out_labels)} labels to {output_dir}/.")
    print(f"{errors} annotated errors; {unplaced} point to a span with no message, so they have no evidence index.")
    print(
        f"Approximate tokens: median {statistics.median(sizes):,.0f}, "
        f"90th percentile {sizes[int(0.9 * (len(sizes) - 1))]:,}, largest {sizes[-1]:,}."
    )
    print("Question: trajectories labelled true")
    for question in TRAIL_QUESTIONS:
        positive = sum(1 for label in out_labels if label["question"] == question.id and label["expected"] == "true")
        print(f"  {question.id}: {positive} of {len(out_traces)}")
    _print_estimate(out_traces)
