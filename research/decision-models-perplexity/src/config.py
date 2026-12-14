"""Shared constants and paths for the study.

Importable from both the reusable modules and the study scripts, so it must not
import either of them.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ANALYSIS_DIR = ROOT / "analysis"
FIGURES_DIR = ROOT / "figures"

# Floor for probabilities, so that ln(0) never happens. A probability of 0 is
# scored like a blind pick among 100 options: heavy, but finite.
FLOOR = 1e-2

# Floors the sensitivity analysis reports, to show the ranking is floor-stable.
FLOORS = [1e-2, 1e-3, 1e-4]

# The decision models under test, in a fixed display order.
MODELS = ["gemini-decision-1", "jev-1.14.0", "gpt-6-luna"]

# One file of saved answers per dataset. Answers live on Hugging Face, not in git.
RESULT_FILES = {
    "DecisionBench": "results.csv",
    "HaluBench": "results_halubench.csv",
    "JevBench": "results_jevbench.csv",
}

# One DecisionBench task whose labels do not match its texts (see docs/method.md).
EXCLUDED_TASKS = ["online_safety/guardrails_moderation/ordinal_scoring/toxicity_severity"]

# Buckets for reading DecisionBench by the number of options a question had.
OPTION_EDGES = [1, 2, 5, 20, 100, 255]
OPTION_NAMES = ["2", "3 to 5", "6 to 20", "21 to 100", "101 to 255"]

# Confidence bands for the reliability curve, by the probability on the chosen option.
CONFIDENCE_EDGES = [0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.0001]
CONFIDENCE_NAMES = ["50-60", "60-70", "70-80", "80-90", "90-95", "95-99", "99-100"]

# An answer is "confident" at this probability or above.
CONFIDENT = 0.9

# Published model answers on Hugging Face. `make check` downloads these so it runs
# without API keys. Fill RESULTS_SHA with the full commit after publishing the dataset.
HF_DATASET = "arize-ai/labs-decision-models-perplexity"
RESULTS_SHA = ""  # TODO: pin to the published commit SHA (see README.md).
RESULTS_ZIP = "decision-models-perplexity-results.zip"
