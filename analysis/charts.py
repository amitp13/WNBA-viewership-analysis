"""Charts for the README, saved to docs/figures/. Run from the repo root:

    python analysis/charts.py
"""

import matplotlib

matplotlib.use("Agg")  # write files only, no window
import matplotlib.pyplot as plt  # noqa: E402

from viewership_model import (  # noqa: E402
    MAIN_NETWORKS, REPO_ROOT, add_model_columns, effects_table, fit,
    load_telecasts, rated, same_matchup,
)

FIG_DIR = REPO_ROOT / "docs" / "figures"

# Colors: one blue for significant effects, one orange for the comparison
# group; gray for everything secondary. Text stays in text colors.
BLUE = "#257de0"
ORANGE = "#f47230"
GRAY = "#9c9c9c"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"

LABELS = {
    "superstars_available": "Each superstar playing",
    "stars_available": "Each star playing",
    'C(network, Treatment("ESPN"))[T.ABC]': "ABC (vs ESPN)",
    'C(network, Treatment("ESPN"))[T.CBS]': "CBS (vs ESPN)",
    'C(network, Treatment("ESPN"))[T.ESPN2]': "ESPN2 (vs ESPN)",
    "is_playoff[T.True]": "Playoff game",
    "prime_time": "Prime time (7 pm ET or later)",
    "has_nfl_overlap[T.True]": "NFL game on at the same time",
    "elo_strength_100": "Matchup strength (+100 Elo)",
    "elo_gap_100": "Elo gap between teams (+100)",
    "C(season)[T.2025]": "2025 season (vs 2024)",
    "big_data_panel": "Nielsen Big Data + Panel",
}


def style(ax) -> None:
    """Recessive axes: no box, light grid, gray tick labels."""
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=TEXT_2, length=0)
    ax.grid(axis="x", color=GRID, linewidth=1)
    ax.set_axisbelow(True)


def effects_chart(result, path) -> None:
    """Main model effects as percent change in viewers with 95% intervals."""
    table = effects_table(result).rename(index=LABELS).sort_values("pct_change")
    significant = table["p_value"] < 0.05
    colors = [BLUE if s else GRAY for s in significant]
    y = range(len(table))

    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.hlines(y, table["ci_low"], table["ci_high"], colors=colors, linewidth=2)
    ax.scatter(table["pct_change"], y, color=colors, s=50, zorder=3,
               edgecolors="white", linewidths=2)
    ax.axvline(0, color=TEXT_2, linewidth=1)
    ax.set_xlim(-80, 105)
    for i, (_, row) in enumerate(table.iterrows()):
        # Label beside the interval, on the side away from zero.
        if row["pct_change"] >= 0:
            x, ha = row["ci_high"] + 3, "left"
        else:
            x, ha = row["ci_low"] - 3, "right"
        ax.text(x, i, f"{row['pct_change']:+.1f}%", va="center", ha=ha,
                fontsize=9, color=TEXT)
    ax.set_yticks(list(y), table.index, color=TEXT, fontsize=10)
    ax.set_xlabel("Change in viewers (%), with 95% interval", color=TEXT_2)
    style(ax)
    ax.set_title("What moves WNBA TV audiences (main model, 81 games)",
                 loc="left", color=TEXT, fontsize=12, pad=24)
    ax.text(0, 1.02, "Blue = statistically significant (p < 0.05); "
            "gray = not distinguishable from zero",
            transform=ax.transAxes, color=TEXT_2, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)


def matchup_chart(pairs, path) -> None:
    """Average viewers per matchup: every superstar playing vs one out."""
    avg = pairs.pivot_table(index="matchup", columns="superstar_out",
                            values="viewers", aggfunc="mean") / 1e6
    n = pairs.pivot_table(index="matchup", columns="superstar_out",
                          values="viewers", aggfunc="count")
    avg = avg.sort_values(0)
    y = range(len(avg))
    names = [" vs ".join(t.title() for t in m.split("-")) for m in avg.index]

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.hlines(y, avg[1], avg[0], colors=GRID, linewidth=2)
    ax.scatter(avg[0], y, color=BLUE, s=64, zorder=3, edgecolors="white",
               linewidths=2, label="Every superstar playing")
    ax.scatter(avg[1], y, color=ORANGE, s=64, zorder=3, edgecolors="white",
               linewidths=2, label="At least one superstar out")
    for i, m in enumerate(avg.index):
        ax.text(avg.loc[m].max() + 0.06, i,
                f"{int(n.loc[m, 0])} vs {int(n.loc[m, 1])} games",
                va="center", fontsize=9, color=TEXT_2)
    ax.set_yticks(list(y), names, color=TEXT, fontsize=10)
    ax.set_xlim(0, avg.max().max() + 0.6)
    ax.set_xlabel("Average viewers (millions)", color=TEXT_2)
    style(ax)
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.18), ncol=2,
              frameon=False, fontsize=9, labelcolor=TEXT)
    ax.set_title("Same matchup, with and without a superstar",
                 loc="left", color=TEXT, fontsize=12, pad=24)
    ax.text(0, 1.02, "Raw averages; the regression controlling for season, "
            "playoffs and NFL overlap gives about -43%",
            transform=ax.transAxes, color=TEXT_2, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    main = add_model_columns(rated(load_telecasts(), MAIN_NETWORKS))

    effects_chart(fit(main), FIG_DIR / "main_model_effects.png")
    matchup_chart(same_matchup(main), FIG_DIR / "same_matchup.png")
    print(f"Saved 2 charts to {FIG_DIR}")