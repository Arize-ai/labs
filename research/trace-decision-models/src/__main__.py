"""Benchmark raven-1 and other decision models on labelled agent trajectories. Run from the study directory."""

import argparse
import asyncio
import difflib
import os
import pathlib
import sys
from tempfile import TemporaryDirectory

from src import analyze, models, position, projection, questions, runs, speed, traces, trail
from src.models import DEFAULT_MODELS, MODELS

FIXTURES = pathlib.Path("fixtures")


def _compare(produced_dir: pathlib.Path, expected_dir: pathlib.Path) -> None:
    """Exits with a diff if the two directories' files differ."""
    produced = sorted(path.name for path in produced_dir.iterdir())
    wanted = sorted(path.name for path in expected_dir.iterdir())
    if produced != wanted:
        sys.exit(f"The check writes {produced}, but {expected_dir} has {wanted}.")
    for name in produced:
        actual = (produced_dir / name).read_text()
        expected = (expected_dir / name).read_text()
        if actual != expected:
            difference = "".join(
                difflib.unified_diff(
                    expected.splitlines(keepends=True),
                    actual.splitlines(keepends=True),
                    fromfile=str(expected_dir / name),
                    tofile=f"rebuilt {name}",
                )
            )
            sys.exit(f"The rebuilt {name} no longer matches {expected_dir / name}:\n{difference}")


def _check(update: bool) -> None:
    """Rebuilds the analysis of the synthetic fixtures, and the position test's data and analysis, and compares them.

    With `update`, rewrites the expected files instead.
    """
    position_fixtures = FIXTURES / "position"
    steps = [
        (lambda out: analyze.main(FIXTURES / "data", FIXTURES / "results", out), FIXTURES / "expected"),
        (
            lambda out: position.build(position_fixtures / "source", out, **position.FIXTURE_BUILD),
            position_fixtures / "data",
        ),
        (
            lambda out: position.main(position_fixtures / "data", position_fixtures / "results", out),
            position_fixtures / "expected",
        ),
    ]
    for step, expected_dir in steps:
        if update:
            step(expected_dir)
            continue
        with TemporaryDirectory() as output:
            step(pathlib.Path(output))
            _compare(pathlib.Path(output), expected_dir)
    if not update:
        print("The fixture analysis and the position test match their expected files.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m src", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    datasets_parser = commands.add_parser("datasets", help="export labelled traces from Phoenix into data/")
    datasets_parser.add_argument("project", help="the Phoenix project that holds the annotated traces")
    datasets_parser.add_argument("--limit", type=int, default=300, help="the most root spans to read")

    run_parser = commands.add_parser("run", help="ask models about every trajectory missing from results/")
    run_parser.add_argument("models", nargs="*", choices=sorted(MODELS), default=DEFAULT_MODELS)
    run_parser.add_argument("--fit", choices=["skip", "truncate"], default="skip", help="for trajectories too long")
    run_parser.add_argument("--state-format", choices=["messages", "transcript"], default=None)
    run_parser.add_argument("--concurrency", type=int, default=4)
    run_parser.add_argument("--limit", type=int, default=None, help="ask about at most N new trajectories")
    run_parser.add_argument("--tag", default=None, help="name a second run of the same setup, such as repeat")
    run_parser.add_argument(
        "--effort",
        choices=["low", "medium", "high", "xhigh", "max"],
        default=None,
        help=f"Claude judges' effort, default {models.JUDGE_EFFORT}; needs --tag, such as --tag medium",
    )
    run_parser.add_argument(
        "--suite",
        choices=["main", "position", "speed", "trail"],
        default="main",
        help="the labelled set, the position test, the speed probe, or TRAIL with its own questions",
    )

    commands.add_parser("analyze", help="rebuild analysis/ from results/ and data/")

    position_parser = commands.add_parser("position", help="build or analyze the position test")
    position_commands = position_parser.add_subparsers(dest="position_command", required=True)
    build_parser = position_commands.add_parser("build", help="write data/position/ from the labelled set in data/")
    build_parser.add_argument("--lengths", type=int, nargs="+", default=position.LENGTHS, help="approximate tokens")
    build_parser.add_argument("--depths", type=float, nargs="+", default=position.DEPTHS)
    build_parser.add_argument("--needles", type=int, default=position.NEEDLES, help="needles of each kind")
    build_parser.add_argument("--seed", type=int, default=0)
    position_commands.add_parser("analyze", help="rebuild analysis/position/ from results/position/")

    speed_parser = commands.add_parser("speed", help="build or analyze the speed probe")
    speed_commands = speed_parser.add_subparsers(dest="speed_command", required=True)
    speed_build = speed_commands.add_parser("build", help="write synthetic trajectories to data/speed/")
    speed_build.add_argument("--lengths", type=int, nargs="+", default=speed.LENGTHS, help="approximate tokens")
    speed_build.add_argument("--repeats", type=int, default=speed.REPEATS)
    speed_commands.add_parser("analyze", help="rebuild analysis/speed/ from results/speed/")

    trail_parser = commands.add_parser("trail", help="import or analyze the TRAIL benchmark")
    trail_commands = trail_parser.add_subparsers(dest="trail_command", required=True)
    trail_commands.add_parser("import", help="write data/trail/ from the parquet files in data/trail/raw/data/")
    trail_commands.add_parser("analyze", help="rebuild analysis/trail/ from results/trail/")

    projection_parser = commands.add_parser("projection", help="build, run or analyze the projection suite")
    projection_commands = projection_parser.add_subparsers(dest="projection_command", required=True)
    projection_commands.add_parser("build", help="write data/projection/: haystacks and E0 and E4 topics")
    projection_run = projection_commands.add_parser("run", help="ask one model about one condition's topics")
    projection_run.add_argument("conditions", nargs="+", choices=sorted(projection.CONDITIONS))
    projection_run.add_argument(
        "--model", default=projection.MODEL, choices=sorted(models.MODELS), help="default: raven-1"
    )
    projection_run.add_argument("--concurrency", type=int, default=2)
    projection_run.add_argument("--limit", type=int, default=None, help="ask about at most N new topics")
    projection_commands.add_parser("analyze", help="rebuild analysis/projection/ from results/projection/")

    check_parser = commands.add_parser("check", help="verify the analysis code on the synthetic fixtures")
    check_parser.add_argument("--update", action="store_true", help="rewrite fixtures/expected/ instead")

    args = parser.parse_args()
    if args.command == "datasets":
        base_url = os.environ.get("PHOENIX_BASE_URL", "http://localhost:6006")
        traces.export_from_phoenix(project=args.project, base_url=base_url, limit=args.limit)
    elif args.command == "run":
        if args.effort and not args.tag:
            parser.error("--effort needs --tag, so the run doesn't overwrite the default one")
        if args.effort:
            models.JUDGE_EFFORT = args.effort
        suite = {}
        if args.suite == "position":
            suite = {"traces_path": position.POSITION / "traces.jsonl", "results_dir": position.RESULTS}
        elif args.suite == "speed":
            suite = {"traces_path": speed.SPEED / "traces.jsonl", "results_dir": speed.RESULTS}
        elif args.suite == "trail":
            suite = {"traces_path": trail.TRAIL / "traces.jsonl", "results_dir": trail.RESULTS}
        question_set = questions.TRAIL_QUESTIONS if args.suite == "trail" else questions.QUESTIONS[:]

        # One event loop for every model, because the HTTP clients are reused across runs.
        async def run_all() -> None:
            for model in args.models:
                await runs.run(
                    model,
                    fit=args.fit,
                    state_format=args.state_format,
                    concurrency=args.concurrency,
                    limit=args.limit,
                    tag=args.tag,
                    **suite,
                )

        with questions.use(question_set):
            asyncio.run(run_all())
    elif args.command == "analyze":
        analyze.main()
    elif args.command == "position" and args.position_command == "build":
        position.build(lengths=args.lengths, depths=args.depths, needles=args.needles, seed=args.seed)
    elif args.command == "position":
        position.main()
    elif args.command == "speed" and args.speed_command == "build":
        speed.build(lengths=args.lengths, repeats=args.repeats)
    elif args.command == "speed":
        speed.main()
    elif args.command == "trail" and args.trail_command == "import":
        trail.build()
    elif args.command == "trail":
        with questions.use(questions.TRAIL_QUESTIONS):
            analyze.main(trail.TRAIL, trail.RESULTS, trail.ANALYSIS)
    elif args.command == "projection" and args.projection_command == "build":
        projection.build()
    elif args.command == "projection" and args.projection_command == "run":

        async def run_conditions() -> None:
            for condition in args.conditions:
                await projection.run(condition, model=args.model, concurrency=args.concurrency, limit=args.limit)

        asyncio.run(run_conditions())
    elif args.command == "projection":
        projection.main()
    elif args.command == "check":
        _check(args.update)


if __name__ == "__main__":
    main()
