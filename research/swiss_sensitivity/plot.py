"""Render the paired Swiss Brier reductions and conditional percentile intervals."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from importlib.util import module_from_spec, spec_from_file_location

spec = spec_from_file_location("swiss_audit", Path(__file__).with_name("audit.py"))
audit = module_from_spec(spec)
spec.loader.exec_module(audit)


def number(x):
    return f"{x:.4f}".replace("-", "−")


def draw(rows, output):
    ink, teal, grey, line = "#182d42", "#006d72", "#566574", "#d3dfe1"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5,
                         "text.color": ink, "xtick.color": grey, "axes.edgecolor": line,
                         "xtick.major.size": 0, "axes.axisbelow": True})
    fig = plt.figure(figsize=(160/25.4, 50/25.4))
    ax = fig.add_axes([0.218, 0.231, 0.405, 0.594])
    for side in ("left", "top", "right"):
        ax.spines[side].set_visible(False)
    ax.set_yticks([])
    ax.set(ylim=(-0.55, 2.55), xlim=(-0.224, -0.190))
    ax.set_xticks([-0.22, -0.21, -0.20, -0.19])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.2f}".replace("-", "−")))
    ax.grid(axis="x", color="#dfe6e9", lw=.6)
    layout = ax.get_yaxis_transform()
    label = dict(transform=layout, va="center", clip_on=False)

    def column(x):
        return (x-0.218)/0.405

    for x, text, alignment in [
        (.01, "Survey", "left"), (.42, "Brier reduction", "center"),
        (.685, "Estimate", "center"), (.865, "95% range", "center"),
    ]:
        ax.text(column(x), 2.85, text, ha=alignment, weight="bold", size=9, **label)

    for y, key, title in [
        (2, "yverdon", "Yverdon"),
        (1, "vufflens", "Vufflens"),
        (0, "equal_sites", "Equal sites"),
    ]:
        row = rows[key]
        value = row["reduction"]
        lo, hi = row["reduction_percentiles"]
        weight = "bold" if y == 0 else "normal"
        color = ink if y == 0 else teal
        ax.text(column(.01), y, title, weight=weight, **label)
        ax.errorbar(value, y, xerr=[[value-lo], [hi-value]], fmt="D" if y == 0 else "o",
                    color=color, markersize=5.5, elinewidth=1.5, capsize=3, capthick=1.2)
        ax.text(column(.685), y, number(value), ha="center", weight=weight, **label)
        ax.text(column(.865), y, f"{number(lo)} to {number(hi)}",
                ha="center", weight=weight, size=8, **label)
    for y in (.5, 2.55):
        ax.plot([column(.01), column(.99)], [y, y], transform=layout,
                color=line, linewidth=0.7, clip_on=False)
    fig.text(.01, .018, "Negative values favour the fixed 0.5 forecast.",
             color=grey, size=8, va="bottom")
    fig.text(.99, .018, "Paired resampling within each survey",
             color=grey, size=8, ha="right", va="bottom")
    fig.savefig(output, dpi=320, facecolor="white", metadata={"Software": "Matplotlib"})
    plt.close(fig)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=audit.HERE.parents[1])
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    if args.output.suffix.lower() != ".png" or args.output.exists():
        cli.error("Choose a new PNG file.")
    draw(audit.summary(args.root)["results"], args.output)
