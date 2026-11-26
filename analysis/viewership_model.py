"""Factors driving WNBA viewership: regression on national telecasts.

Reads the exported fact table (data/exports/fct_telecasts.csv), so it runs
without Snowflake. Run from the repo root:

    python analysis/viewership_model.py
"""

from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
FCT_PATH = REPO_ROOT / "data" / "exports" / "fct_telecasts.csv"

# Main model networks (docs/decisions.md, Analysis scope).
MAIN_NETWORKS = ["ABC", "CBS", "ESPN", "ESPN2"]


def load_telecasts() -> pd.DataFrame:
    """Load fct_telecasts with lowercase column names and proper types."""
    df = pd.read_csv(FCT_PATH, parse_dates=["GAME_DATE", "START_TIME_ET"])
    df.columns = df.columns.str.lower()
    for col in ["is_playoff", "has_nfl_overlap"]:
        df[col] = df[col].astype(str).str.upper().eq("TRUE")
    return df


def rated(df: pd.DataFrame, networks: list[str] | None = None) -> pd.DataFrame:
    """Telecasts with a published viewer number, optionally limited to networks."""
    out = df[df["viewers"].notna()]
    if networks is not None:
        out = out[out["network"].isin(networks)]
    return out.copy()


def check(df: pd.DataFrame) -> None:
    """Print the row counts the analysis depends on."""
    main = rated(df, MAIN_NETWORKS)
    print(f"All telecasts: {len(df)}")
    print(f"Rated, all networks: {len(rated(df))}")
    print(f"Rated, main networks: {len(main)}")
    print("\nMain model rows by season and network:")
    print(pd.crosstab(main["season"], main["network"], margins=True))
    print("\nMain model rows by season and measurement:")
    print(pd.crosstab(main["season"], main["measurement"], margins=True))
    print("\nMain model rows by season and playoff:")
    print(pd.crosstab(main["season"], main["is_playoff"], margins=True))
    print("\nMain model viewers (min, median, max):")
    print(main["viewers"].agg(["min", "median", "max"]).astype(int).to_string())


if __name__ == "__main__":
    check(load_telecasts())