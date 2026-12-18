"""HaluBench: is an answer faithful to its source passage, or a hallucination?

The dataset has passages, answers and labels but no instruction and no options, so
we write them ourselves. Six sources (DROP, FinanceBench, RAGTruth, covidQA,
halueval, pubmedQA); every question has exactly two options.
"""

from datasets import load_dataset

INSTRUCTION = (
    "Is the answer faithful to the passage? An answer is faithful when the passage supports everything it states."
)
OPTIONS = {
    "Faithful": "The passage supports the answer.",
    "Hallucinated": "The answer states something the passage does not support, or contradicts it.",
}


def _prepare(row):
    return {
        "dataset": "HaluBench",
        "row_id": row["id"],
        "task_id": "halubench/" + row["source_ds"],
        "primitive": "binary_classification",
        "instruction": INSTRUCTION,
        "state": {"passage": row["passage"], "question": row["question"], "answer": row["answer"]},
        "labels": list(OPTIONS),
        "descriptions": list(OPTIONS.values()),
        "gold": 0 if row["label"] == "PASS" else 1,
        "ordered": False,
    }


def examples():
    df = load_dataset("PatronusAI/HaluBench", split="test").to_pandas()
    return [_prepare(row) for _, row in df.iterrows()]
