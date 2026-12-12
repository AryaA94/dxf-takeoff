"""Coloured markup: every measured item in its own colour, unmapped geometry in grey."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .core import Result  # noqa: E402
from .mapping import Mapping  # noqa: E402

COLOURS = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b", "#e377c2", "#17becf", "#bcbd22"]


def draw_markup(result: Result, mapping: Mapping, path: str | Path, title: str = "") -> Path:
    fig, ax = plt.subplots(figsize=(11, 8.5))
    for g in result.unmapped_geometry:
        xs, ys = zip(*g)
        ax.plot(xs, ys, color="#bbbbbb", lw=0.8, zorder=1)
    totals = result.totals()
    for n, item in enumerate(mapping.items):
        rows = [r for r in result.rows if r.item == item.name]
        if not rows:
            continue
        colour = COLOURS[n % len(COLOURS)]
        label = f"{item.name}: {totals[item.name]:,.3f} {item.unit}" if item.unit != "ea" else \
            f"{item.name}: {int(totals[item.name])} ea"
        if item.measure == "count":
            ax.scatter([r.x for r in rows], [r.y for r in rows], s=6, color=colour, label=label, zorder=2)
        else:
            for k, r in enumerate(rows):
                xs, ys = zip(*r.geometry)
                if item.measure == "area":
                    ax.fill(xs, ys, color=colour, alpha=0.35, lw=1.2, ec=colour, label=label if k == 0 else None, zorder=2)
                else:
                    ax.plot(xs, ys, color=colour, lw=1.6, label=label if k == 0 else None, zorder=3)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.grid(True, lw=0.3, alpha=0.5)
    ax.set_title(title or "Take-off markup")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8, frameon=False,
              title="grey = not taken off", title_fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return Path(path)
