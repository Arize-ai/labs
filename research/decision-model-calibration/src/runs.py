"""Runs a model on a dataset and loads the answers.

A run is one model's answers to one dataset, stored in `results/<dataset>/<run>.jsonl` with one
`{"id", "result"}` line per item. `run` records each run as a Phoenix experiment and skips the items that the
results file already answers, so a rerun calls the model only for what is missing.

Run from the project folder: paths are relative to it.
"""

import asyncio
import json
import pathlib
from dataclasses import dataclass
from typing import Any, Callable

import httpx
import pandas as pd
from phoenix.client import AsyncClient

from src import datasets
from src.models import LLM, MODELS, Answer, Item, ask

RESULTS = pathlib.Path("results")


def _unchanged(value: Any) -> Any:
    return value


@dataclass(frozen=True)
class Variant:
    """A change to how a run asks its questions. The run is named `<model><tag>`."""

    tag: str
    rewrite_item: Callable[[Item], Item] = _unchanged
    restore_answer: Callable[[Answer], Answer] = _unchanged
    """Maps an answer to a rewritten item back to the dataset's labels."""
    label_only: bool = False
    """True to ask an LLM for the label with no self-reported confidence."""


def path_of(dataset: str, run_name: str) -> pathlib.Path:
    return RESULTS / dataset / f"{run_name}.jsonl"


def exists(dataset: str, run_name: str) -> bool:
    return path_of(dataset, run_name).exists()


def load(dataset: str, run_name: str) -> pd.DataFrame:
    """Returns one row per answered item: the answer, the expected label, the item's metadata, and `correct`.

    A failed or refused call has an `error` and no `label` or `confidence`, and counts as not correct.
    """
    labels = {row["id"]: row for row in datasets.load_labels(dataset)}
    rows = {}
    with open(path_of(dataset, run_name)) as f:
        for line in f:
            row = json.loads(line)
            label, answer = labels[row["id"]], row["result"]
            rows[row["id"]] = {
                "id": row["id"],
                "expected": label["expected"],
                "label": answer.get("label"),
                "confidence": answer.get("confidence"),
                "provider_confidence": answer.get("provider_confidence"),
                "error": answer.get("error"),
                **label["metadata"],
            }
    frame = pd.DataFrame(rows.values())
    frame["correct"] = frame["label"] == frame["expected"]
    return frame


async def _get_or_create_phoenix_dataset(client: AsyncClient, name: str) -> Any:
    dataset = datasets.DATASETS[name]
    try:
        return await client.datasets.get_dataset(dataset=dataset.phoenix_name)
    except (ValueError, httpx.HTTPStatusError):
        items = datasets.load_items(name)
        return await client.datasets.create_dataset(
            name=dataset.phoenix_name,
            dataset_description=dataset.description,
            inputs=[
                {"state": item["state"], "instructions": item["instructions"], "choices": item["choices"]}
                for item in items
            ],
            outputs=[{"label": item["expected"]} for item in items],
            metadata=[{"item_id": item["id"], **item["metadata"]} for item in items],
        )


async def run(
    *,
    model: str,
    dataset: str,
    variant: Variant | None = None,
    phoenix_base_url: str,
    experiment_metadata: dict[str, Any] | None = None,
    concurrency: int = 8,
    limit: int | None = None,
) -> None:
    """Asks one model every item of a dataset and appends the answers to the run's results file.

    Args:
        model: A key of `src.models.MODELS`.
        dataset: A key of `src.datasets.DATASETS`. The dataset must be built.
        variant: How this run differs from the model's main run. Default: the main run.
        phoenix_base_url: The Phoenix server that records the experiment.
        experiment_metadata: Extra metadata for the Phoenix experiment.
        concurrency: The number of items to ask at once. Default: 8.
        limit: Asks only this many items and records nothing in Phoenix. Default: every item.
    """
    variant = variant or Variant(tag="")
    run_name = f"{model}{variant.tag}"
    cache_path = path_of(dataset, run_name)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache: dict[str, Answer] = {}
    if cache_path.exists():
        with open(cache_path) as f:
            for line in f:
                row = json.loads(line)
                cache[row["id"]] = row["result"]
    cache_lock = asyncio.Lock()

    client = AsyncClient(base_url=phoenix_base_url)
    phoenix_dataset = await _get_or_create_phoenix_dataset(client, dataset)

    async def task(example: Any) -> Answer:
        item_id = example["metadata"]["item_id"]
        if item_id in cache:
            return cache[item_id]
        item = variant.rewrite_item({"id": item_id, **example["input"]})
        answer = variant.restore_answer(await ask(model, item, label_only=variant.label_only))
        async with cache_lock:
            cache[item_id] = answer
            with open(cache_path, "a") as f:
                f.write(json.dumps({"id": item_id, "result": answer}) + "\n")
        return answer

    def correct(output: Answer, expected: dict[str, Any]) -> bool:
        return output.get("label") == expected["label"]

    def confidence(output: Answer) -> float:
        return float(output.get("confidence") or 0.0)

    spec = MODELS[model]
    evaluators: dict[str, Any] = {"correct": correct}
    if not variant.label_only:
        evaluators["confidence"] = confidence
    await client.experiments.run_experiment(
        dataset=phoenix_dataset,
        task=task,
        evaluators=evaluators,
        experiment_name=run_name,
        experiment_description=f"{spec.model_id} on {dataset}",
        experiment_metadata={
            "model": spec.model_id,
            "kind": "llm" if isinstance(spec, LLM) else "decision",
            "reasoning_effort": spec.reasoning_effort if isinstance(spec, LLM) else None,
            **(experiment_metadata or {}),
        },
        dry_run=limit if limit else False,
        concurrency=concurrency,
        timeout=900,
        retries=1,
    )
