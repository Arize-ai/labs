"""Compare December 2026 decision model releases with the published runs."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from src import datasets, runs
from src.study import reliability
from src.study.design import CONFIDENT, _round_floats

OUTPUT = Path("refresh-2026-12-23")
FRESH = Path("data") / OUTPUT / "results"
MODELS = {"jev": "jev-1.16.0", "gemini": "gemini-decision-2"}
SAMPLES = {
    "ProofWriter": ["proofwriter"],
    "JudgeBench": ["judgebench"],
    "HaluBench": ["halubench", "halubench-extra"],
    "HaluBench, disputed excluded": ["halubench", "halubench-extra"],
}
NUM_DRAWS = 10_000
SEED = 20261223


def load(root: Path, sample: list[str], model: str, keep: set[str] | None = None) -> pd.DataFrame:
    for dataset in sample:
        path = runs.path_of(dataset, model, root=root)
        rows = datasets._read_jsonl(path)
        ids = [row["id"] for row in rows]
        expected_ids = {row["id"] for row in datasets.load_labels(dataset)}
        if len(ids) != len(expected_ids) or set(ids) != expected_ids:
            raise ValueError(f"{path} does not contain exactly the benchmark IDs")
        if root == FRESH and {row["result"]["model_id"] for row in rows} != {MODELS[model]}:
            raise ValueError(f"{path} has unexpected model IDs")
    frame = reliability.load_answers(sample, model, root=root)
    if frame is None:
        raise ValueError(f"Missing results for {model} in {root}")
    if keep is not None:
        frame = frame[frame["id"].isin(keep)]
    frame = frame.set_index("id")
    return frame.sort_index() if root == FRESH else frame


def cluster_totals(frame):
    answered = frame["error"].isna()
    confidence = frame["confidence"].fillna(0).to_numpy()
    confident = answered & (confidence >= CONFIDENT)
    correct = frame["correct"] & answered
    bins = np.clip((confidence * 10).astype(int), 0, 9)
    gap = (confidence - correct.to_numpy()) * answered.to_numpy()
    gaps_by_bin = np.eye(10)[bins] * gap[:, None]
    columns = np.column_stack([answered, correct, confident, confident & ~correct, gaps_by_bin])
    return pd.DataFrame(columns, index=frame["cluster"]).groupby(level=0, sort=True).sum()


def metrics_from_totals(totals):
    answered, correct, confident, wrong = totals[:, :4].T
    risk = np.divide(wrong, confident, out=np.full_like(wrong, np.nan), where=confident > 0)
    return np.column_stack([correct / answered, confident / answered, risk, np.abs(totals[:, 4:]).sum(1) / answered])


def paired_deltas(before, after):
    before, after = before.sort_index(), after.sort_index()
    if not before.index.equals(after.index) or not before["cluster"].equals(after["cluster"]):
        raise ValueError("Before and after rows need matching items and clusters")
    old, new = (cluster_totals(frame).to_numpy() for frame in (before, after))
    rng = np.random.default_rng(SEED)
    deltas = []
    for _ in range(NUM_DRAWS // 200):
        indices = rng.integers(0, len(old), size=(200, len(old)))
        deltas.append(metrics_from_totals(new[indices].sum(1)) - metrics_from_totals(old[indices].sum(1)))
    interval = np.nanquantile(np.vstack(deltas), [0.025, 0.975], axis=0).T
    point = (metrics_from_totals(new.sum(0, keepdims=True)) - metrics_from_totals(old.sum(0, keepdims=True)))[0]
    return {
        name: {"delta": value, "ci95": bounds.tolist()}
        for name, value, bounds in zip(("accuracy", "coverage", "error_rate", "calibration_error"), point, interval)
    }


def diagnostics(frame, sample):
    answered = frame[frame["error"].isna()].copy()
    confident_wrong = answered[~answered["correct"] & (answered["confidence"] >= CONFIDENT)]
    if sample == "ProofWriter":
        return {
            "by_depth": answered.groupby("depth")[["correct", "confidence"]].mean().to_dict(orient="index"),
            "confident_wrong_labels": confident_wrong["label"].value_counts().to_dict(),
        }
    if sample == "JudgeBench":
        correct = answered.pivot(index="pair_id", columns="order", values="correct").dropna()
        return {
            "first_response_share": (answered["label"] == "A").mean(),
            "pairs_flipping_with_order": int((correct["orig"] != correct["swap"]).sum()),
            "complete_pairs": len(correct),
            "confident_wrong_first": int((confident_wrong["label"] == "A").sum()),
        }
    finance_fail = answered[(answered["source"] == "FinanceBench") & (answered["expected"] == "FAIL")]
    return {
        "confident_wrong_sources": confident_wrong["source"].value_counts().to_dict(),
        "financebench_fail": {"n": len(finance_fail), "correct": int(finance_fail["correct"].sum())},
    }


def summarize(frame, model, sample):
    return {**reliability.summarize(frame, model), "diagnostics": diagnostics(frame, sample)}


def main():
    baseline = runs.RESULTS
    _, subsets = reliability.halubench_label_subsets()
    summary = {}
    for sample, names in SAMPLES.items():
        filtered = sample.endswith("disputed excluded")
        keep = subsets["halubench_excluding_disputed_labels"] if filtered else None
        summary[sample] = {}
        for model in (*MODELS, "luna", "opus-5.5", "sol-6.1"):
            if filtered and model in reliability.FRONTIER_MODELS:
                continue
            before = load(baseline, names, model, keep)
            result = {"before": summarize(before, model, sample)}
            if model in MODELS:
                after = load(FRESH, names, model, keep)
                result.update(after=summarize(after, model, sample), paired=paired_deltas(before, after))
            summary[sample][model] = result
    comparisons = {
        "JudgeBench: Gemini Decision 2 minus Jev 1.16": ("JudgeBench", "jev", FRESH),
        "HaluBench: Gemini Decision 2 minus Sol 6.1": ("HaluBench", "sol-6.1", baseline),
        "HaluBench: Gemini Decision 2 minus Opus 5.5": ("HaluBench", "opus-5.5", baseline),
    }
    cross_model = {
        label: paired_deltas(load(root, SAMPLES[sample], model), load(FRESH, SAMPLES[sample], "gemini"))["accuracy"]
        for label, (sample, model, root) in comparisons.items()
    }
    (OUTPUT / "metrics.json").write_text(json.dumps(_round_floats(summary), indent=2, allow_nan=False) + "\n")
    (OUTPUT / "accuracy-comparisons.json").write_text(json.dumps(_round_floats(cross_model), indent=2) + "\n")


if __name__ == "__main__":
    main()
