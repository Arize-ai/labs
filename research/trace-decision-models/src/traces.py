"""The trajectory dataset: loading, sizing, rendering, truncating, and exporting from Phoenix.

`data/traces.jsonl` holds one trajectory per line: `{"id", "state", "approx_tokens", "metadata"}`. `state` is a list of
messages in the OpenAI Chat Completions format, which raven-1 accepts natively.

`data/labels.jsonl` holds one human label per line: `{"id", "question", "expected", "evidence"}`. `evidence` is an
optional list of the message indices that support the label.
"""

import json
import pathlib
from collections import defaultdict
from typing import Any, Iterator

from src.questions import BY_ID

DATA = pathlib.Path("data")
TRACES = DATA / "traces.jsonl"
LABELS = DATA / "labels.jsonl"

Message = dict[str, Any]
Trace = dict[str, Any]

CHARS_PER_TOKEN = 4
"""A rough conversion that is good enough to bucket trajectories by length and to check context limits."""


def approx_tokens(state: list[Message]) -> int:
    return len(json.dumps(state, ensure_ascii=False)) // CHARS_PER_TOKEN


def iter_traces(path: pathlib.Path = TRACES) -> Iterator[Trace]:
    with open(path) as f:
        for line in f:
            yield json.loads(line)


def load_trace_lengths(path: pathlib.Path = TRACES) -> dict[str, int]:
    return {trace["id"]: trace["approx_tokens"] for trace in iter_traces(path)}


def load_labels(path: pathlib.Path = LABELS) -> list[dict[str, Any]]:
    with open(path) as f:
        labels = [json.loads(line) for line in f]
    for label in labels:
        question = BY_ID.get(label["question"])
        if question is None:
            raise ValueError(f"{path} labels unknown question {label['question']!r}.")
        if label["expected"] not in question.labels:
            raise ValueError(f"{path} labels {label['question']} with {label['expected']!r}: not in {question.labels}.")
    return labels


def _text_of(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return json.dumps(content, ensure_ascii=False)


def render_transcript(state: list[Message], indices: list[int] | None = None) -> str:
    """Renders messages as plain text, each headed by its index in the original trajectory.

    Decision models that read a string get this rendering. The frontier judge cites evidence by these indices.
    """
    indices = indices if indices is not None else list(range(len(state)))
    lines, previous = [], -1
    for index, message in zip(indices, state):
        if index != previous + 1:
            lines.append(f"[... {index - previous - 1} messages omitted ...]")
        previous = index
        role = message.get("role", "unknown")
        name = message.get("name")
        header = f"[{index}] {role}" + (f" ({name})" if name else "")
        body = _text_of(message.get("content"))
        for call in message.get("tool_calls") or []:
            function = call.get("function", {})
            body += (
                f"\n<tool_call id={call.get('id')} name={function.get('name')}>{function.get('arguments')}</tool_call>"
            )
        lines.append(f"{header}\n{body}")
    return "\n\n".join(lines)


def truncate(state: list[Message], budget_tokens: int) -> tuple[list[Message], list[int]]:
    """Keeps the messages up to the first user message and as many of the last messages as fit in the budget.

    Returns the kept messages and their indices in the original trajectory, so evidence can be mapped back.
    """
    if approx_tokens(state) <= budget_tokens:
        return state, list(range(len(state)))
    head_end = next((i + 1 for i, message in enumerate(state) if message.get("role") == "user"), 1)
    head = list(range(head_end))
    used = approx_tokens([state[i] for i in head])
    tail: list[int] = []
    for i in range(len(state) - 1, head_end - 1, -1):
        size = approx_tokens([state[i]])
        if used + size > budget_tokens:
            break
        tail.insert(0, i)
        used += size
    # A tool result without its tool call is invalid in most formats, so drop leading orphans.
    while tail and state[tail[0]].get("role") == "tool":
        tail.pop(0)
    kept = head + tail
    return [state[i] for i in kept], kept


# Phoenix export ---------------------------------------------------------------------------------------------------


def _unflatten(attributes: dict[str, Any]) -> dict[str, Any]:
    """Turns OpenInference's dotted attribute keys into nested dicts, and dicts keyed 0..n into lists."""
    root: dict[str, Any] = {}
    for key, value in attributes.items():
        node = root
        parts = key.split(".")
        for part in parts[:-1]:
            node = node.setdefault(part, {})
            if not isinstance(node, dict):
                break
        else:
            node[parts[-1]] = value

    def listify(node: Any) -> Any:
        if isinstance(node, dict):
            node = {key: listify(value) for key, value in node.items()}
            if node and all(key.isdigit() for key in node):
                return [node[key] for key in sorted(node, key=int)]
        return node

    return listify(root)


def _to_chat_message(message: dict[str, Any]) -> Message:
    message = message.get("message", message)
    content = message.get("content")
    if content is None and message.get("contents"):
        content = "\n".join(part.get("message_content", {}).get("text", "") for part in message["contents"])
    converted: Message = {"role": message.get("role", "unknown"), "content": content or ""}
    if message.get("name"):
        converted["name"] = message["name"]
    if message.get("tool_call_id"):
        converted["tool_call_id"] = message["tool_call_id"]
    calls = []
    for call in message.get("tool_calls") or []:
        call = call.get("tool_call", call)
        function = call.get("function", {})
        arguments = function.get("arguments")
        calls.append(
            {
                "id": call.get("id"),
                "type": "function",
                "function": {
                    "name": function.get("name"),
                    "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments),
                },
            }
        )
    if calls:
        converted["tool_calls"] = calls
    return converted


def trajectory_from_spans(spans: list[dict[str, Any]]) -> list[Message]:
    """Builds a message list from one trace's spans.

    Agents resend the conversation on every LLM call, so the LLM span with the longest input holds the history. Its
    output is appended as the last message. A trace without LLM spans falls back to the root span's input and output.
    Check a sample of the results against Phoenix: agents that keep state outside the prompt need another rule.
    """
    llm_spans = []
    for span in spans:
        attributes = _unflatten(span.get("attributes") or {})
        llm = attributes.get("llm") or {}
        if span.get("span_kind") == "LLM" and llm.get("input_messages"):
            llm_spans.append((span["start_time"], llm))
    if llm_spans:
        _, llm = max(llm_spans, key=lambda pair: (len(pair[1]["input_messages"]), pair[0]))
        messages = [_to_chat_message(message) for message in llm["input_messages"]]
        messages += [_to_chat_message(message) for message in llm.get("output_messages") or []]
        return messages
    root = next(span for span in spans if not span.get("parent_id"))
    attributes = _unflatten(root.get("attributes") or {})
    return [
        {"role": "user", "content": _text_of((attributes.get("input") or {}).get("value"))},
        {"role": "assistant", "content": _text_of((attributes.get("output") or {}).get("value"))},
    ]


def export_from_phoenix(*, project: str, base_url: str, limit: int) -> None:
    """Writes `data/traces.jsonl` and `data/labels.jsonl` from the human-annotated traces in a Phoenix project.

    A label is a HUMAN annotation on the trace's root span whose name is a question ID. Put the supporting message
    indices, if any, in the annotation's metadata under `evidence`.
    """
    from phoenix.client import Client

    client = Client(base_url=base_url)
    roots = client.spans.get_spans(project_identifier=project, parent_id="null", limit=limit)
    annotations = client.spans.get_span_annotations(
        span_ids=[root["context"]["span_id"] for root in roots],
        project_identifier=project,
        include_annotation_names=list(BY_ID),
        limit=limit * len(BY_ID),
    )
    by_span: dict[str, list[Any]] = defaultdict(list)
    for annotation in annotations:
        if annotation["annotator_kind"] == "HUMAN" and annotation.get("result", {}).get("label") is not None:
            by_span[annotation["span_id"]].append(annotation)

    DATA.mkdir(exist_ok=True)
    num_traces = 0
    with open(TRACES, "w") as traces_file, open(LABELS, "w") as labels_file:
        for root in roots:
            labelled = by_span.get(root["context"]["span_id"])
            if not labelled:
                continue
            trace_id = root["context"]["trace_id"]
            spans = client.spans.get_spans(project_identifier=project, trace_ids=[trace_id], limit=10_000)
            state = trajectory_from_spans(spans)
            trace = {
                "id": trace_id,
                "state": state,
                "approx_tokens": approx_tokens(state),
                "metadata": {"project": project, "root_span": root["name"]},
            }
            traces_file.write(json.dumps(trace, ensure_ascii=False) + "\n")
            for annotation in labelled:
                row = {
                    "id": trace_id,
                    "question": annotation["name"],
                    "expected": annotation["result"]["label"],
                    "evidence": (annotation.get("metadata") or {}).get("evidence"),
                }
                labels_file.write(json.dumps(row) + "\n")
            num_traces += 1
    load_labels()  # Fails early on labels that don't match `src/questions.py`.
    print(f"Wrote {num_traces} labelled traces to {TRACES} and their labels to {LABELS}.")
