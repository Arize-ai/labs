"""Builds the comparison tables in `analysis/` from the runs in `results/` and the labels in `data/`."""

import json
import pathlib
import zlib
from typing import Any

import numpy as np
import pandas as pd

from src import metrics, traces
from src.models import MODELS
from src.questions import BY_ID, QUESTIONS

ANALYSIS = pathlib.Path("analysis")
FRONTIER_RUN = "opus-5.5"
"""The run that a cascade escalates to, and that the claim compares raven-1 with."""
REFERENCE_RUN = "raven-1"
"""The run every other run is compared with in `pairwise.csv`."""
CLAIMED_SHARE = 0.9
"""LangChain's claim under test: raven-1 reaches 90% of Opus 5.5's accuracy."""
REPEAT_TAG = "repeat"
"""Runs named `<run>-repeat` rerun `<run>` to measure how often answers change. They stay out of comparisons."""
CASCADE_THRESHOLDS = [0.6, 0.7, 0.8, 0.9, 0.95, 0.99]
LENGTH_BUCKETS = [(0, 16_000, "<16k"), (16_000, 64_000, "16k-64k"), (64_000, 256_000, "64k-256k")]
LENGTH_BUCKETS += [(256_000, 1_000_000, "256k-1M"), (1_000_000, float("inf"), ">1M")]
LONG_TRACE_TOKENS = 64_000
"""Where the analysis plan splits short traces from long ones, to test whether raven-1's share grows with length."""
NUM_RESAMPLES = 1000
DIGITS = 4


def length_bucket(tokens: int) -> str:
    return next(name for low, high, name in LENGTH_BUCKETS if low <= tokens < high)


def base_model(run: str) -> str:
    """Returns the `MODELS` key a run name starts with, such as `d1.3-ultra` for `d1.3-ultra-truncated`."""
    return max((name for name in MODELS if run == name or run.startswith(f"{name}-")), key=len)


def _load_run(path: pathlib.Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns one row per (trajectory, question) answered or not, and one row per trajectory with its cost."""
    pairs, calls = [], []
    with open(path) as f:
        for line in f:
            row = json.loads(line)
            result = row["result"]
            usage = result.get("usage") or {}
            calls.append(
                {
                    "id": row["id"],
                    "trace_error": result.get("error"),
                    "answered": bool(result.get("answers")),
                    "input_tokens": usage.get("input_tokens"),
                    "output_tokens": usage.get("output_tokens"),
                    "cost_usd": result.get("cost_usd"),
                    "latency_s": result.get("latency_s"),
                    "truncated": (result.get("input") or {}).get("truncated", False),
                }
            )
            for question in QUESTIONS:
                answer = (result.get("answers") or {}).get(question.id) or {}
                pairs.append(
                    {
                        "id": row["id"],
                        "question": question.id,
                        "label": answer.get("label"),
                        "confidence": answer.get("confidence"),
                        "probabilities": answer.get("probabilities"),
                        "cited": {e["message"] for e in answer.get("evidence") or [] if e.get("message") is not None},
                        "error": answer.get("error") or result.get("error"),
                    }
                )
    return pd.DataFrame(pairs), pd.DataFrame(calls)


def load(data_dir: pathlib.Path, results_dir: pathlib.Path) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Returns every labelled (run, trajectory, question) with the run's answer, and each run's per-trajectory calls.

    A labelled pair that a run didn't answer, for any reason, has a `label` of None.
    """
    labels = pd.DataFrame(traces.load_labels(data_dir / "labels.jsonl"))
    labels["reference"] = labels.get("evidence", pd.Series([None] * len(labels))).map(lambda e: set(e or []))
    lengths = traces.load_trace_lengths(data_dir / "traces.jsonl")
    labels["approx_tokens"] = labels["id"].map(lengths)
    labels["length_bucket"] = labels["approx_tokens"].map(length_bucket)
    labels["scope"] = labels["question"].map(lambda q: BY_ID[q].scope)
    labels["type"] = labels["question"].map(lambda q: BY_ID[q].type)
    frames, calls = [], {}
    for path in sorted(results_dir.glob("*.jsonl")):
        pairs, run_calls = _load_run(path)
        merged = labels.merge(pairs, on=["id", "question"], how="left")
        merged["run"] = path.stem
        frames.append(merged)
        calls[path.stem] = run_calls
    frame = pd.concat(frames, ignore_index=True)
    frame["label"] = frame["label"].astype(object).where(frame["label"].notna(), None)
    frame["answered"] = frame["label"].notna()
    frame["correct"] = frame["label"] == frame["expected"]
    return frame, calls


def score(frame: pd.DataFrame) -> float:
    """Averages the per-question scores, as the raven-1 report does. Unanswered pairs count as wrong."""
    per_question = [
        metrics.question_score(BY_ID[question].type, group["expected"], group["label"])
        for question, group in frame.groupby("question")
    ]
    return float(np.mean(per_question)) if per_question else float("nan")


def chance_score(frame: pd.DataFrame) -> float:
    """The score of always giving each question's most common label: 0.5 on every yes/no question.

    A ratio of two scores overstates how close a weaker model is when both sit on this floor, so `skill_share` in
    `pairwise.csv` measures each score from it.
    """
    per_question = []
    for question, group in frame.groupby("question"):
        majority = sorted(group["expected"].mode())[0]
        per_question.append(metrics.question_score(BY_ID[question].type, group["expected"], [majority] * len(group)))
    return float(np.mean(per_question)) if per_question else float("nan")


def _calibration(frame: pd.DataFrame) -> dict[str, float]:
    answered = frame[frame["answered"]]
    brier = (
        np.mean(
            [
                metrics.brier_score(group["probabilities"].tolist(), group["expected"].tolist(), BY_ID[question].labels)
                for question, group in answered.groupby("question")
            ]
        )
        if len(answered)
        else float("nan")
    )
    aurocs = [
        metrics.macro_auroc(group["probabilities"].tolist(), group["expected"].tolist(), BY_ID[question].labels)
        for question, group in answered.groupby("question")
    ]
    aurocs = [value for value in aurocs if not np.isnan(value)]
    return {
        "auroc": float(np.mean(aurocs)) if aurocs else float("nan"),
        "ece": metrics.expected_calibration_error(
            answered["confidence"].to_numpy(dtype=float), answered["correct"].to_numpy(dtype=float)
        ),
        "brier": float(brier),
    }


def fold_of(trace_id: str) -> int:
    """Puts each trajectory in one of two cross-fitting folds, the same way every run."""
    return zlib.crc32(trace_id.encode()) % 2


def _refit_calibration_error(frame: pd.DataFrame) -> float:
    answered = frame[frame["answered"]]
    return metrics.refit_calibration_error(
        answered["confidence"].to_numpy(dtype=float),
        answered["correct"].to_numpy(dtype=float),
        answered["id"].map(fold_of).to_numpy(),
    )


def _common(frame: pd.DataFrame) -> pd.DataFrame:
    """Keeps the pairs that every run answered, for a head-to-head comparison."""
    answered_by_all = frame.groupby(["id", "question"])["answered"].transform("all")
    return frame[answered_by_all]


def is_repeat(run: str) -> bool:
    return run.endswith(f"-{REPEAT_TAG}")


def list_cost_per_1k(run: str, run_calls: pd.DataFrame, lengths: dict[str, int]) -> float:
    """Prices every answered call at list prices, from the tokens the provider reported or else the estimate.

    This prices a run on a free tier, such as raven-1 until 2027-01-01, as it would cost after it.
    """
    model = MODELS[base_model(run)]
    total = 0.0
    for call in run_calls[run_calls["answered"]].itertuples():
        input_tokens = call.input_tokens if call.input_tokens and call.input_tokens > 0 else lengths.get(call.id, 0)
        output_tokens = call.output_tokens if call.output_tokens and call.output_tokens > 0 else 0
        total += model.price.cost(input_tokens, output_tokens, model.requests_per_trace())
    return total / len(run_calls) * 1000 if len(run_calls) else float("nan")


def overall(frame: pd.DataFrame, calls: dict[str, pd.DataFrame]) -> pd.DataFrame:
    common = _common(frame[~frame["run"].map(is_repeat)])
    lengths = frame.drop_duplicates("id").set_index("id")["approx_tokens"].to_dict()
    rows = []
    for run, group in frame.groupby("run"):
        run_calls = calls[run]
        low, high = metrics.bootstrap_interval(group, score, num_resamples=NUM_RESAMPLES)
        common_group = common[common["run"] == run]
        rows.append(
            {
                "run": run,
                "model": MODELS[base_model(run)].model_id,
                "context_tokens": MODELS[base_model(run)].context_tokens,
                "traces": group["id"].nunique(),
                "coverage": group["answered"].mean(),
                "score": score(group),
                "score_low": low,
                "score_high": high,
                "score_answered": score(group[group["answered"]]),
                "score_common": score(common_group) if len(common_group) else float("nan"),
                **_calibration(group),
                "ece_refit": _refit_calibration_error(group),
                "truncated_traces": int(run_calls["truncated"].sum()),
                "cost_per_1k_traces": run_calls["cost_usd"].fillna(0).sum() / len(run_calls) * 1000,
                "list_cost_per_1k_traces": list_cost_per_1k(run, run_calls, lengths),
                "median_latency_s": run_calls["latency_s"].median(),
            }
        )
    return pd.DataFrame(rows)


def by_group(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    rows = []
    for (run, value), group in frame.groupby(["run", column]):
        rows.append(
            {
                "run": run,
                column: value,
                **({"scope": BY_ID[value].scope} if column == "question" else {}),
                "pairs": len(group),
                "coverage": group["answered"].mean(),
                "score": score(group),
                **_calibration(group),
            }
        )
    return pd.DataFrame(rows)


def _both_answered(frame: pd.DataFrame, run: str, versus: str) -> pd.DataFrame:
    """The two runs' rows for the (trajectory, question) pairs that both answered."""
    both = frame[frame["run"].isin([run, versus])]
    return both[both.groupby(["id", "question"])["answered"].transform("all")]


def _paired(frame: pd.DataFrame, run: str, versus: str) -> dict[str, Any]:
    """Compares two runs on the pairs both answered, resampling whole trajectories so the comparison is paired."""
    both = _both_answered(frame, run, versus)
    if both.empty:
        return {"run": run, "versus": versus, "pairs": 0}

    def scores(part: pd.DataFrame) -> tuple[float, float, float]:
        versus_part = part[part["run"] == versus]
        return score(part[part["run"] == run]), score(versus_part), chance_score(versus_part)

    run_score, versus_score, chance = scores(both)
    samples = metrics.bootstrap_samples(both, scores, num_resamples=NUM_RESAMPLES)
    differences = samples[:, 0] - samples[:, 1]
    with np.errstate(divide="ignore", invalid="ignore"):
        shares = samples[:, 0] / samples[:, 1]
        skill_shares = (samples[:, 0] - samples[:, 2]) / (samples[:, 1] - samples[:, 2])
    # A resample where the other run scores no better than chance has no skill share.
    shares[~np.isfinite(shares)] = np.nan
    skill_shares[~np.isfinite(skill_shares) | (samples[:, 1] <= samples[:, 2])] = np.nan
    share_low, share_high = np.nanquantile(shares, [0.025, 0.975])
    skill_low, skill_high = np.nanquantile(skill_shares, [0.025, 0.975])
    skill = (run_score - chance) / (versus_score - chance) if versus_score > chance else float("nan")
    row = {
        "run": run,
        "versus": versus,
        "pairs": len(both) // 2,
        "traces": both["id"].nunique(),
        "score": run_score,
        "versus_score": versus_score,
        "difference": run_score - versus_score,
        "difference_low": np.nanquantile(differences, 0.025),
        "difference_high": np.nanquantile(differences, 0.975),
        "share": run_score / versus_score if versus_score else float("nan"),
        "share_low": share_low,
        "share_high": share_high,
        "chance_score": chance,
        "skill_share": skill,
        "skill_share_low": skill_low,
        "skill_share_high": skill_high,
        "claim": "",
    }
    if versus == FRONTIER_RUN:
        # The claim holds if the whole interval clears the claimed share, fails if it all falls short.
        row["claim"] = (
            "holds" if share_low >= CLAIMED_SHARE else "fails" if share_high < CLAIMED_SHARE else "unresolved"
        )
    return row


def pairwise(frame: pd.DataFrame) -> pd.DataFrame:
    """Each run against raven-1, and each run against Opus 5.5, on the pairs both answered.

    `share` is the run's score as a share of the other's. Against Opus 5.5, `claim` says whether the 95% interval of
    that share is all above 0.9 (holds), all below (fails), or neither (unresolved).
    """
    runs = sorted(run for run in frame["run"].unique() if not is_repeat(run))
    pairs = [(REFERENCE_RUN, run) for run in runs if run != REFERENCE_RUN and REFERENCE_RUN in runs]
    pairs += [(run, FRONTIER_RUN) for run in runs if run not in (FRONTIER_RUN, REFERENCE_RUN) and FRONTIER_RUN in runs]
    columns = ["run", "versus", "pairs", "traces", "score", "versus_score", "difference", "difference_low"]
    columns += ["difference_high", "share", "share_low", "share_high", "chance_score", "skill_share"]
    columns += ["skill_share_low", "skill_share_high", "claim"]
    return pd.DataFrame([_paired(frame, run, versus) for run, versus in pairs], columns=columns)


def _against_frontier(frame: pd.DataFrame) -> list[str]:
    runs = sorted(run for run in frame["run"].unique() if not is_repeat(run))
    return [run for run in runs if run != FRONTIER_RUN] if FRONTIER_RUN in runs else []


def pairwise_by_length(frame: pd.DataFrame) -> pd.DataFrame:
    """Each run against Opus 5.5 within each length group, on the pairs both answered.

    Long traces differ from short ones in more than length, so these rows describe, and the position test is the
    controlled check. No row gets a verdict: the claim is tested once, on all traces, in `pairwise.csv`.
    """
    rows = []
    for run in _against_frontier(frame):
        for _, _, bucket in LENGTH_BUCKETS:
            row = _paired(frame[frame["length_bucket"] == bucket], run, FRONTIER_RUN)
            if row["pairs"]:
                rows.append({"length_bucket": bucket, **row})
    columns = ["run", "versus", "length_bucket", "pairs", "traces", "score", "versus_score", "difference"]
    columns += ["difference_low", "difference_high", "share", "share_low", "share_high", "skill_share"]
    columns += ["skill_share_low", "skill_share_high"]
    return pd.DataFrame(rows, columns=columns)


def length_trend(frame: pd.DataFrame) -> pd.DataFrame:
    """Whether each run's share of Opus 5.5's score is higher on long traces than on short ones.

    `gain` is the share on traces of at least `LONG_TRACE_TOKENS` minus the share on shorter ones, on the pairs both
    runs answered. The two groups hold different trajectories, so each is resampled on its own. `trend` is `grows`
    if the whole 95% interval of `gain` is above zero, `shrinks` if it is all below, and `unresolved` otherwise.
    """
    rows = []
    for run in _against_frontier(frame):
        both = _both_answered(frame, run, FRONTIER_RUN)
        groups = {"short": both[both["approx_tokens"] < LONG_TRACE_TOKENS]}
        groups["long"] = both[both["approx_tokens"] >= LONG_TRACE_TOKENS]
        row: dict[str, Any] = {"run": run, "versus": FRONTIER_RUN, "split_tokens": LONG_TRACE_TOKENS}
        for name, part in groups.items():
            row[f"{name}_traces"] = part["id"].nunique()
        if not all(len(part) for part in groups.values()):
            rows.append(row)
            continue

        def share(part: pd.DataFrame) -> float:
            versus_score = score(part[part["run"] == FRONTIER_RUN])
            return score(part[part["run"] == run]) / versus_score if versus_score else float("nan")

        samples = {
            name: metrics.bootstrap_samples(part, share, num_resamples=NUM_RESAMPLES, seed=seed)
            for seed, (name, part) in enumerate(groups.items())
        }
        gains = samples["long"] - samples["short"]
        gains[~np.isfinite(gains)] = np.nan
        gain_low, gain_high = np.nanquantile(gains, [0.025, 0.975])
        row.update(
            {
                "short_share": share(groups["short"]),
                "long_share": share(groups["long"]),
                "gain": share(groups["long"]) - share(groups["short"]),
                "gain_low": gain_low,
                "gain_high": gain_high,
                "trend": "grows" if gain_low > 0 else "shrinks" if gain_high < 0 else "unresolved",
            }
        )
        rows.append(row)
    columns = ["run", "versus", "split_tokens", "short_traces", "long_traces", "short_share", "long_share", "gain"]
    columns += ["gain_low", "gain_high", "trend"]
    return pd.DataFrame(rows, columns=columns)


def positive_labels(question_id: str) -> list[str]:
    """The labels scored one against the rest: "true" for a yes/no question, every label for a choice question."""
    question = BY_ID[question_id]
    return ["true"] if question.type == "noul" else question.labels


def classification(frame: pd.DataFrame) -> pd.DataFrame:
    """Accuracy, precision, recall, specificity, F1, MCC and average precision for each run, question and label.

    Each label is scored against the rest, on the pairs the run answered, with 95% Wilson intervals. Each trajectory
    gives one pair per question, so the pairs in one row are independent. `recall_all` also counts the labelled
    positives the run didn't answer as missed. Precision depends on how common the label is, so read it with
    `prevalence`: a stratified sample that oversamples events makes precision look better than in production.
    """
    rows = []
    for (run, question_id), group in frame[~frame["run"].map(is_repeat)].groupby(["run", "question"]):
        answered = group[group["answered"]]
        for positive in positive_labels(question_id):
            actual = (answered["expected"] == positive).to_numpy()
            predicted = (answered["label"] == positive).to_numpy()
            counts = metrics.binary_counts(actual, predicted)
            tp, fp, fn, tn = counts["tp"], counts["fp"], counts["fn"], counts["tn"]
            row: dict[str, Any] = {
                "run": run,
                "question": question_id,
                "scope": BY_ID[question_id].scope,
                "positive": positive,
                "pairs": len(group),
                "answered": len(answered),
                "prevalence": actual.mean() if len(answered) else float("nan"),
                **counts,
            }
            for name, hits, trials in (
                ("accuracy", tp + tn, len(answered)),
                ("precision", tp, tp + fp),
                ("recall", tp, tp + fn),
                ("specificity", tn, tn + fp),
            ):
                low, high = metrics.wilson_interval(hits, trials)
                row.update({name: hits / trials if trials else float("nan"), f"{name}_low": low, f"{name}_high": high})
            labelled_positives = int((group["expected"] == positive).sum())
            row["recall_all"] = tp / labelled_positives if labelled_positives else float("nan")
            row["f1"] = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else float("nan")
            row["mcc"] = metrics.matthews_correlation(tp, fp, fn, tn)
            stated = answered["probabilities"].map(lambda p: p.get(positive) if isinstance(p, dict) else None)
            row["average_precision"] = (
                metrics.average_precision(stated.to_numpy(dtype=float), actual)
                if len(answered) and stated.notna().all()
                else float("nan")
            )
            rows.append(row)
    return pd.DataFrame(rows)


def confusion(frame: pd.DataFrame) -> pd.DataFrame:
    """How often each run gave each label for each labelled answer, with `unanswered` for the pairs it skipped."""
    kept = frame[~frame["run"].map(is_repeat)].assign(predicted=lambda f: f["label"].fillna("unanswered"))
    table = kept.groupby(["run", "question", "expected", "predicted"]).size().rename("count").reset_index()
    return table.sort_values(["run", "question", "expected", "predicted"], ignore_index=True)


def repeatability(frame: pd.DataFrame) -> pd.DataFrame:
    """How often a rerun of the same setup gives the same label, on the pairs both runs answered."""
    rows = []
    for repeat in sorted(run for run in frame["run"].unique() if is_repeat(run)):
        original = repeat.removesuffix(f"-{REPEAT_TAG}")
        if original not in set(frame["run"]):
            continue
        keys = ["id", "question"]
        merged = frame[frame["run"] == original].merge(frame[frame["run"] == repeat], on=keys, suffixes=("", "_repeat"))
        merged = merged[merged["answered"] & merged["answered_repeat"]]
        rows.append(
            {
                "run": original,
                "pairs": len(merged),
                "traces": merged["id"].nunique(),
                "agreement": (merged["label"] == merged["label_repeat"]).mean() if len(merged) else float("nan"),
                "mean_confidence_change": (merged["confidence"] - merged["confidence_repeat"]).abs().mean()
                if len(merged)
                else float("nan"),
            }
        )
    return pd.DataFrame(rows, columns=["run", "pairs", "traces", "agreement", "mean_confidence_change"])


def calibration_bins(frame: pd.DataFrame) -> pd.DataFrame:
    tables = []
    for run, group in frame[frame["answered"]].groupby("run"):
        table = metrics.reliability_bins(
            group["confidence"].to_numpy(dtype=float), group["correct"].to_numpy(dtype=float)
        )
        table.insert(0, "run", run)
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def evidence(frame: pd.DataFrame) -> pd.DataFrame:
    """Compares cited messages with the labelled evidence, for runs whose model cites evidence."""
    with_reference = frame[frame["answered"] & frame["reference"].map(bool)]
    rows = []
    for run, group in with_reference.groupby("run"):
        if not MODELS[base_model(run)].returns_evidence:
            continue
        for subset, part in [("all", group), ("correct", group[group["correct"]])]:
            overlap = metrics.evidence_overlap(part["cited"].tolist(), part["reference"].tolist())
            rows.append({"run": run, "answers": subset, "n": len(part), **overlap})
    return pd.DataFrame(rows, columns=["run", "answers", "n", "precision", "recall", "uncited"])


def cascade(frame: pd.DataFrame, calls: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Simulates a confidence cascade: keep a decision model's answer at or above a threshold, else ask the frontier.

    The frontier model answers every question in one call, so a trajectory with any low-confidence answer costs one
    frontier call. Only the low-confidence answers are replaced.
    """
    if FRONTIER_RUN not in calls:
        return pd.DataFrame()
    frontier = frame[frame["run"] == FRONTIER_RUN].set_index(["id", "question"])
    frontier_cost = calls[FRONTIER_RUN].set_index("id")["cost_usd"].fillna(0)
    rows = []
    for run, group in frame.groupby("run"):
        if MODELS[base_model(run)].kind != "decision" or is_repeat(run):
            continue
        group = group.set_index(["id", "question"])
        own_cost = calls[run]["cost_usd"].fillna(0).sum()
        for threshold in CASCADE_THRESHOLDS:
            escalate = ~group["answered"] | (group["confidence"].fillna(0) < threshold)
            combined = group.copy()
            combined.loc[escalate, "label"] = frontier.loc[escalate[escalate].index, "label"]
            escalated_traces = escalate[escalate].index.get_level_values("id").unique()
            cost = own_cost + frontier_cost.reindex(escalated_traces).fillna(0).sum()
            rows.append(
                {
                    "run": run,
                    "threshold": threshold,
                    "escalated_pairs": escalate.mean(),
                    "escalated_traces": len(escalated_traces) / group.index.get_level_values("id").nunique(),
                    "score": score(combined.reset_index()),
                    "cost_per_1k_traces": cost / len(calls[run]) * 1000,
                }
            )
    return pd.DataFrame(rows)


def _markdown(table: pd.DataFrame) -> str:
    def cell(value: Any) -> str:
        return f"{value:.{DIGITS}f}" if isinstance(value, float) else str(value)

    header = "| " + " | ".join(table.columns) + " |\n| " + " | ".join("---" for _ in table.columns) + " |\n"
    return header + "".join("| " + " | ".join(cell(v) for v in row) + " |\n" for row in table.itertuples(index=False))


def report(tables: dict[str, pd.DataFrame]) -> str:
    scope = tables["by_scope"].pivot(index="run", columns="scope", values="score").reset_index()
    length = tables["by_length"].pivot(index="run", columns="length_bucket", values="score")
    length = length[[name for _, _, name in LENGTH_BUCKETS if name in length.columns]].reset_index()
    columns = ["run", "coverage", "score", "score_low", "score_high", "score_common", "auroc", "ece", "ece_refit"]
    columns += ["brier"]
    sections = [
        "# Comparison\n\nScores are on a 0 to 1 scale. `score` counts unanswered pairs as wrong. `score_common` "
        "uses only the pairs every run answered. `auroc` ranks the answered pairs by their stated probabilities, and "
        "`ece_refit` is the calibration error after a cross-fitted rescaling. See docs/method.md.\n",
        "## Overall\n\n" + _markdown(tables["overall"][columns + ["cost_per_1k_traces", "list_cost_per_1k_traces"]]),
        "## Score by question scope\n\n" + _markdown(scope),
        "## Score by trajectory length (approximate tokens)\n\n" + _markdown(length),
    ]
    if len(tables["classification"]):
        columns = ["run", "question", "positive", "answered", "prevalence", "precision", "recall", "specificity", "f1"]
        columns += ["mcc", "average_precision"]
        sections.append(
            "## Precision and recall\n\nEach label scored against the rest, on the answered pairs. Read precision "
            "with `prevalence`, and `average_precision` against it: both scale with how common the label is. "
            "`classification.csv` has the counts and 95% intervals, and `confusion.csv` every label given.\n\n"
            + _markdown(tables["classification"][columns])
        )
    if len(tables["pairwise"]):
        sections.append(
            f"## Paired comparisons\n\nOn the pairs both runs answered. `share` is `score` as a share of `versus_score`. "
            f"Against {FRONTIER_RUN}, `claim` tests a share of {CLAIMED_SHARE}: `holds` if the whole 95% interval is "
            "above it, `fails` if it is all below, `unresolved` otherwise. `skill_share` measures both scores from "
            "`chance_score`, the score of always giving the most common label, so it says how much of the other run's "
            "skill above chance this run has.\n\n" + _markdown(tables["pairwise"])
        )
    if len(tables["length_trend"]):
        sections.append(
            f"## Share of {FRONTIER_RUN} by length\n\n`gain` is the share on traces of at least "
            f"{LONG_TRACE_TOKENS:,} approximate tokens minus the share on shorter ones: `grows` if its whole 95% "
            "interval is above zero, `shrinks` if it is all below. Long traces differ from short ones in more than "
            "length, so the position test is the controlled check.\n\n"
            + _markdown(tables["length_trend"])
            + "\n"
            + _markdown(tables["pairwise_by_length"])
        )
    if len(tables["repeatability"]):
        sections.append("## Repeatability\n\n" + _markdown(tables["repeatability"]))
    if len(tables["evidence"]):
        sections.append("## Evidence against labelled messages\n\n" + _markdown(tables["evidence"]))
    if len(tables["cascade"]):
        sections.append(f"## Cascade to {FRONTIER_RUN}\n\n" + _markdown(tables["cascade"]))
    return "\n".join(sections)


def main(
    data_dir: pathlib.Path = traces.DATA,
    results_dir: pathlib.Path = pathlib.Path("results"),
    output_dir: pathlib.Path = ANALYSIS,
) -> None:
    frame, calls = load(data_dir, results_dir)
    tables = {
        "overall": overall(frame, calls),
        "by_question": by_group(frame, "question"),
        "by_scope": by_group(frame, "scope"),
        "by_length": by_group(frame, "length_bucket"),
        "calibration_bins": calibration_bins(frame),
        "evidence": evidence(frame),
        "cascade": cascade(frame, calls),
        "classification": classification(frame),
        "confusion": confusion(frame),
        "pairwise": pairwise(frame),
        "pairwise_by_length": pairwise_by_length(frame),
        "length_trend": length_trend(frame),
        "repeatability": repeatability(frame),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.round(DIGITS).to_csv(output_dir / f"{name}.csv", index=False, lineterminator="\n")
    (output_dir / "report.md").write_text(report({name: table.round(DIGITS) for name, table in tables.items()}))
    print(f"Wrote {len(tables)} tables and report.md to {output_dir}/.")
