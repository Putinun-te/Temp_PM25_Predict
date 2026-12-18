"""Draw live skill against backtest skill for every daily city slot.

Reads the Accuracy table of a report written by live_report.py and saves a
static picture with one panel per target and one row per forecast day.

    python experiments/live_skill_chart.py out/live_report.md docs/media/live-skill.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

LIVE, BACKTEST, TEXT, MUTED, GRID = "#257de0", "#8a8a8a", "#191919", "#666666", "#e6e6e6"
DAYS = {"today": "Today", "tomorrow": "Tomorrow", **{f"day{n}": f"In {n} days" for n in range(2, 7)}}


def skills(report: str) -> dict[str, list[tuple[str, int, int]]]:
    """Per target: (day, live skill, backtest skill), both in percent over persistence."""
    out: dict[str, list[tuple[str, int, int]]] = {}
    table = report.split("## Accuracy")[1].split("\n## ")[0]
    for line in table.splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        target, _, day = cells[0].rpartition(" ")
        if day in DAYS:
            live, backtest = (int(cells[i].split()[0]) for i in (4, 6))
            out.setdefault(target, []).append((day, live, backtest))
    return out


def main() -> None:
    source, target_path = Path(sys.argv[1]), Path(sys.argv[2])
    panels = skills(source.read_text())
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": TEXT})
    figure, axes = plt.subplots(2, 2, figsize=(9, 6.6), sharex=True, sharey=True)
    for axis, (target, rows) in zip(axes.flat, panels.items()):
        for y, (_, live, backtest) in enumerate(rows):
            axis.plot([live, backtest], [y, y], color="#cfcfcf", linewidth=2, zorder=1)
            axis.scatter(backtest, y, s=54, facecolor="white", edgecolor=BACKTEST, linewidth=1.8, zorder=2,
                         label="Backtest, same season" if y == 0 else None)
            axis.scatter(live, y, s=62, color=LIVE, edgecolor="white", linewidth=1, zorder=3,
                         label="Live" if y == 0 else None)
            if live < 0:
                axis.annotate(f"{live} %".replace("-", "−"), (live, y), xytext=(-8, 0), textcoords="offset points",
                              ha="right", va="center", fontsize=9, color=TEXT)
        axis.axvline(0, color=MUTED, linewidth=1, zorder=0)
        axis.set_title(target, loc="left", fontsize=11, fontweight="bold")
        axis.set_yticks(range(len(rows)), [DAYS[day] for day, _, _ in rows])
        axis.set_xlim(-68, 45)
        axis.set_xticks([-40, -20, 0, 20, 40], ["−40 %", "−20 %", "0", "+20 %", "+40 %"])
        axis.grid(axis="x", color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(length=0, colors=MUTED)
        axis.spines[:].set_visible(False)
    axes[0, 0].invert_yaxis()
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper right", ncols=2, frameon=False, bbox_to_anchor=(0.985, 0.985))
    figure.supxlabel("Error removed compared with persistence (right of 0: the forecast did better)", fontsize=10, color=MUTED)
    figure.tight_layout(rect=(0, 0, 1, 0.95))
    figure.savefig(target_path, dpi=160, facecolor="white")


if __name__ == "__main__":
    main()
