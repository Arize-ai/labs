"""Rebuild ``analysis/`` from the saved model answers.

``compute_all`` is a pure function from the answers table to the full set of analysis
objects, so ``analyze`` (which writes them) and the check (which recomputes and
compares) share one source of truth. Every number in the article comes from here.
"""

import numpy as np
import pandas as pd

from src.config import (
    CONFIDENCE_EDGES,
    CONFIDENCE_NAMES,
    CONFIDENT,
    DATA_DIR,
    EXCLUDED_TASKS,
    FLOOR,
    FLOORS,
    MODELS,
    OPTION_EDGES,
    OPTION_NAMES,
    REFUSED,
    RESULT_FILES,
)
from src.stats import perplexity, remaining_uncertainty, wilson_interval

NUMERIC = ["p_gold", "correct", "confidence", "n_options"]


def load_results(data_dir=DATA_DIR):
    """Concatenate the saved answers, drop the excluded task, coerce the numbers."""
    frames = []
    for dataset, file_name in RESULT_FILES.items():
        path = data_dir / file_name
        if not path.exists():
            continue
        frame = pd.read_csv(path)
        if "dataset" not in frame.columns:
            frame["dataset"] = dataset
        frames.append(frame)
    if not frames:
        raise FileNotFoundError(f"No results files in {data_dir}. See README.md.")
    results = pd.concat(frames, ignore_index=True)
    results = results[~results["task_id"].isin(EXCLUDED_TASKS)]
    for column in NUMERIC:
        results[column] = pd.to_numeric(results[column], errors="coerce")
    return results


def _datasets(results):
    return [dataset for dataset in RESULT_FILES if (results["dataset"] == dataset).any()]


def _good_models(sub):
    # Models that actually answered this dataset, in display order. A model whose run
    # failed everywhere (e.g. Jev on JevBench before its credits were topped up) is left out.
    return [m for m in MODELS if sub[sub["model"] == m]["p_gold"].notna().any()]


def _fair(results, dataset):
    """Rows of one dataset that every answering model got through, one row per question."""
    sub = results[results["dataset"] == dataset]
    models = _good_models(sub)
    wide = sub[sub["model"].isin(models)].pivot_table(index="row_id", columns="model", values="p_gold")
    kept = set(wide.dropna().index)
    fair = sub[sub["row_id"].isin(kept) & sub["model"].isin(models)].copy()
    n_options = fair.drop_duplicates("row_id").set_index("row_id")["n_options"]
    return fair, models, n_options


def _by_model(fair, models):
    return {model: fair[fair["model"] == model].set_index("row_id") for model in models}


def _overall(results, datasets):
    out = {}
    for dataset in datasets:
        fair, models, n_options = _fair(results, dataset)
        by_model = _by_model(fair, models)
        perplexities = {m: round(perplexity(g["p_gold"], FLOOR), 3) for m, g in by_model.items()}
        out[dataset] = {
            "questions": int(len(n_options)),
            "n_options": {"min": int(n_options.min()), "max": int(n_options.max())},
            "blind_guess": round(perplexity(1.0 / n_options.to_numpy()), 3),
            "perplexity": perplexities,
            "models": models,
        }
    return out


def _comparison(results, datasets):
    out = {}
    for dataset in datasets:
        fair, models, _ = _fair(results, dataset)
        rows = {}
        for model, g in _by_model(fair, models).items():
            confident_wrong = (g["confidence"] >= CONFIDENT) & (g["correct"] == 0)
            rows[model] = {
                "accuracy": round(g["correct"].mean() * 100, 1),
                "confident_and_wrong": round(confident_wrong.mean() * 100, 1),
                "perplexity": round(perplexity(g["p_gold"], FLOOR), 3),
            }
        out[dataset] = rows
    return out


def _remaining_uncertainty(results, datasets):
    out = {}
    for dataset in datasets:
        fair, models, n_options = _fair(results, dataset)
        rows = {}
        for model, g in _by_model(fair, models).items():
            values = remaining_uncertainty(g["p_gold"], n_options.loc[g.index], FLOOR)
            rows[model] = round(float(np.mean(values)), 3)
        out[dataset] = rows
    return out


def _by_options(results):
    fair, models, n_options = _fair(results, "DecisionBench")
    fair = fair.assign(bucket=pd.cut(fair["n_options"], bins=OPTION_EDGES, labels=OPTION_NAMES))
    buckets = []
    for name in OPTION_NAMES:
        chunk = fair[fair["bucket"] == name]
        ids = chunk.drop_duplicates("row_id")
        row = {
            "options": name,
            "questions": int(len(ids)),
            "blind_guess": round(perplexity(1.0 / ids["n_options"].to_numpy()), 3),
            "perplexity": {},
            "remaining_uncertainty": {},
        }
        for model in models:
            g = chunk[chunk["model"] == model]
            row["perplexity"][model] = round(perplexity(g["p_gold"], FLOOR), 3)
            ru = remaining_uncertainty(g["p_gold"], g["n_options"], FLOOR)
            row["remaining_uncertainty"][model] = round(float(np.mean(ru)), 3)
        buckets.append(row)
    return {"models": models, "buckets": buckets}


def _reliability(results, datasets):
    out = {}
    for dataset in datasets:
        fair, models, _ = _fair(results, dataset)
        rows = {}
        for model, g in _by_model(fair, models).items():
            bands = []
            for name, lo, hi in zip(CONFIDENCE_NAMES, CONFIDENCE_EDGES[:-1], CONFIDENCE_EDGES[1:]):
                band = g[(g["confidence"] >= lo) & (g["confidence"] < hi)]
                if len(band):
                    ci_lo, ci_hi = wilson_interval(int(band["correct"].sum()), len(band))
                bands.append(
                    {
                        "band": name,
                        "n": int(len(band)),
                        "accuracy": round(band["correct"].mean() * 100, 1) if len(band) else None,
                        "mean_confidence": round(band["confidence"].mean() * 100, 1) if len(band) else None,
                        "ci95": [round(ci_lo * 100, 1), round(ci_hi * 100, 1)] if len(band) else None,
                    }
                )
            confident = g[g["confidence"] >= 0.95]
            rows[model] = {
                "bands": bands,
                "at_least_95": {
                    "share": round(len(confident) / len(g) * 100, 1),
                    "accuracy": round(confident["correct"].mean() * 100, 1) if len(confident) else None,
                },
            }
        out[dataset] = rows
    return out


def _by_source(results):
    if (results["dataset"] == "HaluBench").sum() == 0:
        return {}
    fair, models, _ = _fair(results, "HaluBench")
    fair = fair.assign(source=fair["task_id"].str.split("/").str[-1])
    sources = sorted(fair["source"].unique())
    per_source = []
    for source in sources:
        chunk = fair[fair["source"] == source]
        row = {"source": source, "questions": int(chunk["row_id"].nunique()), "models": {}}
        for model in models:
            g = chunk[chunk["model"] == model]
            confident_wrong = (g["confidence"] >= CONFIDENT) & (g["correct"] == 0)
            row["models"][model] = {
                "accuracy": round(g["correct"].mean() * 100, 1),
                "perplexity": round(perplexity(g["p_gold"], FLOOR), 3),
                "confident_and_wrong": round(confident_wrong.mean() * 100, 1),
            }
        per_source.append(row)
    without_halueval = fair[fair["source"] != "halueval"]
    excluded = {
        model: {
            "accuracy": round(without_halueval[without_halueval["model"] == model]["correct"].mean() * 100, 1),
            "perplexity": round(perplexity(without_halueval[without_halueval["model"] == model]["p_gold"], FLOOR), 3),
        }
        for model in models
    }
    return {"models": models, "sources": per_source, "excluding_halueval": excluded}


def _floor_sensitivity(results):
    fair, models, _ = _fair(results, "DecisionBench")
    by_model = _by_model(fair, models)
    return {
        "floors": FLOORS,
        "perplexity": {
            model: [round(perplexity(g["p_gold"], floor), 3) for floor in FLOORS] for model, g in by_model.items()
        },
        "zeros_returned": {model: int((g["p_gold"] == 0).sum()) for model, g in by_model.items()},
    }


def _coverage(results, datasets):
    """Per dataset and model: how many questions each model answered, refused, or errored.

    The base is the questions in each dataset after the mislabelled task is dropped, so
    answered + refused + errored sums to the question count, and the questions all models
    answered are what the rest of the study scores.
    """
    out = {}
    for dataset in datasets:
        sub = results[results["dataset"] == dataset]
        error = sub["error"].fillna("") if "error" in sub.columns else pd.Series("", index=sub.index)
        rows = {}
        for model in [m for m in MODELS if (sub["model"] == m).any()]:
            err = error[sub["model"] == model]
            rows[model] = {
                "answered": int((err == "").sum()),
                "refused": int((err == REFUSED).sum()),
                "errored": int(((err != "") & (err != REFUSED)).sum()),
            }
        out[dataset] = {"questions": int(sub["row_id"].nunique()), "models": rows}
    return out


def compute_all(results):
    datasets = _datasets(results)
    return {
        "overall": _overall(results, datasets),
        "coverage": _coverage(results, datasets),
        "comparison": _comparison(results, datasets),
        "remaining_uncertainty": _remaining_uncertainty(results, datasets),
        "by_options": _by_options(results),
        "reliability": _reliability(results, datasets),
        "by_source": _by_source(results),
        "floor_sensitivity": _floor_sensitivity(results),
    }
