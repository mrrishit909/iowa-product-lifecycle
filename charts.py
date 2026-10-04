"""Step 6: charts.   ./venv/bin/python charts.py -> charts/00_cover.png, 01_items.png, 02_survival.png, 03_revenue.png, 04_ramp.png, 05_trap.png"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
R = HERE / "results"
INK, DIM, GRID, BG, BLUE, ORANGE, GRAY, GREEN = "#f2f2f0", "#8a8a87", "#1d1d1d", "#0b0b0b", "#3987e5", "#d95926", "#9a9a96", "#3aa876"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG, "text.color": INK,
                     "axes.edgecolor": "#3a3a3a", "axes.labelcolor": DIM, "xtick.color": DIM, "ytick.color": DIM,
                     "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 1,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 11, "axes.titlesize": 13,
                     "axes.titlelocation": "left", "axes.titlepad": 12})
MO = pd.read_csv(R / "monthly.csv"); YR = pd.read_csv(R / "yearly.csv").set_index("year"); KC = pd.read_csv(R / "km_curve.csv"); KG = pd.read_csv(R / "km_groups.csv").set_index("group")
RC = pd.read_csv(R / "ramp_curve.csv"); PS = pd.read_csv(R / "pareto_stability.csv"); GR = pd.read_csv(R / "gap_rules.csv"); SB = pd.read_csv(R / "silent_by_stores.csv"); RH = pd.read_csv(R / "ramp_half.csv")
GP = pd.read_csv(R / "gap_rules.csv")
X = np.arange(len(MO))


def save(fig, name):
    fig.tight_layout(); fig.savefig(HERE / "charts" / name, dpi=150); plt.close(fig)


def pct_axis(ax, which="y", fmt="{:g}%"):
    f = matplotlib.ticker.FuncFormatter(lambda v, _: fmt.format(100 * v))
    (ax.yaxis if which == "y" else ax.xaxis).set_major_formatter(f)


def curve(ax, groups, colors, labels, lw=2.4):
    for g, c, lab in zip(groups, colors, labels):
        d = KC[(KC["group"] == g) & (KC["still_under_observation"] >= 50)]  # stop where fewer than 50 items are still being followed
        ax.plot(np.r_[0, d["month"]], np.r_[1, d["survival"]], color=c, linewidth=lw, label=lab)
    ax.set_xlim(0, 120); ax.set_ylim(0, 1); ax.set_xticks([0, 12, 24, 36, 48, 60, 84, 120]); ax.set_xlabel("months since the item's first sale"); pct_axis(ax)
    ax.set_ylabel("share of new items still on sale")
    ax.axhline(0.5, color=DIM, linewidth=0.8, linestyle=":")


def items(axes):
    ax = axes[0]; lab = [m for m in MO["month"]]
    ax.plot(X, MO["sold_in_last_12"], color=GRAY, linewidth=1.8, label="sold in the last 12 months")
    ax.plot(X, MO["alive_items"].where(MO["month"] <= "2024-12"), color=GREEN, linewidth=1.8, linestyle="--", label="between first and last sale")
    ax.plot(X, MO["active_items"], color=BLUE, linewidth=2.2, label="sold that month")
    ax.set_xticks([0, 36, 72, 108, 144, 167]); ax.set_xticklabels(["2012", "2015", "2018", "2021", "2024", "2025"]); ax.set_ylim(0, None); ax.set_ylabel("items"); ax.legend(frameon=False, labelcolor=INK, fontsize=8.5, loc="lower right")
    ax.set_title("How many items are 'active' depends on the definition", fontsize=12)
    ax = axes[1]; ys = list(range(2013, 2025)); x = np.arange(len(ys)); w = 0.4
    ax.bar(x - w / 2, [YR.loc[y, "introductions"] for y in ys], width=w * 0.92, color=BLUE, label="new items"); ax.bar(x + w / 2, [YR.loc[y, "discontinuations"] for y in ys], width=w * 0.92, color=ORANGE, label="discontinued")
    ax.set_xticks(x); ax.set_xticklabels([str(y)[2:] for y in ys]); ax.set_xlabel("year (20xx)"); ax.set_ylabel("items"); ax.grid(axis="x", visible=False); ax.legend(frameon=False, labelcolor=INK, fontsize=9, loc="upper left")
    ax.set_title("Introductions and discontinuations", fontsize=12)


def survival(axes):
    curve(axes[0], ["all new items", "introduced 2013-2016", "introduced 2017-2020", "introduced 2021-2025"], [INK, BLUE, GREEN, ORANGE], ["all new items", "introduced 2013-2016", "2017-2020", "2021-2025"])
    axes[0].legend(frameon=False, labelcolor=INK, fontsize=8.5, loc="upper right"); axes[0].set_title("Half are gone in under two years", fontsize=12)
    curve(axes[1], ["launch 1-2 stores", "launch 3-17 stores", "launch 18+ stores"], [ORANGE, BLUE, GREEN], ["launched in 1-2 stores", "3-17 stores", "18+ stores"])
    axes[1].legend(frameon=False, labelcolor=INK, fontsize=8.5, loc="upper right"); axes[1].set_title("A wide launch lives longer", fontsize=12)


def revenue(axes):
    ax = axes[0]; ys = list(range(2014, 2026)); x = np.arange(len(ys))
    ax.bar(x, [YR.loc[y, "young_share"] for y in ys], color=BLUE, width=0.6, label="share of revenue")
    ax.plot(x, [YR.loc[y, "young_share_of_december_items"] for y in ys], color=ORANGE, linewidth=2.2, marker="o", markersize=4, label="share of December's active items")
    ax.set_xticks(x); ax.set_xticklabels([str(y)[2:] for y in ys]); ax.set_xlabel("year (20xx)"); ax.set_ylim(0, 0.5); pct_axis(ax); ax.grid(axis="x", visible=False); ax.legend(frameon=False, labelcolor=INK, fontsize=8.5, loc="upper right")
    ax.set_title("Items under two years old", fontsize=12)
    ax = axes[1]; ys = list(range(2012, 2026))
    for k, c, lab in (("top1pct_share", ORANGE, "top 1% of items"), ("top10pct_share", BLUE, "top 10%"), ("top20pct_share", GREEN, "top 20%")):
        ax.plot(ys, [YR.loc[y, k] for y in ys], color=c, linewidth=2.4, label=lab)
    ax.set_ylim(0, 1); pct_axis(ax); ax.set_xticks([2012, 2015, 2018, 2021, 2024]); ax.set_ylabel("share of the year's revenue"); ax.legend(frameon=False, labelcolor=INK, fontsize=9, loc="center right"); ax.set_title("A few items carry the revenue, every year", fontsize=12)


def ramp(axes):
    ax = axes[0]
    ax.plot(RC["month_since_launch"], RC["median_share_of_peak"], color=BLUE, linewidth=2.4, label="all new items (median)")
    ax.plot(RC["month_since_launch"], RC["median_share_of_peak_lasting_24"], color=GREEN, linewidth=2.4, label="items that lasted 24+ months")
    ax.set_ylim(0, 1.05); ax.set_xlim(0, 35); pct_axis(ax); ax.set_xlabel("months since launch"); ax.set_ylabel("sales as a share of the item's peak"); ax.legend(frameon=False, labelcolor=INK, fontsize=9, loc="upper right")
    ax.set_title("New items start near their peak, then fall", fontsize=12)
    ax = axes[1]; y = PS["year"].astype(str).str[2:] + "-" + PS["next_year"].astype(str).str[2:]
    ax.plot(y, PS["top100_kept"], color=BLUE, linewidth=2.2, marker="o", markersize=4, label="top 100 still in the top 100")
    ax.plot(y, PS["a80_kept"], color=GREEN, linewidth=2.2, marker="o", markersize=4, label="the items making 80% still do")
    ax.plot(y, PS["spearman"], color=ORANGE, linewidth=2.2, marker="o", markersize=4, linestyle="--", label="rank correlation of revenue")
    ax.set_ylim(0, 1.02); ax.set_xticks(range(0, len(y), 2)); ax.set_xticklabels(list(y)[::2], fontsize=8.5); ax.legend(frameon=False, labelcolor=INK, fontsize=8, loc="lower left"); ax.set_xlabel("from year to the next (20xx)")
    ax.set_title("The top items stay the top items", fontsize=12)


def silent_panel(ax):
    x = np.arange(len(SB))
    ax.bar(x, SB["share_silent"], color=BLUE, width=0.6)
    for xi, v in zip(x, SB["share_silent"]):
        ax.text(xi, v + 0.015, f"{100 * v:.1f}%", ha="center", fontsize=9.5, color=INK)
    ax.set_xticks(x); ax.set_xticklabels([s.replace(" stores", "").replace(" store", "") for s in SB["stores_buying_that_month"]], fontsize=9); ax.set_xlabel("stores that bought the item that month"); ax.set_ylim(0, 0.75); pct_axis(ax); ax.grid(axis="x", visible=False)
    ax.set_ylabel("share followed by a month with no sale"); ax.set_title("A silent month is a few buyers skipping", fontsize=12)


def gap_panel(ax):
    x = np.arange(len(GP))
    ax.bar(x, GP["false_share"], color=ORANGE, width=0.6)
    for xi, v in zip(x, GP["false_share"]):
        ax.text(xi, v + 0.015, f"{100 * v:.0f}%", ha="center", fontsize=9.5, color=INK)
    ax.set_xticks(x); ax.set_xticklabels(GP["gap_rule_months"]); ax.set_xlabel("months without a sale before an item is called discontinued"); ax.set_ylim(0, 0.9); pct_axis(ax); ax.grid(axis="x", visible=False)
    ax.set_ylabel("share of those items that sell again"); ax.set_title("'Discontinued' items that come back", fontsize=12)


def trap(axes):
    silent_panel(axes[0]); gap_panel(axes[1])


def main():
    (HERE / "charts").mkdir(exist_ok=True)
    fig = plt.figure(figsize=(14, 8)); g = fig.add_gridspec(1, 2, width_ratios=[1.15, 1]); a = fig.add_subplot(g[0]); b = fig.add_subplot(g[1])
    curve(a, ["all new items", "launch 1-2 stores", "launch 18+ stores"], [INK, ORANGE, GREEN], ["all new items", "launched in 1-2 stores", "launched in 18+ stores"], lw=2.8)
    a.legend(frameon=False, labelcolor=INK, fontsize=10, loc="upper right"); a.set_title("How long a new item stays on sale (Kaplan-Meier)", fontsize=14)
    silent_panel(b); b.set_title("Why a missing month is not a discontinuation", fontsize=14)
    med = int(KG.loc["all new items", "median_months"]); s36 = KG.loc["all new items", "s36"]
    fig.suptitle(f"Half of new Iowa liquor items are gone within {med} months, and a silent month is usually a store skipping an order", x=0.01, ha="left", fontsize=20, color=INK, y=0.98)
    fig.tight_layout(rect=(0, 0, 1, 0.94)); fig.savefig(HERE / "charts" / "00_cover.png", dpi=100); plt.close(fig)
    for name, fn, h in (("01_items.png", items, 3.9), ("02_survival.png", survival, 3.9), ("03_revenue.png", revenue, 3.9), ("04_ramp.png", ramp, 3.9), ("05_trap.png", trap, 3.9)):
        fig, axes = plt.subplots(1, 2, figsize=(10, h)); fn(axes); save(fig, name)


if __name__ == "__main__":
    main()
