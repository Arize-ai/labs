"""JevBench: a small independent benchmark that compares decision models.

Three public tiers (easy, original, hard) read from GitHub at a fixed commit, so the
data cannot change under us. Each record is already a decision, with a yes/no
question (``noul``), a choice of 3 to 6 options (``choice``), or a level on an
ordered scale (``score``).
"""

import json
from urllib.request import urlopen

COMMIT = "609a664e81f46e03731600bd7bd9f1b7a61257c5"
URL = "https://raw.githubusercontent.com/fstandhartinger/jevbench/{commit}/datasets/public/{tier}.jsonl"
PRIMITIVES = {
    "noul": "binary_classification",
    "choice": "candidate_selection",
    "score": "ordinal_scoring",
}
TIERS = ["easy", "original", "hard"]


def _prepare(record, tier):
    question = record["question"]
    kind, criteria, labels = question["type"], question["criteria"], record["labels"]

    if kind == "noul":  # labels are ["no", "yes"], described under "false" and "true"
        descriptions = [criteria["false"], criteria["true"]]
        gold = labels.index(record["expected"])
    elif kind == "score":  # labels are ["0", "1", ...], the correct answer is a level number
        descriptions = criteria
        gold = record["expected"]
    else:  # one description per option name
        descriptions = [criteria[label] for label in labels]
        gold = labels.index(record["expected"])

    return {
        "dataset": "JevBench",
        "row_id": record["id"],
        "task_id": f"jevbench/{tier}/{record['family']}",
        "primitive": PRIMITIVES[kind],
        "instruction": question["instructions"],
        "state": record["state"],  # plain text, or a dictionary
        "labels": labels,
        "descriptions": descriptions,
        "gold": gold,
        "ordered": kind == "score",
    }


def examples():
    out = []
    for tier in TIERS:
        with urlopen(URL.format(commit=COMMIT, tier=tier)) as response:  # noqa: S310 (fixed https URL)
            lines = response.read().decode("utf-8").splitlines()
        out += [_prepare(json.loads(line), tier) for line in lines if line]
    return out
