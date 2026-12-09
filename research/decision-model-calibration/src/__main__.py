"""Run the calibration study from its project directory."""

import argparse
import asyncio
import difflib
import os
import pathlib
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from huggingface_hub import hf_hub_download

from src import datasets, runs
from src.models import MODELS
from src.study import (
    calibration,
    design,
    error_overlap,
    error_patterns,
    faithfulness,
    figures,
    order_bias,
    reliability,
    repeats,
    second_sample,
    significance,
    stability,
)

# `order_bias` reads a table that `calibration` writes, so `calibration` runs first.
ANALYSES = [
    calibration,
    order_bias,
    faithfulness,
    error_overlap,
    error_patterns,
    significance,
    repeats,
    second_sample,
    stability,
    reliability,
]
CHECKS = pathlib.Path("checks")
RESULTS_REPO = "arize-ai/labs-decision-model-calibration"
RESULTS_REVISION = "ae0b7117415ebd86c9a05b9d95103b5a441c4472"
RESULTS_ARCHIVE = "decision-model-calibration-results.zip"


def _analyze() -> None:
    for analysis in ANALYSES:
        analysis.main()


def _is_complete(dataset: str, run_name: str) -> bool:
    if not runs.exists(dataset, run_name):
        return False
    with open(runs.path_of(dataset, run_name)) as f:
        return sum(1 for _ in f) >= len(datasets.load_labels(dataset))


async def _run(*, models: list[str], concurrency: int, limit: int | None) -> None:
    phoenix_base_url = os.environ.get("PHOENIX_BASE_URL", "http://localhost:6006")
    for model in models:
        for dataset, variant in design.planned_runs(model):
            run_name = f"{model}{variant.tag if variant else ''}"
            if _is_complete(dataset, run_name):
                continue
            print(f"Running {run_name} on {dataset}.")
            await runs.run(
                model=model,
                dataset=dataset,
                variant=variant,
                phoenix_base_url=phoenix_base_url,
                experiment_metadata=design.experiment_metadata(model, variant),
                concurrency=concurrency,
                limit=limit,
            )


def _fetch_published_results() -> None:
    if runs.RESULTS.is_dir():
        return

    archive = hf_hub_download(
        repo_id=RESULTS_REPO,
        repo_type="dataset",
        revision=RESULTS_REVISION,
        filename=RESULTS_ARCHIVE,
        token=False,
    )
    with TemporaryDirectory(dir=runs.RESULTS.parent) as staging_dir, ZipFile(archive) as release:
        release.extractall(staging_dir)
        try:
            (pathlib.Path(staging_dir) / runs.RESULTS.name).rename(runs.RESULTS)
        except OSError:
            if not runs.RESULTS.is_dir():
                raise


def _check() -> None:
    _fetch_published_results()
    _analyze()
    changed = subprocess.run(["git", "diff", "--", "analysis"], capture_output=True, text=True, check=True).stdout
    untracked = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard", "--", "analysis"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    if changed or untracked:
        sys.exit(f"analysis/ differs from the committed files:\n{untracked}{changed}")
    for script in sorted(CHECKS.glob("*.py")):
        output = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, check=True).stdout
        expected_path = CHECKS / "expected" / f"{script.stem}.txt"
        expected = expected_path.read_text()
        if output != expected:
            difference = "".join(
                difflib.unified_diff(
                    expected.splitlines(keepends=True),
                    output.splitlines(keepends=True),
                    fromfile=str(expected_path),
                    tofile=f"output of {script}",
                )
            )
            sys.exit(f"{script} no longer prints {expected_path}:\n{difference}")
    print("analysis/ and the independent checks match the committed files.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m src", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("datasets", help="download the benchmarks and build data/ and labels/")
    run_parser = commands.add_parser("run", help="run the planned model calls that are missing from results/")
    run_parser.add_argument("models", nargs="+", choices=sorted(MODELS))
    run_parser.add_argument("--concurrency", type=int, default=8)
    run_parser.add_argument("--limit", type=int, default=None, help="ask only N items and record nothing in Phoenix")
    commands.add_parser("analyze", help="rebuild analysis/ from results/ and labels/")
    commands.add_parser("check", help="verify that analysis/ and the independent checks match the committed files")
    figures_parser = commands.add_parser("figures", help="draw the charts from analysis/ and results/")
    figures_parser.add_argument("output_dir", nargs="?", type=pathlib.Path, default=pathlib.Path("figures"))
    args = parser.parse_args()

    if args.command == "datasets":
        datasets.build_all()
    elif args.command == "run":
        asyncio.run(_run(models=args.models, concurrency=args.concurrency, limit=args.limit))
    elif args.command == "analyze":
        _analyze()
    elif args.command == "check":
        _check()
    elif args.command == "figures":
        figures.draw_all(args.output_dir)


if __name__ == "__main__":
    main()
