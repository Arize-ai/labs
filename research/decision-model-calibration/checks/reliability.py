"""Independently recounts the full-range calibration tables from the labels and the published model answers."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = {
    "proofwriter": ["proofwriter"],
    "judgebench": ["judgebench"],
    "halubench": ["halubench", "halubench-extra"],
    "halubench_first_sample": ["halubench"],
}
MODELS = ["jev", "luna", "gemini", "opus-5.5", "sol-6.1", "luna-llm", "luna-llm-none"]
DECISION_MODELS = ["jev", "luna", "gemini"]
LOWER_EDGES = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99]
CUTOFFS = [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99]


def read_jsonl(path: Path) -> list[dict]:
    with path.open() as f:
        return [json.loads(line) for line in f]


def load(datasets: list[str], model: str) -> list[dict] | None:
    """Returns one row per item: the ID, whether the call failed, and the answer's confidence and correctness."""
    rows = []
    for dataset in datasets:
        path = ROOT / "results" / dataset / f"{model}.jsonl"
        if not path.exists():
            return None
        expected = {item["id"]: item["expected"] for item in read_jsonl(ROOT / "labels" / f"{dataset}.jsonl")}
        answers = {record["id"]: record["result"] for record in read_jsonl(path)}
        assert answers.keys() == expected.keys(), (dataset, model)
        for item_id, answer in answers.items():
            failed = answer.get("label") is None
            assert failed == ("error" in answer), (dataset, model, item_id)
            rows.append(
                {
                    "id": item_id,
                    "failed": failed,
                    "confidence": answer.get("confidence"),
                    "provider_confidence": answer.get("provider_confidence"),
                    "correct": answer.get("label") == expected[item_id],
                }
            )
    return rows


def bin_of(confidence: float) -> int:
    return max(index for index, edge in enumerate(LOWER_EDGES) if confidence >= edge)


def wrong_of(rows: list[dict]) -> str:
    return f"{sum(not row['correct'] for row in rows)}/{len(rows)}"


def recount(rows: list[dict]) -> dict:
    answered = [row for row in rows if not row["failed"]]
    return {
        "n": len(answered),
        "failed": len(rows) - len(answered),
        "wrong": sum(not row["correct"] for row in answered),
        "mean_confidence": sum(row["confidence"] for row in answered) / len(answered),
        "bins": [
            wrong_of([row for row in answered if bin_of(row["confidence"]) == index])
            for index in range(len(LOWER_EDGES))
        ],
        "cutoffs": [wrong_of([row for row in answered if row["confidence"] >= cutoff]) for cutoff in CUTOFFS],
        "provider": wrong_of([row for row in answered if (row["provider_confidence"] or 0) >= 0.95]),
    }


def compare_with_analysis(sample: str, model: str, counts: dict, analysis: dict) -> None:
    entry = analysis["samples"][sample]["models"][model]
    assert entry["n"] == counts["n"] and entry["num_failed_calls"] == counts["failed"], (sample, model)
    assert abs(entry["accuracy"] - (1 - counts["wrong"] / counts["n"])) < 1e-5, (sample, model)
    assert abs(entry["mean_confidence"] - counts["mean_confidence"]) < 1e-5, (sample, model)
    assert [f"{row['num_wrong']}/{row['n']}" for row in entry["bins"]] == counts["bins"], (sample, model)
    assert [
        f"{entry['at_or_above'][str(cutoff)]['num_wrong']}/{entry['at_or_above'][str(cutoff)]['n']}"
        for cutoff in CUTOFFS
    ] == counts["cutoffs"], (sample, model)
    if model in DECISION_MODELS:
        field = entry["provider_confidence_field"]["at_or_above_0.95"]
        assert f"{field['num_wrong']}/{field['n']}" == counts["provider"], (sample, model)


def report(sample: str, model: str, counts: dict) -> None:
    accuracy = 1 - counts["wrong"] / counts["n"]
    print(
        f"{model:14s} n={counts['n']} failed={counts['failed']} acc={accuracy:.2%} "
        f"mean_conf={counts['mean_confidence']:.2%}"
    )
    print("  wrong/n by bin:    " + "  ".join(counts["bins"]))
    print("  wrong/n at cutoff: " + "  ".join(counts["cutoffs"]))
    if model in DECISION_MODELS:
        print(f"  wrong/n at API confidence field >= 0.95: {counts['provider']}")


def main() -> None:
    analysis = json.loads((ROOT / "analysis" / "reliability.json").read_text())
    assert analysis["bin_edges"] == LOWER_EDGES + [1.0] and analysis["cutoffs"] == CUTOFFS
    print("bins start at:  " + "  ".join(map(str, LOWER_EDGES)))
    print("cutoffs:        " + "  ".join(map(str, CUTOFFS)))
    answers = {sample: {model: load(datasets, model) for model in MODELS} for sample, datasets in SAMPLES.items()}
    for sample, by_model in answers.items():
        print(f"\n=== {sample} ===")
        present = [model for model, rows in by_model.items() if rows is not None]
        assert present == list(analysis["samples"][sample]["models"]), sample
        for model in present:
            counts = recount(by_model[model])
            compare_with_analysis(sample, model, counts, analysis)
            report(sample, model, counts)

    opus = {row["id"]: row for row in answers["halubench"]["opus-5.5"]}
    sol = {row["id"]: row for row in answers["halubench"]["sol-6.1"]}
    both_answered = {item for item in opus if not opus[item]["failed"] and not sol[item]["failed"]}
    both_match = {item for item in both_answered if opus[item]["correct"] and sol[item]["correct"]}
    both_reject = {item for item in both_answered if not opus[item]["correct"] and not sol[item]["correct"]}
    agreement = {
        "num_items": len(opus),
        "both_match_label": len(both_match),
        "both_reject_label": len(both_reject),
        "one_matches_label": len(both_answered) - len(both_match) - len(both_reject),
        "a_call_failed": len(opus) - len(both_answered),
    }
    assert agreement == analysis["halubench_label_agreement"]
    print(f"\n=== halubench: Opus and Sol against the benchmark label ===\n{agreement}")
    subsets = {
        "halubench_excluding_disputed_labels": set(opus) - both_reject,
        "halubench_agreement_subset": both_match,
    }
    scored = [
        model
        for model, rows in answers["halubench"].items()
        if rows is not None and model not in ("opus-5.5", "sol-6.1")
    ]
    for sample, kept in subsets.items():
        print(f"\n=== {sample} ===")
        assert list(analysis["samples"][sample]["models"]) == scored
        for model in scored:
            counts = recount([row for row in answers["halubench"][model] if row["id"] in kept])
            compare_with_analysis(sample, model, counts, analysis)
            report(sample, model, counts)


main()
