"""Resumable runs. Each run appends one line per trajectory to `results/<run name>.jsonl`."""

import asyncio
import json
import pathlib

from src import traces
from src.models import MODELS, Fit, StateFormat, ask

RESULTS = pathlib.Path("results")


def run_name(model: str, *, fit: Fit, state_format: StateFormat | None, tag: str | None = None) -> str:
    """Names a run after its model, plus a suffix for each setting that differs from the model's default.

    A `tag` such as `repeat` names a second run of the same setup, to measure how often answers change.
    """
    name = model
    if fit == "truncate":
        name += "-truncated"
    if state_format and state_format != MODELS[model].state_format:
        name += f"-{state_format}"
    if tag:
        name += f"-{tag}"
    return name


def _done(path: pathlib.Path) -> set[str]:
    if not path.exists():
        return set()
    with open(path) as f:
        return {json.loads(line)["id"] for line in f}


async def run(
    model: str,
    *,
    fit: Fit = "skip",
    state_format: StateFormat | None = None,
    concurrency: int = 4,
    limit: int | None = None,
    tag: str | None = None,
    traces_path: pathlib.Path = traces.TRACES,
    results_dir: pathlib.Path = RESULTS,
) -> pathlib.Path:
    """Asks one model about every trajectory in `traces_path` that the run hasn't answered yet.

    A call that raises is recorded with its `error` so the run can finish. Delete those lines to retry them.
    """
    path = results_dir / f"{run_name(model, fit=fit, state_format=state_format, tag=tag)}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    done = _done(path)
    pending = [trace for trace in traces.iter_traces(traces_path) if trace["id"] not in done][:limit]
    print(f"{path}: {len(done)} done, {len(pending)} to ask.")
    semaphore, lock = asyncio.Semaphore(concurrency), asyncio.Lock()

    async def one(trace: dict) -> None:
        async with semaphore:
            try:
                answer = await ask(model, trace, fit=fit, state_format=state_format)
            except Exception as error:
                answer = {"error": f"{type(error).__name__}: {error}"[:500], "model_id": MODELS[model].model_id}
        async with lock:
            with open(path, "a") as f:
                f.write(json.dumps({"id": trace["id"], "result": answer}, ensure_ascii=False) + "\n")

    await asyncio.gather(*(one(trace) for trace in pending))
    return path
