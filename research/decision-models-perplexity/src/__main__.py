"""Command line for the study: ``datasets``, ``run``, ``analyze``, ``figures``, ``check``.

Heavy, key-dependent modules are imported inside their command, so ``check`` and
``analyze`` never pull in the model clients or the dataset downloaders.
"""

import json
import sys

from src.config import ANALYSIS_DIR


def _write(name, obj):
    path = ANALYSIS_DIR / f"{name}.json"
    with open(path, "w") as handle:
        json.dump(obj, handle, indent=2)
        handle.write("\n")
    return path


def _datasets():
    from collections import Counter

    from src.datasets import build_examples

    examples = build_examples()
    counts = Counter(example["dataset"] for example in examples)
    for dataset, count in counts.items():
        print(f"{dataset}: {count} examples")


def _run(models):
    from src.runs import run

    run(models)


def _analyze():
    from src.study.analysis import compute_all, load_results
    from src.study.results import ensure_results

    results = load_results(ensure_results())
    ANALYSIS_DIR.mkdir(parents=True, exist_ok=True)
    for name, obj in compute_all(results).items():
        print(f"wrote {_write(name, obj)}")


def _figures():
    from src.study.figures import figures

    figures()


def _check():
    """Rebuild the analysis from the pinned answers and compare with the committed JSON."""
    from src.study.analysis import compute_all, load_results
    from src.study.results import ensure_results

    results = load_results(ensure_results())
    computed = compute_all(results)

    mismatches = []
    for name, obj in computed.items():
        path = ANALYSIS_DIR / f"{name}.json"
        fresh = json.dumps(obj, indent=2) + "\n"
        if not path.exists():
            mismatches.append(f"{path.name}: missing (run `make analyze`)")
        elif path.read_text() != fresh:
            mismatches.append(f"{path.name}: does not match a fresh rebuild (run `make analyze`)")

    if mismatches:
        print("Check failed:")
        for line in mismatches:
            print(f"  - {line}")
        sys.exit(1)
    print(f"Check passed: {len(computed)} analysis files match a fresh rebuild.")


def main(argv):
    if not argv:
        print("usage: python -m src {datasets|run|analyze|figures|check}")
        sys.exit(2)
    command, rest = argv[0], argv[1:]
    if command == "datasets":
        _datasets()
    elif command == "run":
        _run(rest)
    elif command == "analyze":
        _analyze()
    elif command == "figures":
        _figures()
    elif command == "check":
        _check()
    else:
        print(f"unknown command: {command}")
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv[1:])
