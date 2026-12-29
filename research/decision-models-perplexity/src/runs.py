"""Run the decision models on the examples and save their answers.

For every model and example we store the probability on the correct option
(``p_gold``, which perplexity is built from), whether the top option was correct
(``correct``), the highest probability (``confidence``), and the full probability
list, so new metrics never need a new run. A failed request stores its error message
instead of stopping the run; a refusal is one kind of failure.

A reusable module: it must not import the study (``src.study``).
"""

import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
from tqdm.auto import tqdm

from src.config import DATA_DIR, RESULT_FILES
from src.datasets import build_examples
from src.models import MODELS

WORKERS = 8


def _run_one(job):
    name, example = job
    row = {
        "dataset": example["dataset"],
        "model": name,
        "row_id": example["row_id"],
        "task_id": example["task_id"],
        "primitive": example["primitive"],
        "n_options": len(example["labels"]),
    }
    try:
        probabilities = MODELS[name](example)
    except Exception as exception:  # noqa: BLE001 (an error is data, not a stop)
        row["error"] = str(exception)
        return row

    gold = example["gold"]
    row["p_gold"] = probabilities[gold]
    row["correct"] = int(np.argmax(probabilities) == gold)
    row["confidence"] = max(probabilities)
    row["probabilities"] = json.dumps(probabilities)
    row["error"] = None
    return row


def run(models):
    """Run the named models (default: all) and save one answers file per dataset.

    A results file that already exists is left in place. To rerun a model, remove its
    rows from the file first, or delete the file to rerun every model on that dataset.
    """
    names = models or list(MODELS)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    examples = build_examples()

    for dataset, file_name in RESULT_FILES.items():
        path = DATA_DIR / file_name
        if path.exists():
            print(f"{dataset}: {path.name} already exists, skipped")
            continue
        jobs = [(name, example) for name in names for example in examples if example["dataset"] == dataset]
        with ThreadPoolExecutor(WORKERS) as pool:
            answers = pd.DataFrame(tqdm(pool.map(_run_one, jobs), total=len(jobs), desc=dataset))
        answers.to_csv(path, index=False)
        print(f"{dataset}: saved {len(answers)} answers to {path}")
