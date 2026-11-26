"""Build the project's deliverable page, docs/index.html.

Reads the exported fact table, fits the main model, and writes one static
HTML page with the data and model results baked in, so GitHub Pages can
serve it from docs/ with no server or database. Run from the repo root:

    python analysis/build_page.py
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewership_model import (  # noqa: E402
    MAIN_NETWORKS, add_model_columns, effects_table, fit, load_telecasts, rated,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).resolve().parent / "page_template.html"
OUT = REPO_ROOT / "docs" / "index.html"

# Readable names for the model terms, in the order the chart shows them.
LABELS = {
    "superstars_available": "Each superstar playing",
    'C(network, Treatment("ESPN"))[T.ABC]': "ABC (vs ESPN)",
    "is_playoff[T.True]": "Playoff game",
    'C(network, Treatment("ESPN"))[T.CBS]': "CBS (vs ESPN)",
    "stars_available": "Each star playing",
    "prime_time": "Prime time (7 pm ET or later)",
    "C(season)[T.2025]": "2025 season (vs 2024)",
    "big_data_panel": "Nielsen Big Data + Panel",
    "elo_gap_100": "Elo gap between teams (+100)",
    "elo_strength_100": "Matchup strength (+100 Elo)",
    'C(network, Treatment("ESPN"))[T.ESPN2]': "ESPN2 (vs ESPN)",
    "has_nfl_overlap[T.True]": "NFL game on at the same time",
}


def main() -> None:
    games = add_model_columns(rated(load_telecasts(), MAIN_NETWORKS))
    result = fit(games)
    table = effects_table(result)

    effects = [
        {"label": label,
         "pct": float(table.loc[term, "pct_change"]),
         "low": float(table.loc[term, "ci_low"]),
         "high": float(table.loc[term, "ci_high"]),
         "p": float(table.loc[term, "p_value"])}
        for term, label in LABELS.items()
    ]

    rows = [
        {"date": r.game_date.strftime("%Y-%m-%d"),
         "season": int(r.season),
         "home": r.home_team, "away": r.away_team,
         "network": r.network,
         "viewers": int(r.viewers),
         "superstars": int(r.superstars_available),
         "stars": int(r.stars_available),
         "playoff": bool(r.is_playoff),
         "nfl": bool(r.has_nfl_overlap),
         "source": r.source_url if isinstance(r.source_url, str) else ""}
        for r in games.sort_values("game_date").itertuples()
    ]

    summary = {
        "games": int(result.nobs),
        "r2": round(float(result.rsquared), 3),
        "median": int(np.median(games["viewers"])),
    }

    page = (TEMPLATE.read_text(encoding="utf-8")
            .replace("__EFFECTS__", json.dumps(effects))
            .replace("__ROWS__", json.dumps(rows))
            .replace("__SUMMARY__", json.dumps(summary)))
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT.relative_to(REPO_ROOT)}: {len(rows)} games, "
          f"{len(effects)} effects")


if __name__ == "__main__":
    main()