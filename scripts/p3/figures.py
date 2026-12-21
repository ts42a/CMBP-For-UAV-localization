"""Draw all manuscript figures from portable aggregate records or relative examples."""

from pathlib import Path
import argparse
import json
import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "reports/p3"
DEV = ROOT / "reports/p1"
INK = "#182d42"
TEAL = "#006d72"
BLUE = "#335b9b"
ORANGE = "#b84c26"
GREY = "#566574"
LIGHT = "#d3dfe1"
mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.titlecolor": INK,
        "xtick.color": GREY,
        "ytick.color": GREY,
        "axes.edgecolor": LIGHT,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.axisbelow": True,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.titlesize": 10,
        "legend.frameon": False,
        "axes.grid": True,
        "grid.color": "#dfe6e9",
        "grid.linewidth": 0.6,
    }
)


def groups():
    r = pd.read_csv(DATA / "regions.csv")
    d = (
        pd.read_csv(DEV / "dev_metrics.csv")
        .query("unit=='group_7' and model=='lr_texture_fe'")
        .set_index("id")
    )
    fig = plt.figure(figsize=(7.1, 3.14))
    ax = fig.add_axes((0.075, 0.125, 0.46, 0.78))
    ax.set(
        xticks=[100, 105, 110, 115, 120],
        yticks=[25, 30, 35, 40],
        xlim=(99, 123.6),
        ylim=(22.7, 42),
    )
    ax.set_aspect(1 / np.cos(np.radians(32.5)))
    ax.xaxis.set_major_formatter("{x:.0f}° E")
    ax.yaxis.set_major_formatter("{x:.0f}° N")
    ax.set_facecolor("#f3f7f7")
    ax.set_title("A   Development locations", pad=9)
    shifts = [(-20, -15), (-18, 11), (6, 6), (6, 6), (8, -12), (5, -13), (5, 6)]
    t = fig.add_axes((0.58, 0.05, 0.41, 0.87))
    t.set(xlim=(0, 1), ylim=(0, 9))
    t.set_axis_off()
    t.text(0, 8.75, "B   Scored photographs", fontweight="bold", fontsize=10)
    t.text(0.02, 7.9, "Group", color=GREY)
    t.text(0.37, 7.9, "Flights", color=GREY)
    t.text(0.96, 7.9, "Photos", ha="right", color=GREY)
    for j, v in enumerate(r.itertuples()):
        ax.scatter(
            v.east_deg, v.north_deg, s=48, color=TEAL, edgecolor="white", lw=1, zorder=5
        )
        ax.annotate(
            v.group,
            (v.east_deg, v.north_deg),
            xytext=shifts[j],
            textcoords="offset points",
            fontsize=9,
            weight="bold",
            color=INK,
        )
        y = 7.02 - j * 0.89
        t.axhline(y + 0.6, color=LIGHT, lw=0.7)
        t.text(0.02, y, v.group, color=TEAL, weight="bold")
        t.text(0.37, y, v.flights)
        t.text(0.96, y, f"{d.loc[v.group, 'frames']:,}", ha="right")
    t.axhline(1.38, color=INK, lw=0.8)
    t.text(0.02, 0.71, "All groups", weight="bold")
    t.text(0.96, 0.71, f"{d.frames.sum():,}", weight="bold", ha="right")
    return fig


def timing():
    fig, ax = plt.subplots(figsize=(7.1, 2.15))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.set_axis_off()
    for i, (heading, c, body, note) in enumerate(
        [
            (
                "Before the query",
                TEAL,
                "Map around prior\nSearch radius\nTile count and texture",
                "Save probability",
            ),
            (
                "After capture",
                BLUE,
                "Query pixels\nRetrieve candidate tiles\nFit patch matches",
                "Accept or reject",
            ),
            (
                "After the fix",
                ORANGE,
                "Projected centre\nDistance and uncertainty\nScore both forecasts",
                "No feedback to model",
            ),
        ]
    ):
        x = 0.016 + 0.34 * i
        ax.text(x, 0.88, heading, color=c, weight="bold", size=10.5)
        ax.text(x, 0.60, body, linespacing=1.45, va="center", size=9.4)
        ax.annotate(
            "",
            xy=(min(x + 0.326, 0.98), 0.29),
            xytext=(x, 0.29),
            arrowprops={"arrowstyle": "->" if i != 2 else "-", "color": c, "lw": 1.45},
        )
        ax.scatter([x], [0.29], s=32, color=c, zorder=5)
        ax.text(x, 0.10, note, size=9.2, weight="bold", color=c)
    return fig


def transfer():
    d = pd.read_csv(DATA / "calibration.csv")
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.6))
    fig.subplots_adjust(0.074, 0.21, 0.98, 0.84, wspace=0.23)
    for a, site in zip(axs, ["Yverdon", "Vufflens"], strict=True):
        z = d[d.site == site]
        a.set_title(f"{site}   ·   {z.n.iloc[0]} attempts per band", pad=10)
        k = np.arange(5)
        a.vlines(k, z.observed * 100, z.mean_probability * 100, color=LIGHT, lw=4)
        a.plot(k, z.mean_probability * 100, "o-", color=TEAL, ms=5, lw=1.5)
        a.plot(k, z.observed * 100, "s-", color=ORANGE, ms=4, lw=1.4)
        a.set(
            xlim=(-0.32, 4.34),
            ylim=(-5, 102),
            xticks=k,
            xticklabels=["Low", "2", "3", "4", "High"],
            yticks=[0, 25, 50, 75, 100],
        )
        a.yaxis.set_major_formatter("{x:.0f}%")
        a.grid(axis="x", visible=False)
    fig.legend(
        labels=["Mean probability", "Observed success"],
        handles=[
            Line2D([], [], color=TEAL, marker="o", ms=5),
            Line2D([], [], color=ORANGE, marker="s", ms=4),
        ],
        ncol=2,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.025),
    )
    return fig


def reliability():
    d = pd.read_csv(DATA / "calibration.csv")
    fig, axs = plt.subplots(2, 4, figsize=(7.1, 3.73), sharex=True, sharey=True)
    fig.subplots_adjust(0.092, 0.14, 0.985, 0.913, hspace=0.38, wspace=0.14)
    for n, ax in enumerate(axs.flat[:7]):
        g = f"G{n + 1}"
        z = d[d.site == g]
        ax.set_title(g, pad=3)
        ax.plot([0, 1], [0, 1], ls="--", color=GREY, lw=0.8)
        ax.plot(z.mean_probability, z.observed, lw=1.4, color=TEAL, marker="o", ms=4)
        ax.set(
            xticks=[0, 0.5, 1],
            yticks=[0, 0.5, 1],
            xlim=(-0.04, 1.04),
            ylim=(-0.055, 1.055),
        )
        ax.xaxis.set_major_formatter("{x:g}")
        ax.yaxis.set_major_formatter("{x:g}")
    axs[0, 3].tick_params(labelbottom=True)
    ax = axs[1, 3]
    ax.set_axis_off()
    ax.text(
        0.06,
        0.72,
        "Five bands\nper group",
        transform=ax.transAxes,
        weight="bold",
        linespacing=1.4,
        color=TEAL,
    )
    ax.text(
        0.06,
        0.12,
        "Dashed line\nPerfect\ncalibration",
        transform=ax.transAxes,
        linespacing=1.4,
        color=GREY,
    )
    fig.text(
        0.014, 0.51, "Observed success fraction", rotation=90, ha="center", va="center"
    )
    fig.text(0.50, 0.012, "Mean calibrated probability", ha="center")
    return fig


def navigation():
    x = pd.read_csv(DEV / "dev_curves.csv")
    x = x[(x.match == "site") & (x.tolerance_m == 100) & (x.site != "pooled")]
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.95))
    fig.subplots_adjust(0.08, 0.235, 0.974, 0.845, wspace=0.24)
    handles = []
    for policy, color, mark, label in [
        ("random", GREY, "x", "Random draw"),
        ("radius", ORANGE, "s", "Largest radius"),
        ("geometry", BLUE, "^", "Geometry"),
        ("texture", TEAL, "o", "Texture"),
    ]:
        a = x[x.policy.isin(["always", "never", policy])].groupby("budget_pct")
        if not a.size().eq(7).all():
            raise ValueError("Missing groups")
        y = a[["final_rate", "wrong_per_attempt"]].mean() * 100
        for ax, col in zip(axs, y.columns, strict=True):
            z = y[col].dropna()
            (line,) = ax.plot(
                z.index,
                z.values,
                lw=1.45,
                color=color,
                marker=mark,
                ms=5,
                ls="--" if policy in ("geometry", "random") else "-",
                label=label,
                mfc="white" if policy == "texture" else color,
            )
        handles.append(line)
    for ax, title in zip(
        axs,
        ["A   Final estimate within 100 m", "B   Wrong fixes per attempt"],
        strict=True,
    ):
        ax.set_title(title, pad=8)
        ax.grid(axis="x", visible=False)
        ax.xaxis.set_major_formatter("{x:.0f}%")
        ax.yaxis.set_major_formatter("{x:g}%")
    axs[0].set(xticks=[0, 25, 50, 75, 100], xlim=(-4, 104))
    axs[1].set(xticks=[25, 50, 75, 100], xlim=(21, 104), ylim=(0, None))
    fig.text(0.5, 0.105, "Attempt budget within each group", ha="center")
    fig.legend(
        handles=handles,
        ncol=4,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.035),
        columnspacing=1.4,
        handlelength=2,
    )
    return fig


def cases():
    points = json.loads((DATA / "examples.json").read_text())
    fig, axs = plt.subplots(1, 2, figsize=(7.1, 2.95))
    fig.subplots_adjust(0.08, 0.19, 0.97, 0.84, wspace=0.23)
    for i, (ax, row) in enumerate(zip(axs, points, strict=True)):
        x, y = row["prior"]
        u, v = row["fix"]
        title = ["Correct accept", "Wrong accept"][i]
        c = [TEAL, ORANGE][i]
        ax.set_title(title + "   ·   " + str(row["inliers"]) + " inliers", pad=6)
        ax.set_aspect("equal")
        radius = max(135, 1.22 * max(abs(t) for t in [x, y, u, v]))
        ax.set(xlim=(-radius, radius), ylim=(-radius, radius))
        ax.add_patch(
            Circle(
                (0, 0), 100, facecolor="#e0efed", ec=TEAL, fill=True, lw=0.85, zorder=0
            )
        )
        ax.annotate(
            "",
            xy=(u, v),
            xytext=(x, y),
            arrowprops={"arrowstyle": "->", "lw": 1.2, "color": GREY},
        )
        ax.scatter(0, 0, color=INK, marker="+", s=80, lw=1.5, zorder=4)
        ax.scatter(x, y, color=BLUE, marker="D", s=37, edgecolor="white", zorder=4)
        ax.scatter(u, v, color=c, s=44, edgecolor="white", zorder=4)
        ax.tick_params(labelsize=8)
        ax.locator_params(nbins=4)
    fig.text(0.015, 0.5, "North (m)", rotation=90, ha="center", va="center")
    fig.text(0.5, 0.014, "East (m) from the recorded reference", ha="center")
    return fig


def main():
    names = {
        "groups": groups,
        "timing": timing,
        "transfer": transfer,
        "reliability": reliability,
        "navigation": navigation,
        "cases": cases,
    }
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/p3/art")
    parser.add_argument("figures", nargs="*")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name in args.figures or names:
        fig = names[name]()
        fig.savefig(
            args.output / (name + ".png"),
            dpi=320,
            facecolor="white",
            metadata={"Software": "UAV localization study"},
        )
        plt.close(fig)


if __name__ == "__main__":
    main()
