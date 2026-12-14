"""Make the saved model answers available to the analysis.

``make check`` must run without API keys, so the answers come from the published
Hugging Face dataset at a pinned commit, not from a fresh model run. Local answers
in ``data/`` (for example, straight after ``make run``) are used as they are.
"""

import zipfile

from src.config import DATA_DIR, HF_DATASET, RESULT_FILES, RESULTS_SHA, RESULTS_ZIP


def _have_local_answers():
    return any((DATA_DIR / file_name).exists() for file_name in RESULT_FILES.values())


def ensure_results():
    """Return the directory holding the answers, downloading them if needed."""
    if _have_local_answers():
        return DATA_DIR

    if not RESULTS_SHA:
        raise FileNotFoundError(
            f"No answers in {DATA_DIR} and no pinned Hugging Face commit. "
            "Set RESULTS_SHA in src/config.py to the published commit, or run "
            "`make run` with API keys to generate the answers. See README.md."
        )

    from huggingface_hub import hf_hub_download

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    archive = hf_hub_download(
        repo_id=HF_DATASET,
        repo_type="dataset",
        revision=RESULTS_SHA,
        filename=RESULTS_ZIP,
    )
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(DATA_DIR)
    return DATA_DIR
