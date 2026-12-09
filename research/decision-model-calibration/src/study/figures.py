"""Draws the study charts. Generate the analysis tables with `make analyze` first."""

import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from src import runs  # noqa: E402
from src.study.design import ANALYSIS, CONFIDENT  # noqa: E402

SURFACE, INK, MUTED, GRID = "#f4f7f9", "#0b0b0b", "#52514e", "#d9dee2"
# Validated with the dataviz palette checker against a light surface.
COLORS = {"Jev": "#00769E", "Luna": "#D9480F", "Gemini": "#6250D6"}
DECISION_MODELS = {"Jev": "jev", "Luna": "luna", "Gemini": "gemini"}
CALLOUT_BIN = 0.95
MIN_BIN_SIZE = 15

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15, "axes.edgecolor": GRID})


def load_panels() -> dict[str, dict[str, pd.DataFrame]]:
    """Returns each decision model's reliability bins from `reliability.json`, without the bins under 15 answers."""
    samples = json.loads((ANALYSIS / "reliability.json").read_text())["samples"]
    panels: dict[str, dict[str, pd.DataFrame]] = {}
    for title, sample in (
        ("ProofWriter\n(multi-step logic)", "proofwriter"),
        ("JudgeBench\n(pick the correct answer)", "judgebench"),
        ("HaluBench faithfulness\n(2,580 items, benchmark labels)", "halubench"),
    ):
        panels[title] = {}
        for name, model in DECISION_MODELS.items():
            bins = pd.DataFrame(samples[sample]["models"][model]["bins"]).set_index("low")
            panels[title][name] = bins[bins["n"] >= MIN_BIN_SIZE]
    return panels


def draw_calibration(output_dir: pathlib.Path) -> None:
    panels = load_panels()
    figure, axes = plt.subplots(1, 3, figsize=(16, 7.2), sharey=True, facecolor=SURFACE)
    for axis, (title, series) in zip(axes, panels.items()):
        axis.set_facecolor(SURFACE)
        axis.plot([0.3, 1.0], [0.3, 1.0], color=MUTED, linewidth=1.5, linestyle=(0, (4, 4)), zorder=1)
        for name, table in series.items():
            low, high = zip(*table["accuracy_ci95_wilson"])
            axis.vlines(table["mean_confidence"], low, high, color=COLORS[name], linewidth=1.5, alpha=0.45, zorder=2)
            axis.plot(
                table["mean_confidence"],
                table["accuracy"],
                color=COLORS[name],
                linewidth=2,
                marker="o",
                markersize=9,
                zorder=3,
                markeredgecolor=SURFACE,
                markeredgewidth=2,
                label=name,
            )
        callouts = []
        for name, table in series.items():
            if CALLOUT_BIN in table.index:
                band = table.loc[CALLOUT_BIN]
                callouts.append((band["accuracy"], name, int(band["n"])))
        axis.text(0.08, -0.27, "95% to under 99% confidence", transform=axis.transAxes, fontsize=13, color=MUTED)
        for row, (accuracy, name, num_answers) in enumerate(sorted(callouts, reverse=True)):
            y = -0.38 - 0.09 * row
            axis.text(
                0.92,
                y,
                f"{accuracy:.0%} (n={num_answers})",
                transform=axis.transAxes,
                ha="right",
                fontsize=14,
                fontweight="bold",
                color=INK,
            )
            axis.text(0.15, y, name, transform=axis.transAxes, fontsize=14, color=INK)
            axis.plot(
                [0.10],
                [y + 0.015],
                marker="o",
                markersize=8,
                color=COLORS[name],
                transform=axis.transAxes,
                clip_on=False,
            )
        axis.set_title(title, loc="left", fontsize=17, color=INK, pad=14)
        axis.set_xlabel("Mean confidence", color=MUTED, labelpad=8)
        axis.set_xlim(0.38, 1.02)
        axis.set_xticks([0.4, 0.6, 0.8, 1.0], ["40%", "60%", "80%", "100%"], color=MUTED)
        axis.set_ylim(0.24, 1.06)
        axis.set_yticks([0.5, 0.75, 1.0], ["50%", "75%", "100%"], color=MUTED)
        axis.grid(axis="y", color=GRID, linewidth=1)
        axis.tick_params(length=0)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(
        handles, labels, loc="upper right", bbox_to_anchor=(0.985, 0.985), ncol=len(labels), frameon=False, fontsize=16
    )
    axes[0].set_ylabel("Accuracy", color=MUTED)
    figure.suptitle(
        "Decision model calibration",
        x=0.045,
        y=0.975,
        ha="left",
        fontsize=25,
        fontweight="bold",
        color=INK,
    )
    figure.text(
        0.045,
        0.895,
        "Accuracy in each confidence bin with at least 15 answers. Bars are 95% intervals. Dashes mark calibration.",
        fontsize=15,
        color=MUTED,
    )
    figure.subplots_adjust(left=0.07, right=0.975, top=0.76, bottom=0.31, wspace=0.16)
    figure.savefig(output_dir / "calibration.png", dpi=120, facecolor=SURFACE)
    plt.close(figure)


def draw_reasoning_steps(output_dir: pathlib.Path) -> None:
    frame = pd.read_csv(ANALYSIS / "proofwriter_all_runs.csv")
    frame = frame[frame["confidence"] >= CONFIDENT]
    groups = {"0 or 1 reasoning steps": [0, 1], "2 to 5 reasoning steps": [2, 3, 4, 5]}
    figure, axis = plt.subplots(figsize=(12, 6.75), facecolor=SURFACE)
    axis.set_facecolor(SURFACE)
    width = 0.24
    for model_index, (name, model) in enumerate(DECISION_MODELS.items()):
        for group_index, depths in enumerate(groups.values()):
            subset = frame[(frame["model"] == model) & frame["depth"].isin(depths)]
            num_wrong, num_total = int((~subset["correct"]).sum()), len(subset)
            x = group_index + (model_index - 1) * (width + 0.03)
            axis.bar(
                x, num_wrong / num_total, width=width, color=COLORS[name], label=name if group_index == 0 else None
            )
            axis.annotate(
                f"{num_wrong} of {num_total}",
                (x, num_wrong / num_total),
                textcoords="offset points",
                xytext=(0, 8),
                ha="center",
                fontsize=17,
                fontweight="bold",
                color=INK,
            )
    axis.set_xticks(range(len(groups)), list(groups), fontsize=16, color=INK)
    axis.set_ylim(0, 0.5)
    axis.set_yticks([0, 0.2, 0.4], ["0%", "20%", "40%"], color=MUTED)
    axis.grid(axis="y", color=GRID, linewidth=1)
    axis.set_axisbelow(True)
    axis.tick_params(length=0)
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.legend(loc="upper left", frameon=False, fontsize=16)
    figure.suptitle(
        "Wrong answers at 95% confidence or higher",
        x=0.06,
        y=0.965,
        ha="left",
        fontsize=24,
        fontweight="bold",
        color=INK,
    )
    figure.text(
        0.06,
        0.875,
        "Logic questions with labels from a theorem prover, split by how many steps the proof needs.",
        fontsize=14.5,
        color=MUTED,
    )
    figure.subplots_adjust(left=0.08, right=0.97, top=0.8, bottom=0.1)
    figure.savefig(output_dir / "reasoning-steps.png", dpi=120, facecolor=SURFACE)
    plt.close(figure)


def draw_luna_three_ways(output_dir: pathlib.Path) -> None:
    modes = {
        "Decisions API": ("luna", "#E8875A"),
        "Text model, no reasoning": ("luna-llm-none", "#D9480F"),
        "Text model, high reasoning": ("luna-llm", "#7A2A0A"),
    }
    tasks = {
        "Faithfulness\ncheck": "halubench",
        "Pick the\ncorrect answer": "judgebench",
        "Multi-step\nlogic": "proofwriter",
    }
    panels = {
        "Accuracy": lambda run: float(run["correct"].mean()),
        "Wrong among answers at 95% confidence or higher": lambda run: float(
            (~run.loc[run["confidence"] >= CONFIDENT, "correct"]).mean()
        ),
    }
    figure, axes = plt.subplots(1, 2, figsize=(16, 7.2), facecolor=SURFACE)
    width = 0.25
    for axis, (title, statistic) in zip(axes, panels.items()):
        axis.set_facecolor(SURFACE)
        for task_index, dataset in enumerate(tasks.values()):
            for mode_index, (name, (model, color)) in enumerate(modes.items()):
                run = runs.load(dataset, model)
                value = statistic(run[run["error"].isna()])
                x = task_index + (mode_index - 1) * (width + 0.02)
                axis.bar(x, value, width=width, color=color, label=name if task_index == 0 else None)
                axis.annotate(
                    f"{value:.0%}",
                    (x, value),
                    textcoords="offset points",
                    xytext=(0, 6),
                    ha="center",
                    fontsize=14,
                    fontweight="bold",
                    color=INK,
                )
        axis.set_title(title, loc="left", fontsize=17, color=INK, pad=14)
        axis.set_xticks(range(len(tasks)), list(tasks), fontsize=15, color=INK)
        axis.set_ylim(0, 1.08 if title == "Accuracy" else 0.42)
        ticks = [0, 0.5, 1.0] if title == "Accuracy" else [0, 0.2, 0.4]
        axis.set_yticks(ticks, [f"{tick:.0%}" for tick in ticks], color=MUTED)
        axis.grid(axis="y", color=GRID, linewidth=1)
        axis.set_axisbelow(True)
        axis.tick_params(length=0)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper right", bbox_to_anchor=(0.985, 0.9), ncol=3, frameon=False, fontsize=15)
    figure.suptitle(
        "One model, asked three ways", x=0.045, y=0.975, ha="left", fontsize=25, fontweight="bold", color=INK
    )
    figure.text(
        0.045,
        0.895,
        "gpt-6-luna on the same questions. The text model reports its own confidence.",
        fontsize=15,
        color=MUTED,
    )
    figure.subplots_adjust(left=0.06, right=0.985, top=0.74, bottom=0.13, wspace=0.12)
    figure.savefig(output_dir / "luna-three-ways.png", dpi=120, facecolor=SURFACE)
    plt.close(figure)


def draw_all(output_dir: pathlib.Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    draw_calibration(output_dir)
    draw_reasoning_steps(output_dir)
    draw_luna_three_ways(output_dir)
