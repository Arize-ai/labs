"""ProofWriter (open-world, depth 5): does a statement follow from facts and rules? Labels come from a prover."""

import re
from typing import Any

import pandas as pd

from dmc.datasets._download import RAW

SEED = 20261126
INSTRUCTIONS = (
    "Using only the facts and rules given (no outside knowledge), decide whether the "
    "statement is True, False, or Unknown. Apply the rules repeatedly, for as many steps "
    "as needed. Do not assume anything that is not stated or derivable: a statement that "
    "cannot be derived is not thereby false."
)
CHOICES = {
    "True": "The statement can be derived from the facts and rules.",
    "False": "The negation of the statement can be derived from the facts and rules.",
    "Unknown": "Neither the statement nor its negation can be derived from the facts and rules.",
}
NUM_PER_CELL = 30
STATEMENT_PREFIX = "Statement: "


def build() -> list[dict[str, Any]]:
    """Samples 30 questions for each proof depth (0 to 5) and label."""
    frame = pd.read_parquet(RAW / "proofwriter__test-00000-of-00001-3e27b013c60e12d8.parquet")
    frame = frame[(frame["config"] == "depth-5") & (frame["QDep"] <= 5)]
    frame = frame.drop_duplicates(subset=["theory", "question"])
    sampled = frame.groupby(["QDep", "answer"], group_keys=False).sample(n=NUM_PER_CELL, random_state=SEED)
    items = []
    sampled = sampled.sort_values(["id", "question"])
    question_index = sampled.groupby("id").cumcount()
    for (_, row), index in zip(sampled.iterrows(), question_index):
        items.append(
            {
                "id": f"{row['id']}-q{index}",
                "state": f"Facts and rules:\n{row['theory']}\n\n{STATEMENT_PREFIX}{row['question']}",
                "instructions": INSTRUCTIONS,
                "choices": CHOICES,
                "expected": row["answer"],
                "metadata": {
                    "depth": int(row["QDep"]),
                    "theory_type": row["id"].split("-OWA")[0],
                    "num_facts": int(row["NFact"]),
                    "num_rules": int(row["NRule"]),
                    "proofs": row["allProofs"],
                },
            }
        )
    return items


def label_metadata(item: dict[str, Any]) -> dict[str, Any]:
    """Returns the metadata to commit: no proof text, plus whether the statement is negated."""
    metadata = {key: value for key, value in item["metadata"].items() if key != "proofs"}
    statement = item["state"].rsplit(STATEMENT_PREFIX, 1)[1]
    metadata["statement_negated"] = re.search(r"\bnot\b", statement) is not None
    return metadata
