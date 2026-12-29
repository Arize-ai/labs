"""Model clients. Each asks every question about one trajectory in one request and reads its key from the environment.

Decision models go through the OpenRouter Decisions API (`OPENROUTER_API_KEY`). The frontier judge calls the
Anthropic API (`ANTHROPIC_API_KEY` or an `ant auth login` profile).
"""

import asyncio
import json
import math
import os
import random
import re
import time
from dataclasses import dataclass
from typing import Any, Literal

import httpx

from src.questions import QUESTIONS, Question
from src.traces import approx_tokens, render_transcript, truncate

StateFormat = Literal["messages", "transcript"]
Fit = Literal["skip", "truncate"]

OPENROUTER_DECISIONS_URL = "https://openrouter.ai/api/v1/decisions"
MAX_QUESTIONS_PER_REQUEST = 10
"""raven-1 accepts 1 to 10 questions per request."""
QUESTION_TOKEN_RESERVE = 4_000
"""Context kept free for the questions and the answer when checking whether a trajectory fits."""
MAX_ATTEMPTS = 6
JUDGE_EFFORT = "high"
"""The effort every Claude judge runs at, so that they differ only in model."""
SKIP_ABOVE = 1.5
"""A trajectory is skipped without a call only when its estimated length is this many times the context budget.
Below that the provider decides: the estimate is four characters a token, which can be off by a quarter either
way, so a context error from the provider is what marks a trajectory as too long."""
CONTEXT_ERROR = re.compile(r"context|too long|too many tokens|token limit|maximum.{0,40}tokens", re.IGNORECASE)


@dataclass(frozen=True)
class Price:
    """List prices in US dollars on 2026-12-18. Runs record what the provider billed; these give estimates and the
    list-price cost column, which prices every run the same way whatever free tier it ran on."""

    input_per_mtok: float
    output_per_mtok: float = 0.0
    per_request: float = 0.0
    long_prompt_tokens: int | None = None
    """The prompt length past which the long-prompt rates apply."""
    long_input_per_mtok: float | None = None
    long_output_per_mtok: float | None = None
    marginal: bool = False
    """True when the long rates apply only to the tokens past `long_prompt_tokens`, as for raven-1. False when a long
    prompt bills the whole request at them, as for Claude Haiku 5.5."""

    def cost(self, input_tokens: float, output_tokens: float = 0.0, requests: int = 1) -> float:
        rate_in, rate_out = self.input_per_mtok, self.output_per_mtok
        billed_in = input_tokens
        if self.long_prompt_tokens is not None and input_tokens > self.long_prompt_tokens:
            long_in = self.long_input_per_mtok if self.long_input_per_mtok is not None else rate_in
            if self.marginal:
                billed_in = self.long_prompt_tokens + (input_tokens - self.long_prompt_tokens) * long_in / rate_in
            else:
                rate_in = long_in
                rate_out = self.long_output_per_mtok if self.long_output_per_mtok is not None else rate_out
        return (billed_in * rate_in + output_tokens * rate_out) / 1e6 + self.per_request * requests


@dataclass(frozen=True)
class Model:
    model_id: str
    kind: Literal["decision", "llm"]
    context_tokens: int
    state_format: StateFormat
    """What the model reads by default: the message list, or the rendered transcript with message indices."""
    returns_evidence: bool
    price: Price

    def requests_per_trace(self) -> int:
        """Decision models take up to 10 questions a request; a Claude judge answers them all in one."""
        return math.ceil(len(QUESTIONS) / MAX_QUESTIONS_PER_REQUEST) if self.kind == "decision" else 1


MODELS: dict[str, Model] = {
    # raven-1 is free until 2027-01-01 00:00 UTC. Its price is the paid one, so list-price costs hold after that.
    "raven-1": Model(
        "langchain/raven-1:free",
        "decision",
        5_000_000,
        "messages",
        returns_evidence=True,
        price=Price(0.0025, per_request=0.00075, long_prompt_tokens=200_000, long_input_per_mtok=0.0005, marginal=True),
    ),
    "jev-1.14": Model("typesafe/jev-1.14", "decision", 262_144, "transcript", False, Price(0.042)),
    "jev-1.16": Model("typesafe/jev-1.16", "decision", 262_144, "transcript", False, Price(0.021)),
    "gemini-decision-2": Model("google/gemini-decision-2", "decision", 262_144, "transcript", False, Price(0.10)),
    "luna": Model("openai/gpt-6-luna-decisions", "decision", 1_050_000, "transcript", False, Price(0.10)),
    "d1.3-ultra": Model("liquid/d1.3-ultra", "decision", 65_536, "transcript", False, Price(0.042)),
    "haiku-5.5": Model(
        "claude-haiku-5-5",
        "llm",
        1_000_000,
        "transcript",
        True,
        Price(0.10, 0.50, long_prompt_tokens=100_000, long_input_per_mtok=0.50, long_output_per_mtok=2.50),
    ),
    "sonnet-5.5": Model("claude-sonnet-5-5", "llm", 1_000_000, "transcript", True, Price(2.00, 10.00)),
    "opus-5.5": Model("claude-opus-5-5", "llm", 1_000_000, "transcript", True, Price(4.00, 20.00)),
}
DEFAULT_MODELS = [
    "raven-1",
    "jev-1.14",
    "gemini-decision-2",
    "luna",
    "d1.3-ultra",
    "haiku-5.5",
]
"""The runs a command makes when no model is named. Sonnet 5.5 and Opus 5.5 cost too much to be candidates for
evaluating every trace (docs/stress-tests.md), so they run only when named."""

TraceAnswer = dict[str, Any]
"""One model's answers about one trajectory.

On success: `answers` (question ID to answer), `model_id`, `usage`, `cost_usd`, `latency_s`, and `input`, which says
what the model read. Each answer has `label`, `probabilities`, `confidence` (the probability of `label`), and
`evidence` (a list of `{"message", "text"}`). A refused question has a `label` of None and an `error`. A trajectory
the model didn't answer has an `error` and no `answers`.
"""

_clients: dict[str, Any] = {}


def _client(name: str) -> Any:
    if name not in _clients:
        if name == "openrouter":
            _clients[name] = httpx.AsyncClient(
                timeout=900.0,
                headers={"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"},
            )
        elif name == "anthropic":
            import anthropic

            _clients[name] = anthropic.AsyncAnthropic(timeout=1800.0, max_retries=4)
    return _clients[name]


def _is_retryable(error: Exception) -> bool:
    if isinstance(error, httpx.HTTPStatusError):
        status = error.response.status_code
        return status in (408, 409, 429) or status >= 500
    return isinstance(error, (httpx.TransportError, TimeoutError))


async def _post_with_retries(payload: dict[str, Any]) -> dict[str, Any]:
    for attempt in range(MAX_ATTEMPTS):
        try:
            response = await _client("openrouter").post(OPENROUTER_DECISIONS_URL, json=payload)
            response.raise_for_status()
            return response.json()
        except Exception as error:
            if attempt == MAX_ATTEMPTS - 1 or not _is_retryable(error):
                raise
            await asyncio.sleep(min(60.0, 2.0**attempt + random.random()))
    raise RuntimeError("unreachable")


def _message_index(sources: list[dict[str, Any]] | None, kept: list[int]) -> int | None:
    """Maps an evidence source to a message index in the original trajectory.

    OpenRouter gives a `path` from `state`, such as `[3, "content"]`. LangSmith-format sources name a `message`.
    """
    for source in sources or []:
        position = source.get("message")
        if not isinstance(position, int):
            position = next((part for part in source.get("path") or [] if isinstance(part, int)), None)
        if isinstance(position, int) and 0 <= position < len(kept):
            return kept[position]
    return None


def _parse_decision(question: Question, answer: dict[str, Any] | None, kept: list[int]) -> dict[str, Any]:
    if not answer or answer.get("type") == "refusal":
        return {"label": None, "error": "refusal" if answer else "missing"}
    if answer["type"] == "noul":
        p_true = float(answer["noul"])
        probabilities = {"true": p_true, "false": round(1.0 - p_true, 4)}
        label = "true" if p_true >= 0.5 else "false"
    elif answer["type"] == "choice":
        probabilities = {key: float(value) for key, value in answer["probabilities"].items()}
        label = answer["choice"]
    else:
        return {"label": None, "error": f"unexpected answer type {answer['type']}"}
    evidence = [
        {"message": _message_index(item.get("sources"), kept), "text": item.get("text"), "score": item.get("score")}
        for item in answer.get("evidence") or []
    ]
    return {
        "label": label,
        "probabilities": probabilities,
        "confidence": probabilities.get(label),
        "provider_confidence": answer.get("confidence"),
        "evidence": evidence,
    }


async def _ask_decision_model(model: Model, state: Any, kept: list[int]) -> TraceAnswer:
    answers: dict[str, Any] = {}
    usage: dict[str, Any] = {"input_tokens": 0}
    cost, model_id = 0.0, model.model_id
    for start in range(0, len(QUESTIONS), MAX_QUESTIONS_PER_REQUEST):
        batch = QUESTIONS[start : start + MAX_QUESTIONS_PER_REQUEST]
        body = await _post_with_retries(
            {
                "model": model.model_id,
                "state": state,
                "questions": {
                    question.id: {
                        "type": question.type,
                        "instructions": question.instructions,
                        "criteria": question.criteria,
                    }
                    for question in batch
                },
            }
        )
        for question in batch:
            answers[question.id] = _parse_decision(question, (body.get("answers") or {}).get(question.id), kept)
        body_usage = body.get("usage") or {}
        usage["input_tokens"] += body_usage.get("input_tokens") or body_usage.get("prompt_tokens") or 0
        cost += body_usage.get("cost") or 0.0
        model_id = body.get("model", model_id)
    return {"answers": answers, "model_id": model_id, "usage": usage, "cost_usd": cost}


def _judge_schema() -> dict[str, Any]:
    """One answer object per question. Questions with the same labels share one definition, because structured
    outputs reject a schema whose grammar grows too large, as ten copies of the answer object do."""
    definitions: dict[str, dict[str, Any]] = {}
    references: dict[str, str] = {}
    for question in QUESTIONS:
        name = "answer_" + "_".join(question.labels)
        references[question.id] = name
        definitions[name] = {
            "type": "object",
            "properties": {
                "label": {"type": "string", "enum": question.labels},
                "confidence": {"type": "number"},
                "evidence": {"$ref": "#/$defs/evidence"},
            },
            "required": ["label", "confidence", "evidence"],
            "additionalProperties": False,
        }
    definitions["evidence"] = {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {"message": {"type": "integer"}, "quote": {"type": "string"}},
            "required": ["message", "quote"],
            "additionalProperties": False,
        },
    }
    return {
        "$defs": definitions,
        "type": "object",
        "properties": {
            "answers": {
                "type": "object",
                "properties": {question.id: {"$ref": f"#/$defs/{references[question.id]}"} for question in QUESTIONS},
                "required": [question.id for question in QUESTIONS],
                "additionalProperties": False,
            }
        },
        "required": ["answers"],
        "additionalProperties": False,
    }


def _judge_prompt(transcript: str) -> str:
    questions = "\n\n".join(
        f"{question.id}: {question.instructions}\n"
        + "\n".join(f"- {label}: {description}" for label, description in question.criteria.items())
        for question in QUESTIONS
    )
    return (
        "Below is an agent trajectory. Each message is headed by its index in square brackets.\n\n"
        f"<trajectory>\n{transcript}\n</trajectory>\n\n"
        f"Answer each question about the trajectory with one of its labels.\n\n{questions}\n\n"
        "For each answer, give your confidence: the probability, from 0 to 1, that your label is correct. Cite as "
        "evidence the messages that support the answer, by index, with a short exact quote from each. Cite no "
        "evidence when the answer rests on something being absent."
    )


def _probabilities_from_confidence(question: Question, label: str, confidence: float) -> dict[str, float]:
    """Spreads the remaining probability evenly over the other labels. An LLM reports only its label's probability."""
    others = [other for other in question.labels if other != label]
    return {label: confidence, **{other: (1.0 - confidence) / len(others) for other in others}}


async def _ask_judge(model: Model, transcript: str) -> TraceAnswer:
    async with _client("anthropic").messages.stream(
        model=model.model_id,
        max_tokens=32000,
        output_config={"effort": JUDGE_EFFORT, "format": {"type": "json_schema", "schema": _judge_schema()}},
        messages=[{"role": "user", "content": _judge_prompt(transcript)}],
    ) as stream:
        response = await stream.get_final_message()
    usage = {"input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens}
    cost = model.price.cost(usage["input_tokens"], usage["output_tokens"])
    if response.stop_reason != "end_turn":
        # A refusal counts as unanswered. Server-side fallbacks are off so that every answer comes from this model.
        return {"error": f"stop_reason={response.stop_reason}", "model_id": response.model, "usage": usage}
    parsed = json.loads(next(block.text for block in response.content if block.type == "text"))
    answers = {}
    for question in QUESTIONS:
        answer = parsed["answers"][question.id]
        confidence = min(1.0, max(0.0, float(answer["confidence"])))
        answers[question.id] = {
            "label": answer["label"],
            "probabilities": _probabilities_from_confidence(question, answer["label"], confidence),
            "confidence": confidence,
            "provider_confidence": None,
            "evidence": [{"message": item["message"], "text": item["quote"]} for item in answer["evidence"]],
        }
    return {
        "answers": answers,
        "model_id": response.model,
        "effort": JUDGE_EFFORT,
        "usage": usage,
        "cost_usd": round(cost, 6),
    }


def _is_context_error(error: Exception) -> bool:
    """Whether a provider rejected the request because the trajectory is longer than the model's context."""
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.status_code in (400, 413) and bool(CONTEXT_ERROR.search(error.response.text))
    status = getattr(error, "status_code", None)
    return status in (400, 413) and bool(CONTEXT_ERROR.search(str(error)))


async def _call(model: Model, state_format: StateFormat, state: list[dict], kept: list[int]) -> TraceAnswer:
    if model.kind == "llm":
        return await _ask_judge(model, render_transcript(state, kept))
    payload = state if state_format == "messages" else render_transcript(state, kept)
    return await _ask_decision_model(model, payload, kept)


async def ask(
    name: str, trace: dict[str, Any], *, fit: Fit = "skip", state_format: StateFormat | None = None
) -> TraceAnswer:
    """Asks one model every question about one trajectory.

    Args:
        name: A key of `MODELS`.
        trace: A row of `data/traces.jsonl`.
        fit: What to do with a trajectory longer than the model's context: `skip` records it as unanswered, and
            `truncate` keeps the opening and as much of the end as fits. Default: `skip`.
        state_format: Overrides the model's default input format.

    A trajectory counts as too long when the provider rejects it as too long, or, without a call, when its estimated
    length is over `SKIP_ABOVE` times the budget. `input.too_long_by` says which.
    """
    model = MODELS[name]
    state_format = state_format or model.state_format
    state, kept = trace["state"], list(range(len(trace["state"])))
    budget = model.context_tokens - QUESTION_TOKEN_RESERVE
    estimate = approx_tokens(state)
    too_long_by = None
    if estimate > SKIP_ABOVE * budget or (fit == "truncate" and estimate > budget):
        too_long_by = "estimate"
        if fit == "skip":
            return {
                "error": "context_exceeded",
                "model_id": model.model_id,
                "approx_tokens": estimate,
                "input": {"too_long_by": too_long_by},
            }
        state, kept = truncate(state, budget)
    started = time.monotonic()
    try:
        answer = await _call(model, state_format, state, kept)
    except Exception as error:
        if not _is_context_error(error):
            raise
        too_long_by = "provider"
        if fit == "skip":
            return {
                "error": "context_exceeded",
                "model_id": model.model_id,
                "approx_tokens": estimate,
                "input": {"too_long_by": too_long_by},
                "provider_error": str(error)[:300],
            }
        state, kept = truncate(trace["state"], int(0.75 * budget))
        started = time.monotonic()
        answer = await _call(model, state_format, state, kept)
    answer["latency_s"] = round(time.monotonic() - started, 3)
    answer["input"] = {
        "format": state_format,
        "truncated": len(kept) < len(trace["state"]),
        "kept_messages": len(kept),
        "too_long_by": too_long_by,
    }
    return answer
