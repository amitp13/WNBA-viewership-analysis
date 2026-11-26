"""Robustness checks that need the local raw files in data/raw/.

The exported fct_telecasts.csv only has star counts for the main star rule,
so this script rebuilds the counts from the raw box scores. Run from the
repo root, after viewership_model.py:

    python analysis/robustness_raw.py
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewership_model import (  # noqa: E402
    MAIN_NETWORKS, REPO_ROOT, add_model_columns, compare, fit,
    load_telecasts, rated,
)

RAW_DIR = REPO_ROOT / "data" / "raw"
STAR_TIERS_PATH = REPO_ROOT / "wnba_dbt" / "seeds" / "star_tiers.csv"

# Superstar tier = final All-Star fan vote top 5 (docs/decisions.md, Star rule).
# 2024: Clark, Boston, Wilson, Stewart, Reese
#   https://www.cbssports.com/wnba/news/2024-wnba-all-star-game-roster-reveal-caitlin-clark-angel-reese-to-unite-for-the-first-time-vs-team-usa
# 2025: Clark, Collier, Boston, Wilson, Stewart
#   https://thescore.com/wnba/news/3306282
# Star tier = previous season's All-WNBA First Team minus superstars, same as
# the main rule.
TOP5_TIERS = pd.DataFrame(
    [
        (2024, 4433403, "Caitlin Clark", "superstar"),
        (2024, 4432831, "Aliyah Boston", "superstar"),
        (2024, 3149391, "A'ja Wilson", "superstar"),
        (2024, 2998928, "Breanna Stewart", "superstar"),
        (2024, 4433402, "Angel Reese", "superstar"),
        (2024, 2529140, "Alyssa Thomas", "star"),
        (2024, 3917450, "Napheesa Collier", "star"),
        (2024, 4281929, "Satou Sabally", "star"),
        (2025, 4433403, "Caitlin Clark", "superstar"),
        (2025, 3917450, "Napheesa Collier", "superstar"),
        (2025, 4432831, "Aliyah Boston", "superstar"),
        (2025, 3149391, "A'ja Wilson", "superstar"),
        (2025, 2998928, "Breanna Stewart", "superstar"),
        (2025, 2529140, "Alyssa Thomas", "star"),
    ],
    columns=["season", "athlete_id", "athlete_name", "tier"],
)


def load_raw(prefix: str) -> pd.DataFrame:
    """Stack the 2024 and 2025 raw parquet files for one source."""
    paths = [RAW_DIR / f"{prefix}_{year}.parquet" for year in (2024, 2025)]
    return pd.concat([pd.read_parquet(p) for p in paths], ignore_index=True)


def star_counts(tiers: pd.DataFrame, schedule: pd.DataFrame,
                box: pd.DataFrame) -> pd.DataFrame:
    """Superstars and stars available per game, same logic as int_star_availability.

    A star's team comes from her own box score rows that season. She is
    available in a team game only if she has a box score row and did not
    sit out (no row = unavailable; docs/decisions.md, finding 4).
    """
    games = schedule[(schedule["type_id"] != 4)
                     & schedule["status_type_completed"]]
    box = box[box["game_id"].isin(games["game_id"])]

    star_team = (
        box.merge(tiers[["season", "athlete_id"]], on=["season", "athlete_id"])
        [["season", "athlete_id", "team_id"]].drop_duplicates()
    )
    team_games = pd.concat([
        games[["game_id", "season", "home_id"]].rename(columns={"home_id": "team_id"}),
        games[["game_id", "season", "away_id"]].rename(columns={"away_id": "team_id"}),
    ])
    rows = (
        star_team.merge(tiers, on=["season", "athlete_id"])
        .merge(team_games, on=["season", "team_id"])
        .merge(box[["game_id", "athlete_id", "did_not_play"]],
               on=["game_id", "athlete_id"], how="left")
    )
    rows["is_available"] = rows["did_not_play"].eq(False)

    counts = (
        rows[rows["is_available"]]
        .pivot_table(index="game_id", columns="tier", values="athlete_id",
                     aggfunc="count", fill_value=0)
        .reindex(columns=["superstar", "star"], fill_value=0)
        .rename(columns={"superstar": "superstars_available",
                         "star": "stars_available"})
    )
    return counts.reset_index()

def load_nfl() -> pd.DataFrame:
    """NFL kickoffs in Eastern time, 2024-2025 by date (same as stg_nfl__games)."""
    nfl = pd.read_csv(RAW_DIR / "nfl_games.csv")
    nfl["kickoff_et"] = pd.to_datetime(nfl["gameday"] + " " + nfl["gametime"])
    in_range = nfl["kickoff_et"].dt.year.isin([2024, 2025])
    return nfl.loc[in_range, ["game_id", "kickoff_et"]]


def nfl_overlap(telecasts: pd.DataFrame, nfl: pd.DataFrame,
                wnba_hours: float) -> pd.DataFrame:
    """NFL games on during each telecast (docs/decisions.md, NFL overlap rule).

    NFL window = kickoff to +3h15m. WNBA window = tip-off to +wnba_hours.
    Two windows overlap when each one starts before the other one ends.
    """
    wnba_end = telecasts["start_time_et"] + pd.to_timedelta(wnba_hours, unit="h")
    nfl_end = nfl["kickoff_et"] + pd.to_timedelta(195, unit="m")
    counts = [
        int(((nfl["kickoff_et"] < end) & (nfl_end > start)).sum())
        for start, end in zip(telecasts["start_time_et"], wnba_end)
    ]
    out = telecasts.copy()
    out["nfl_games_overlapping"] = counts
    out["has_nfl_overlap"] = out["nfl_games_overlapping"] > 0
    return out

def with_counts(telecasts: pd.DataFrame, counts: pd.DataFrame) -> pd.DataFrame:
    """Swap the star count columns in telecasts for new ones."""
    out = telecasts.drop(columns=["superstars_available", "stars_available"])
    out = out.merge(counts, on="game_id", how="left")
    cols = ["superstars_available", "stars_available"]
    out[cols] = out[cols].fillna(0).astype(int)
    return out


if __name__ == "__main__":
    telecasts = load_telecasts()
    schedule = load_raw("wnba_schedule")
    box = load_raw("player_box")

    # Check: the main star rule rebuilt here must match fct_telecasts exactly.
    main_tiers = pd.read_csv(STAR_TIERS_PATH)
    rebuilt = with_counts(telecasts, star_counts(main_tiers, schedule, box))
    cols = ["superstars_available", "stars_available"]
    mismatches = (rebuilt.set_index("game_id")[cols]
                  != telecasts.set_index("game_id")[cols]).any(axis=1).sum()
    print(f"Rebuilt star counts vs fct_telecasts: {mismatches} mismatches "
          f"in {len(telecasts)} telecasts")

    # Robustness 3: superstar tier = fan-vote top 5.
    top5 = with_counts(telecasts, star_counts(TOP5_TIERS, schedule, box))
    runs = {
        "main": fit(add_model_columns(rated(telecasts, MAIN_NETWORKS))),
        "superstar_top5": fit(add_model_columns(rated(top5, MAIN_NETWORKS))),
    }
    print("\n=== Robustness: percent change in viewers (p-value) ===")
    print("Rows: " + ", ".join(f"{k} {int(r.nobs)}" for k, r in runs.items()))
    print(compare(runs).to_string())

    # Check: the NFL rule rebuilt here (2h window) must match fct_telecasts.
    nfl = load_nfl()
    nfl_2h = nfl_overlap(telecasts, nfl, wnba_hours=2)
    nfl_cols = ["nfl_games_overlapping", "has_nfl_overlap"]
    nfl_mismatches = (nfl_2h.set_index("game_id")[nfl_cols]
                      != telecasts.set_index("game_id")[nfl_cols]).any(axis=1).sum()
    print(f"\nRebuilt NFL overlap vs fct_telecasts: {nfl_mismatches} mismatches "
          f"in {len(telecasts)} telecasts")

    # Robustness 4: WNBA window 2.5h for NFL overlap.
    nfl_25h = nfl_overlap(telecasts, nfl, wnba_hours=2.5)
    print("Telecasts overlapping the NFL: "
          f"2h {int(nfl_2h['has_nfl_overlap'].sum())}, "
          f"2.5h {int(nfl_25h['has_nfl_overlap'].sum())}")
    runs = {
        "main": runs["main"],
        "nfl_window_2.5h": fit(add_model_columns(rated(nfl_25h, MAIN_NETWORKS))),
    }
    print("\n=== Robustness: percent change in viewers (p-value) ===")
    print("Rows: " + ", ".join(f"{k} {int(r.nobs)}" for k, r in runs.items()))
    print(compare(runs).to_string())