"""Builds the datasets and loads them.

A dataset is a list of items. An item is one choice question and its expected label:
`{"id", "state", "instructions", "choices", "expected", "metadata"}`.

The text of an item comes from a public benchmark, so it isn't committed. `build_all` downloads the benchmarks and
writes each dataset to `data/`, which Git ignores. It also writes `labels/`, which is committed. A labels file has
each item's ID, expected label, and metadata, which is all that an analysis of the answers needs.

Run from the project folder: paths are relative to it.
"""

import json
import pathlib
from dataclasses import dataclass
from typing import Any, Callable

from dmc.datasets import _halubench, _judgebench, _proofwriter
from dmc.datasets._download import download_all

DATA = pathlib.Path("data")
LABELS = pathlib.Path("labels")
JUDGEBENCH_LABEL_CHECK = LABELS / "judgebench_label_check.csv"


def _metadata(item: dict[str, Any]) -> dict[str, Any]:
    return item["metadata"]


@dataclass(frozen=True)
class Dataset:
    phoenix_name: str
    """The name of the dataset in Phoenix, where runs are recorded as experiments."""
    description: str
    build: Callable[[], list[dict[str, Any]]]
    label_metadata: Callable[[dict[str, Any]], dict[str, Any]] = _metadata
    """Returns the metadata to commit for one item."""


DATASETS = {
    "judgebench": Dataset(
        phoenix_name="decision-confidence/judgebench-both-orders",
        description=(
            "JudgeBench (ScalerLab, 620 response pairs with objective correctness labels), "
            "each pair shown in both A/B orders. Task: pick the correct response."
        ),
        build=_judgebench.build,
    ),
    "proofwriter": Dataset(
        phoenix_name="decision-confidence/proofwriter-owa-depth5",
        description=(
            "ProofWriter OWA depth-5 test split, 30 items per (proof depth 0-5 x label). "
            "Labels come from a theorem prover. Task: True / False / Unknown."
        ),
        build=_proofwriter.build,
        label_metadata=_proofwriter.label_metadata,
    ),
    "halubench": Dataset(
        phoenix_name="decision-confidence/halubench-sample",
        description=(
            "HaluBench (PatronusAI) faithfulness benchmark, 50 items per (source dataset x label). "
            "Task: is the answer faithful to the document, PASS or FAIL."
        ),
        build=_halubench.build,
    ),
    "halubench-extra": Dataset(
        phoenix_name="decision-confidence/halubench-extra-sample",
        description=(
            "HaluBench (PatronusAI) faithfulness benchmark, up to 170 more items per (source dataset x label), "
            "none of them in the first sample. Task: is the answer faithful to the document, PASS or FAIL."
        ),
        build=_halubench.build_extra,
    ),
}


def _read_jsonl(path: pathlib.Path) -> list[dict[str, Any]]:
    with open(path) as f:
        return [json.loads(line) for line in f]


def _write_jsonl(path: pathlib.Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def load_items(name: str) -> list[dict[str, Any]]:
    """Returns the items of a dataset, with their text.

    Raises:
        FileNotFoundError: If the dataset isn't built. Run `build_all` first.
    """
    return _read_jsonl(DATA / f"{name}.jsonl")


def load_labels(name: str) -> list[dict[str, Any]]:
    """Returns `{"id", "expected", "metadata"}` for each item of a dataset, from the committed labels file."""
    return _read_jsonl(LABELS / f"{name}.jsonl")


def build_all() -> None:
    """Downloads the benchmarks, then builds each dataset that `data/` doesn't have and rewrites `labels/`."""
    download_all()
    for name, dataset in DATASETS.items():
        path = DATA / f"{name}.jsonl"
        if not path.exists():
            items = dataset.build()
            ids = [item["id"] for item in items]
            assert len(ids) == len(set(ids)), f"{name} has duplicate item IDs"
            _write_jsonl(path, items)
        labels = [
            {"id": item["id"], "expected": item["expected"], "metadata": dataset.label_metadata(item)}
            for item in load_items(name)
        ]
        _write_jsonl(LABELS / f"{name}.jsonl", labels)
    _judgebench.check_labels().to_csv(JUDGEBENCH_LABEL_CHECK, index=False)
