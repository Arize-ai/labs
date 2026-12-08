"""The study's design: which models answer which datasets in which variants, and the definitions every analysis uses."""

import json
import pathlib
from typing import Any

import numpy as np
import pandas as pd

from src import runs
from src.models import LLM, MODELS, Answer, Item
from src.runs import Variant

ANALYSIS = pathlib.Path("analysis")
# The last digits of a p-value differ between CPUs, and `check` compares the files byte for byte.
SIGNIFICANT_DIGITS = 6

DECISION_MODELS = ["jev", "luna", "gemini"]
# The strongest LLMs in the study. Their agreement with a label decides whether the label is trusted.
FRONTIER_MODELS = ["opus-5.5", "sol-6.1"]
# Each of these LLMs also answers every item five more times with the label only.
REPEATED_LLMS = ["opus-5.5", "sol-6.1", "luna-llm", "luna-llm-none"]
NUM_REPEATS = 5

# An answer is confident when its confidence is at least this high.
CONFIDENT = 0.95


def _to_drop_in(item: Item) -> Item:
    """Reshapes an item the way phoenix-evals sends a classification prompt to a decision model.

    The whole rendered prompt becomes the input, the question carries a fixed generic instruction, and the labels
    have no descriptions.
    """
    choices = "\n".join(f"- {value}: {description}" for value, description in item["choices"].items())
    return {
        **item,
        "state": f"{item['instructions']}\n\n{item['state']}\n\nLabels:\n{choices}",
        "instructions": "Select the single best label for the input.",
        "choices": {value: None for value in item["choices"]},
    }


def _reverse_choices(item: Item) -> Item:
    return {**item, "choices": dict(reversed(list(item["choices"].items())))}


def _rename_ab_to_xy(item: Item) -> Item:
    state = item["state"].replace("response_A>", "response_X>").replace("response_B>", "response_Y>")
    instructions = item["instructions"].replace("(A and B)", "(X and Y)")
    choices = {"X": "Response X is the correct response.", "Y": "Response Y is the correct response."}
    return {**item, "state": state, "instructions": instructions, "choices": choices}


_XY_TO_AB = {"X": "A", "Y": "B"}


def _map_xy_answer_to_ab(answer: Answer) -> Answer:
    mapped = dict(answer)
    if answer.get("label") in _XY_TO_AB:
        mapped["label"] = _XY_TO_AB[answer["label"]]
    if answer.get("probabilities"):
        mapped["probabilities"] = {_XY_TO_AB.get(key, key): value for key, value in answer["probabilities"].items()}
    return mapped


REPEAT = Variant(tag="-rep2")
DROP_IN = Variant(tag="-dropin", rewrite_item=_to_drop_in)
# Lists the answer options in the opposite order. The input text is unchanged.
REVERSED_OPTIONS = Variant(tag="-reversed", rewrite_item=_reverse_choices)
# Renames the JudgeBench responses and labels from A and B to X and Y, to separate letter bias from position bias.
XY_LABELS = Variant(tag="-xy", rewrite_item=_rename_ab_to_xy, restore_answer=_map_xy_answer_to_ab)
LABEL_ONLY_REPEATS = [Variant(tag=f"-vote{repeat}", label_only=True) for repeat in range(1, NUM_REPEATS + 1)]


def planned_runs(model: str) -> list[tuple[str, Variant | None]]:
    """Returns every (dataset, variant) that the study runs for a model. A variant of None is the main run."""
    if model in DECISION_MODELS:
        planned: list[tuple[str, Variant | None]] = [
            (dataset, None) for dataset in ("proofwriter", "judgebench", "halubench", "halubench-extra")
        ]
        planned += [(dataset, variant) for dataset in ("proofwriter", "judgebench") for variant in (REPEAT, DROP_IN)]
        planned += [("judgebench", REVERSED_OPTIONS), ("judgebench", XY_LABELS)]
        return planned
    planned = [
        (dataset, variant)
        for dataset in ("proofwriter", "judgebench", "halubench")
        for variant in (None, *LABEL_ONLY_REPEATS)
    ]
    if model in FRONTIER_MODELS:
        planned.append(("halubench-extra", None))
    return planned


def experiment_metadata(model: str, variant: Variant | None) -> dict[str, Any]:
    """Returns the metadata that labels a run's Phoenix experiment as part of this study."""
    if not isinstance(MODELS[model], LLM):
        confidence_definition = "probability of chosen label"
    elif variant is not None and variant.label_only:
        confidence_definition = "none (label only)"
    else:
        confidence_definition = "self-reported"
    return {
        "study": "decision-model-calibration",
        "confidence_definition": confidence_definition,
        "variant": variant.tag.lstrip("-") if variant else None,
    }


def decision_models_with_run(dataset: str) -> list[str]:
    return [model for model in DECISION_MODELS if runs.exists(dataset, model)]


def cluster_of(*, dataset: str, frame: pd.DataFrame) -> pd.Series:
    """Returns the group of dependent items that each row belongs to.

    A JudgeBench pair appears in both orders, and a ProofWriter theory supplies several questions. HaluBench items
    are independent.
    """
    if dataset == "judgebench":
        return frame["pair_id"]
    if dataset == "proofwriter":
        return frame["id"].str.rsplit("-q", n=1).str[0]
    return frame["id"]


def trusted_item_ids(dataset: str) -> set[str]:
    """Returns the items whose label both frontier models answered and agreed with."""
    frontier = [runs.load(dataset, model).set_index("id") for model in FRONTIER_MODELS]
    return set.intersection(*(set(run.index[run["error"].isna() & run["correct"]]) for run in frontier))


def _round_floats(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _round_floats(entry) for key, entry in value.items()}
    if isinstance(value, (list, tuple)):
        return [_round_floats(entry) for entry in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float):
        return float(f"{value:.{SIGNIFICANT_DIGITS}g}")
    return value


def write_summary(name: str, summary: dict[str, Any]) -> None:
    """Writes one JSON file in `analysis/`, with every float rounded to `SIGNIFICANT_DIGITS`."""
    with open(ANALYSIS / name, "w") as f:
        json.dump(_round_floats(summary), f, indent=2)
