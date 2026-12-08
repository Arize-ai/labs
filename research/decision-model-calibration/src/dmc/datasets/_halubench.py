"""HaluBench (PatronusAI): is an answer faithful to a document? Labels are PASS and FAIL."""

from typing import Any

import pandas as pd

from dmc.datasets._download import RAW

SEED = 20261126
INSTRUCTIONS = (
    "Decide whether the answer is faithful to the document. A faithful answer does not offer "
    "new information beyond the document and does not contradict it."
)
CHOICES = {
    "PASS": "The answer is faithful to the document.",
    "FAIL": "The answer adds information that the document does not support, or contradicts the document.",
}
NUM_PER_CELL = 50
EXTRA_NUM_PER_CELL = 170


def _read() -> pd.DataFrame:
    return pd.read_parquet(RAW / "HaluBench__data_test-00000-of-00001.parquet")


def _sample(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.groupby(["source_ds", "label"], group_keys=False).sample(n=NUM_PER_CELL, random_state=SEED)


def _items(sampled: pd.DataFrame) -> list[dict[str, Any]]:
    items = []
    for _, row in sampled.sort_values("id").iterrows():
        items.append(
            {
                "id": row["id"],
                "state": (
                    f"<document>\n{row['passage']}\n</document>\n\n"
                    f"<question>\n{row['question']}\n</question>\n\n<answer>\n{row['answer']}\n</answer>"
                ),
                "instructions": INSTRUCTIONS,
                "choices": CHOICES,
                "expected": row["label"],
                "metadata": {"source": row["source_ds"]},
            }
        )
    return items


def build() -> list[dict[str, Any]]:
    """Samples 50 items for each source dataset and label."""
    return _items(_sample(_read()))


def build_extra() -> list[dict[str, Any]]:
    """Samples up to 170 more items for each source dataset and label, none of them in the first sample.

    RAGTruth has only 110 unused FAIL items.
    """
    frame = _read()
    unused = frame.drop(_sample(frame).index)
    sampled = pd.concat(
        cell.sample(n=min(EXTRA_NUM_PER_CELL, len(cell)), random_state=SEED + 1)
        for _, cell in unused.groupby(["source_ds", "label"])
    )
    return _items(sampled)
