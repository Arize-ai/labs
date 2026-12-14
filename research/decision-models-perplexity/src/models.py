"""One function per decision model. Each takes an example and returns a list of
probabilities, one per option, in the same order as ``example["labels"]``. That is
the only thing the rest of the study needs.

The three APIs offer the same two question types: a *choice* over unordered options
(for binary classification and candidate selection) and a *score* over an ordered
scale (for ordinal scoring). The clients are created on first use, so importing this
module needs no API keys.

A reusable module: it must not import the study (``src.study``).
"""

import json
from functools import cache

REFUSED = "the model refused to answer"


@cache
def _jev_client():
    from typesafe_sdk import TypeSafeClient

    return TypeSafeClient(model="jev-1.14.0")  # pinned version, so the benchmark is reproducible


@cache
def _openai_client():
    from openai import OpenAI

    return OpenAI()


@cache
def _gemini_client():
    from google import genai

    return genai.Client(http_options={"api_version": "v1beta"})


def _level_texts(example):
    # Text for each level of an ordered scale: "label: description", or just "label".
    return [
        f"{label}: {description}" if description else label
        for label, description in zip(example["labels"], example["descriptions"])
    ]


def _state_text(example):
    # The context as text: unchanged when it is already text, as JSON otherwise.
    state = example["state"]
    return state if isinstance(state, str) else json.dumps(state)


def _named(key, name, description):
    item = {key: name}
    if description:
        item["description"] = description
    return item


def ask_jev(example):
    from typesafe_sdk import Choice, Score

    labels = example["labels"]
    if example["ordered"]:
        question = Score(instructions=example["instruction"], criteria=_level_texts(example))
    else:
        options = {label: description or None for label, description in zip(labels, example["descriptions"])}
        question = Choice(instructions=example["instruction"], criteria=options)

    response = _jev_client().system_one(state=example["state"], questions={"q": question})
    probabilities = response.answers["q"].probabilities

    if example["ordered"]:
        return [probabilities[level] for level in range(len(labels))]  # keyed by level number
    return [probabilities[label] for label in labels]  # keyed by option name


def ask_openai(example):
    labels, descriptions = example["labels"], example["descriptions"]
    if example["ordered"]:
        levels = [_named("label", label, description) for label, description in zip(labels, descriptions)]
        question = {"type": "score", "name": "q", "instructions": example["instruction"], "levels": levels}
    else:
        choices = [_named("value", label, description) for label, description in zip(labels, descriptions)]
        question = {"type": "choice", "name": "q", "instructions": example["instruction"], "choices": choices}

    response = _openai_client().decisions.create(model="gpt-6-luna", input=_state_text(example), questions=[question])
    answer = response.answers[0]
    if answer.type == "refusal":
        raise RuntimeError(REFUSED)

    probabilities = {item.value: item.probability for item in answer.probabilities}
    if example["ordered"]:
        return [probabilities[level] for level in range(len(labels))]
    return [probabilities[label] for label in labels]


def ask_gemini(example):
    labels = example["labels"]
    if example["ordered"]:
        question = {"type": "score", "instructions": example["instruction"], "criteria": _level_texts(example)}
    else:
        options = dict(zip(labels, example["descriptions"]))
        question = {"type": "choice", "instructions": example["instruction"], "criteria": options}

    response = _gemini_client().decisions.create(
        model="gemini-decision-1", input=_state_text(example), questions={"q": question}
    )
    probabilities = response.answers["q"].probabilities

    if example["ordered"]:
        return [probabilities[str(level)] for level in range(len(labels))]  # keyed by "0", "1", ...
    return [probabilities[label] for label in labels]  # keyed by option name


MODELS = {
    "jev-1.14.0": ask_jev,
    "gpt-6-luna": ask_openai,
    "gemini-decision-1": ask_gemini,
}
