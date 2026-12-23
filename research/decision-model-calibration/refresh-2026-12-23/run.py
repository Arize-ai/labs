"""Run pinned decision models on the published benchmark inputs."""

import argparse
import asyncio
import json
import math
import random
from pathlib import Path

from src import datasets, runs
from src.models import MODELS, Answer, Item, ask

OUTPUT = Path("data/refresh-2026-12-23")
VERSIONS = {"jev": "jev-1.16.0", "gemini": "gemini-decision-2", "luna": "gpt-6-luna"}


def validate(answer: Answer, item: Item, version: str) -> None:
    if answer["model_id"] != version:
        raise ValueError(f"Expected {version}, got {answer['model_id']}")
    if answer.get("error"):
        return
    probabilities = answer["probabilities"]
    if (
        probabilities.keys() != item["choices"].keys()
        or not all(0 <= p <= 1 for p in probabilities.values())
        or not math.isclose(sum(probabilities.values()), 1, abs_tol=0.016)
        or answer["confidence"] != max(probabilities.values())
    ):
        raise ValueError(f"Unexpected probability response for {item['id']}")


async def run(model: str, concurrency: int, sample: int | None) -> None:
    version = VERSIONS[model]
    if MODELS[model].model_id != version:
        raise ValueError(f"Configure {model} to request {version} before running the refresh")
    incomplete = []
    for dataset in datasets.DATASETS:
        items = datasets.load_items(dataset)
        labels = datasets.load_labels(dataset)
        if [(i["id"], i["expected"]) for i in items] != [(i["id"], i["expected"]) for i in labels]:
            raise ValueError(f"{dataset} inputs differ from published labels")
        if sample is not None:
            items = random.Random(20261223).sample(items, sample)
        path = OUTPUT / ("pilot" if sample is not None else "results") / dataset / f"{model}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        cached = {}
        if path.exists():
            cached = {row["id"]: row["result"] for row in datasets._read_jsonl(path)}
        pending = []
        for item in items:
            if item["id"] in cached:
                validate(cached[item["id"]], item, version)
            else:
                pending.append(item)

        failures = []
        with path.open("a", buffering=1) as output:

            async def answer_items() -> None:
                while pending:
                    item = pending.pop()
                    try:
                        answer = await ask(model, item)
                        validate(answer, item, version)
                    except Exception as error:
                        signature = (type(error).__name__, getattr(error, "status_code", getattr(error, "code", None)))
                        if signature not in failures:
                            print(f"{model} {dataset} {item['id']} failed: {signature}", flush=True)
                        failures.append(signature)
                        if signature[1] in (400, 401, 402, 403, 404):
                            raise RuntimeError(f"{model} request failed: {signature}") from None
                        continue
                    cached[item["id"]] = answer
                    output.write(json.dumps({"id": item["id"], "result": answer}) + "\n")
                    if len(cached) % 250 == 0 or len(cached) == len(items):
                        print(f"{model} {dataset}: {len(cached)}/{len(items)}", flush=True)

            async with asyncio.TaskGroup() as tasks:
                for _ in range(min(concurrency, len(pending))):
                    tasks.create_task(answer_items())
        if failures:
            incomplete.append(f"{dataset}: {len(failures)} calls")
        if sample is not None:
            baseline = {row["id"]: row["result"] for row in datasets._read_jsonl(runs.path_of(dataset, model))}
            fields = ("label", "probabilities")
            matches = sum(
                all(cached[item["id"]].get(field) == baseline[item["id"]].get(field) for field in fields)
                for item in items
                if item["id"] in cached
            )
            print(f"{model} {dataset}: {matches}/{len(items)} labels and probability vectors match", flush=True)
    if incomplete:
        raise RuntimeError(f"Rerun {model} to retry incomplete calls ({', '.join(incomplete)})")


def positive_count(value: str) -> int:
    count = int(value)
    if count < 1:
        raise argparse.ArgumentTypeError("Expected a positive count")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=VERSIONS)
    parser.add_argument("--concurrency", type=positive_count, default=12)
    parser.add_argument("--sample", type=positive_count)
    args = parser.parse_args()
    asyncio.run(run(args.model, args.concurrency, args.sample))
