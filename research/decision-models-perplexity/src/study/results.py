"""Make the saved model answers available to the analysis.

``make check`` rebuilds the committed ``analysis/*.json`` from the saved answers
in ``data/`` and byte-compares, so the numbers in the article are reproducible from
this package. The raw answers are not redistributed here: generate them locally with
``make run`` (which needs API keys), or drop the saved CSVs into ``data/`` yourself.
"""

from src.config import DATA_DIR, RESULT_FILES


def _have_local_answers():
    return any((DATA_DIR / file_name).exists() for file_name in RESULT_FILES.values())


def ensure_results():
    """Return the directory holding the saved model answers."""
    if _have_local_answers():
        return DATA_DIR
    raise FileNotFoundError(
        f"No answers found in {DATA_DIR}. Run `make run` with API keys to generate "
        "them, or copy the saved answer CSVs into that directory. See README.md."
    )
