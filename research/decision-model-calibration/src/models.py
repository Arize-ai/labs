"""Model clients for multiple-choice questions. Each client reads its API key from the environment."""

import asyncio
import json
import os
import random
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, TypedDict


class Item(TypedDict):
    state: str
    instructions: str
    choices: dict[str, str | None]
    """A mapping from labels to descriptions. Use `None` for a label without a description."""


Answer = dict[str, Any]
"""A model's answer to one item.

A successful answer has `label`, `probabilities` (None for an LLM), `confidence`, `provider_confidence`,
`model_id`, `usage`, and `latency_s`. A refused or failed call has a `label` of None and an `error`.
"""

REASONING_EFFORT = "high"
JEV_DECISION_MODEL = os.environ.get("JEV_DECISION_MODEL", "jev-latest")
GEMINI_DECISION_MODEL = os.environ.get("GEMINI_DECISION_MODEL", "gemini-decision-1")
MAX_ATTEMPTS = 6

_clients: dict[str, Any] = {}


def _client(name: str) -> Any:
    if name not in _clients:
        if name == "typesafe":
            from typesafe_sdk import AsyncTypeSafeClient

            _clients[name] = AsyncTypeSafeClient()
        elif name == "openai":
            import openai

            _clients[name] = openai.AsyncOpenAI(timeout=900.0, max_retries=0)
        elif name == "anthropic":
            import anthropic

            _clients[name] = anthropic.AsyncAnthropic(timeout=900.0, max_retries=0)
        elif name == "google":
            from google import genai

            # The default API version returns 404 for Decisions.
            _clients[name] = genai.Client(
                api_key=os.environ["GOOGLE_GENERATIVE_AI_API_KEY"],
                http_options={"api_version": "v1beta"},
            )
    return _clients[name]


def _is_retryable(error: Exception) -> bool:
    status = getattr(error, "status_code", None)
    if status is None:
        return type(error).__name__ in {
            "APIConnectionError",
            "APITimeoutError",
            "TypeSafeAPIConnectionError",
            "TimeoutError",
            "ReadTimeout",
            "ConnectError",
        }
    return status in (408, 409, 429) or status >= 500


async def _with_retries(call: Callable[[], Awaitable[Any]]) -> Any:
    for attempt in range(MAX_ATTEMPTS):
        try:
            return await call()
        except Exception as error:
            if attempt == MAX_ATTEMPTS - 1 or not _is_retryable(error):
                raise
            await asyncio.sleep(min(60.0, 2.0**attempt + random.random()))
    raise RuntimeError("unreachable")


def _decision_answer(*, label: str, probabilities: dict[str, float], provider_confidence: Any) -> Answer:
    return {
        "label": label,
        "probabilities": probabilities,
        "confidence": probabilities.get(label),
        "provider_confidence": provider_confidence,
    }


async def _ask_jev(item: Item) -> Answer:
    from typesafe_sdk import Choice

    response = await _with_retries(
        lambda: _client("typesafe").system_one(
            state=item["state"],
            questions={"label": Choice(instructions=item["instructions"], criteria=item["choices"])},
            model=JEV_DECISION_MODEL,
        )
    )
    choice = response.choices["label"]
    answer = _decision_answer(
        label=choice.choice,
        probabilities=dict(choice.probabilities),
        provider_confidence=getattr(choice, "confidence", None),
    )
    usage = getattr(response, "usage", None)
    answer["model_id"] = response.model
    answer["usage"] = {"input_tokens": getattr(usage, "input_tokens", None)}
    return answer


async def _ask_luna(item: Item) -> Answer:
    response = await _with_retries(
        lambda: _client("openai").decisions.create(
            model="gpt-6-luna",
            input=item["state"],
            questions=[
                {
                    "type": "choice",
                    "name": "label",
                    "instructions": item["instructions"],
                    "choices": [
                        {"value": value, "description": description} if description else {"value": value}
                        for value, description in item["choices"].items()
                    ],
                }
            ],
        )
    )
    choice = response.answers[0]
    if choice.type == "refusal":
        return {"label": None, "error": "refusal", "model_id": response.model}
    answer = _decision_answer(
        label=choice.choice,
        probabilities={option.value: option.probability for option in choice.probabilities},
        provider_confidence=getattr(choice, "confidence", None),
    )
    answer["model_id"] = response.model
    answer["usage"] = {"input_tokens": response.usage.input_tokens}
    return answer


async def _ask_gemini(item: Item) -> Answer:
    response = await _with_retries(
        lambda: _client("google").aio.decisions.create(
            model=GEMINI_DECISION_MODEL,
            input=item["state"],
            questions={
                "label": {
                    "type": "choice",
                    "instructions": item["instructions"],
                    # Gemini requires a string description for every option.
                    "criteria": {value: description or "" for value, description in item["choices"].items()},
                }
            },
        )
    )
    choice = (response.answers or {}).get("label")
    if choice is None or getattr(choice, "type", None) != "choice":
        return {
            "label": None,
            "error": f"no choice answer: {response.prompt_feedback}",
            "model_id": GEMINI_DECISION_MODEL,
        }
    answer = _decision_answer(
        label=choice.choice,
        probabilities=dict(choice.probabilities),
        provider_confidence=choice.confidence,
    )
    answer["model_id"] = GEMINI_DECISION_MODEL
    answer["usage"] = {"input_tokens": getattr(response.usage, "total_input_tokens", None)}
    return answer


def _llm_prompt(item: Item, *, label_only: bool) -> str:
    choices = "\n".join(f"- {value}: {description}" for value, description in item["choices"].items())
    question = f"{item['instructions']}\n\n{item['state']}\n\nLabels:\n{choices}\n\n"
    if label_only:
        return question + "Work through the problem carefully, then answer with the label."
    return (
        question + "Work through the problem carefully, then answer with the label and your "
        "confidence: the probability, from 0 to 1, that your label is correct."
    )


def _llm_schema(item: Item, *, label_only: bool) -> dict[str, Any]:
    if label_only:
        return {
            "type": "object",
            "properties": {"label": {"type": "string", "enum": list(item["choices"])}},
            "required": ["label"],
            "additionalProperties": False,
        }
    return {
        "type": "object",
        "properties": {
            "label": {"type": "string", "enum": list(item["choices"])},
            "confidence": {"type": "number"},
        },
        "required": ["label", "confidence"],
        "additionalProperties": False,
    }


def _llm_answer(*, text: str, model_id: str, usage: dict[str, Any]) -> Answer:
    parsed = json.loads(text)
    return {
        "label": parsed["label"],
        "probabilities": None,
        "confidence": parsed.get("confidence"),
        "provider_confidence": None,
        "model_id": model_id,
        "usage": usage,
    }


async def _ask_opus(item: Item, *, label_only: bool) -> Answer:
    # Opus 5.5 always uses thinking. Set effort to control its depth.
    response = await _with_retries(
        lambda: _client("anthropic").messages.create(
            model="claude-opus-5-5",
            max_tokens=16000,
            output_config={
                "effort": REASONING_EFFORT,
                "format": {
                    "type": "json_schema",
                    "schema": _llm_schema(item, label_only=label_only),
                },
            },
            messages=[{"role": "user", "content": _llm_prompt(item, label_only=label_only)}],
        )
    )
    if response.stop_reason != "end_turn":
        return {
            "label": None,
            "error": f"stop_reason={response.stop_reason}",
            "model_id": response.model,
        }
    text = next(block.text for block in response.content if block.type == "text")
    return _llm_answer(
        text=text,
        model_id=response.model,
        usage={
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
    )


async def _ask_openai_llm(item: Item, *, label_only: bool, model_id: str, effort: str) -> Answer:
    response = await _with_retries(
        lambda: _client("openai").responses.create(
            model=model_id,
            input=_llm_prompt(item, label_only=label_only),
            reasoning={"effort": effort},
            text={
                "format": {
                    "type": "json_schema",
                    "name": "verdict",
                    "schema": _llm_schema(item, label_only=label_only),
                    "strict": True,
                }
            },
        )
    )
    if response.status != "completed":
        return {"label": None, "error": f"status={response.status}", "model_id": response.model}
    return _llm_answer(
        text=response.output_text,
        model_id=response.model,
        usage={
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
    )


async def _ask_sol(item: Item, *, label_only: bool) -> Answer:
    return await _ask_openai_llm(item, label_only=label_only, model_id="gpt-6.1-sol", effort=REASONING_EFFORT)


async def _ask_luna_llm(item: Item, *, label_only: bool) -> Answer:
    return await _ask_openai_llm(item, label_only=label_only, model_id="gpt-6-luna", effort=REASONING_EFFORT)


async def _ask_luna_llm_no_reasoning(item: Item, *, label_only: bool) -> Answer:
    return await _ask_openai_llm(item, label_only=label_only, model_id="gpt-6-luna", effort="none")


@dataclass(frozen=True)
class DecisionModel:
    model_id: str
    """The model ID that the request names. The provider can answer with a more specific one."""
    ask: Callable[[Item], Awaitable[Answer]]


@dataclass(frozen=True)
class LLM:
    model_id: str
    reasoning_effort: str
    ask: Callable[..., Awaitable[Answer]]


MODELS: dict[str, DecisionModel | LLM] = {
    "jev": DecisionModel(JEV_DECISION_MODEL, _ask_jev),
    "luna": DecisionModel("gpt-6-luna", _ask_luna),
    "gemini": DecisionModel(GEMINI_DECISION_MODEL, _ask_gemini),
    "opus-5.5": LLM("claude-opus-5-5", REASONING_EFFORT, _ask_opus),
    "sol-6.1": LLM("gpt-6.1-sol", REASONING_EFFORT, _ask_sol),
    "luna-llm": LLM("gpt-6-luna", REASONING_EFFORT, _ask_luna_llm),
    "luna-llm-none": LLM("gpt-6-luna", "none", _ask_luna_llm_no_reasoning),
}


async def ask(model: str, item: Item, *, label_only: bool = False) -> Answer:
    """Asks one model one choice question.

    Args:
        model: A key of `MODELS`.
        item: The question.
        label_only: True to ask an LLM for the label with no self-reported confidence. Default: False.

    Raises:
        ValueError: If `label_only` is set for a decision model, which always returns probabilities.
    """
    spec = MODELS[model]
    started = time.monotonic()
    if isinstance(spec, LLM):
        answer = await spec.ask(item, label_only=label_only)
    elif label_only:
        raise ValueError(f"{model} is a decision model, so it can't answer with the label only.")
    else:
        answer = await spec.ask(item)
    answer["latency_s"] = round(time.monotonic() - started, 3)
    return answer
