"""DecisionBench: 42 decision tasks across legal, finance, safety, agent control.

Options per question range from 2 to 255. See the dataset card for the task list.
"""

import json

from datasets import load_dataset
from src.config import EXCLUDED_TASKS


def _prepare(row):
    candidates = json.loads(row["candidates_json"])
    ordered = row["primitive"] == "ordinal_scoring"
    if ordered:
        candidates.sort(key=lambda candidate: candidate["ordinal_value"])

    return {
        "dataset": "DecisionBench",
        "row_id": row["row_id"],
        "task_id": row["task_id"],
        "primitive": row["primitive"],
        "instruction": row["instruction"],
        "state": json.loads(row["state_json"]),
        "labels": [candidate["label"] for candidate in candidates],
        "descriptions": [candidate["description"] or "" for candidate in candidates],
        "gold": [candidate["id"] for candidate in candidates].index(row["gold_candidate_id"]),
        "ordered": ordered,
    }


def examples():
    df = load_dataset("Hanno-Labs/decision-bench", split="eval").to_pandas()
    df = df[~df["task_id"].isin(EXCLUDED_TASKS)]
    return [_prepare(row) for _, row in df.iterrows()]
