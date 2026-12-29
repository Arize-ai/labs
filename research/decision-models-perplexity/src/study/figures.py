"""Quick PNG previews of the analysis, written to ``figures/`` (git-ignored).

These are for local review only. The figures in the article are built as website
components that import the JSON in ``analysis/`` directly, so they can never drift
from the numbers. See the post's figure briefs.
"""

import json

from src.config import ANALYSIS_DIR, FIGURES_DIR, MODELS


def _load(name):
    with open(ANALYSIS_DIR / f"{name}.json") as handle:
        return json.load(handle)


def figures():
    import matplotlib.pyplot as plt

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    comparison = _load("comparison")
    colors = {"gemini-decision-1": "#4C78A8", "jev-1.14.0": "#F58518", "gpt-6-luna": "#54A24B"}

    # A preview of Figure 5: accuracy (nearly equal) next to confident-and-wrong (not).
    for dataset, rows in comparison.items():
        models = [m for m in MODELS if m in rows]
        fig, (left, right) = plt.subplots(1, 2, figsize=(9, 3.2))
        left.bar(models, [rows[m]["accuracy"] for m in models], color=[colors[m] for m in models])
        left.set_ylim(0, 100)
        left.set_title(f"{dataset}: accuracy (%)")
        right.bar(models, [rows[m]["confident_and_wrong"] for m in models], color=[colors[m] for m in models])
        right.set_title("confident and wrong (%)")
        for axis in (left, right):
            axis.set_xticklabels(models, rotation=20, ha="right")
        fig.tight_layout()
        fig.savefig(FIGURES_DIR / f"comparison_{dataset.lower()}.png", dpi=120)
        plt.close(fig)

    print(f"Wrote previews to {FIGURES_DIR}")
