"""Factors driving WNBA viewership: regression on national telecasts.

Reads the exported fact table (data/exports/fct_telecasts.csv), so it runs
without Snowflake. Run from the repo root:

    python analysis/viewership_model.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

REPO_ROOT = Path(__file__).resolve().parents[1]
FCT_PATH = REPO_ROOT / "data" / "exports" / "fct_telecasts.csv"

# Main model networks (docs/decisions.md, Analysis scope).
MAIN_NETWORKS = ["ABC", "CBS", "ESPN", "ESPN2"]

# Rule 10 rows (docs/decisions.md, Viewership table rules): looser sources,
# identified by the origin written in the notes column.
RULE_10_NOTES = ["reporter", "analyst", "unattributed", "source not named"]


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


def is_rule_10(df: pd.DataFrame) -> pd.Series:
    """True for rows whose viewer number came from a rule 10 source."""
    pattern = "|".join(RULE_10_NOTES)
    return df["notes"].fillna("").str.contains(pattern, case=False)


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


def add_model_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add the transformed columns the regression uses."""
    df = df.copy()
    df["log_viewers"] = np.log(df["viewers"])
    df["big_data_panel"] = (df["measurement"] == "big_data_panel").astype(int)
    # Prime time = tip-off 7 pm ET or later. Every weekday game in the main
    # model is prime time, so a separate weekend flag would repeat this one.
    df["prime_time"] = (df["start_hour_et"] >= 19).astype(int)
    # Elo in 100-point units; strength centered on the league average (1500).
    df["elo_strength_100"] = (df["elo_strength"] - 1500) / 100
    df["elo_gap_100"] = df["elo_gap"] / 100
    return df


FORMULA = (
    "log_viewers ~ C(season) + big_data_panel"
    " + superstars_available + stars_available"
    " + elo_strength_100 + elo_gap_100"
    ' + C(network, Treatment("ESPN")) + prime_time'
    " + has_nfl_overlap + is_playoff"
)


def fit(df: pd.DataFrame, formula: str = FORMULA):
    """OLS on log(viewers) with robust (HC1) standard errors."""
    return smf.ols(formula, data=df).fit(cov_type="HC1")


def effects_table(result) -> pd.DataFrame:
    """Coefficients as percent change in viewers, with 95% intervals."""
    ci = result.conf_int()
    table = pd.DataFrame({
        "pct_change": (np.exp(result.params) - 1) * 100,
        "ci_low": (np.exp(ci[0]) - 1) * 100,
        "ci_high": (np.exp(ci[1]) - 1) * 100,
        "p_value": result.pvalues,
    }).drop(index="Intercept")
    return table.round({"pct_change": 1, "ci_low": 1, "ci_high": 1, "p_value": 3})


def compare(runs: dict) -> pd.DataFrame:
    """Side by side: percent change in viewers (p-value) for each run."""
    return pd.DataFrame({
        name: effects_table(r).apply(
            lambda row: f"{row['pct_change']:.1f} ({row['p_value']:.3f})",
            axis=1)
        for name, r in runs.items()
    }).fillna("")

SAME_MATCHUP_FORMULA = (
    "log_viewers ~ superstar_out + C(matchup)"
    " + C(season) + is_playoff + has_nfl_overlap"
)


def same_matchup(df: pd.DataFrame) -> pd.DataFrame:
    """Matchups seen both with every superstar playing and with one out.

    matchup = the two teams in alphabetical order, so home and away count as
    the same matchup. superstar_out = at least one superstar on either team
    did not play.
    """
    df = df.copy()
    df["matchup"] = [
        "-".join(sorted(pair)) for pair in zip(df["home_team"], df["away_team"])
    ]
    df["superstar_out"] = (df["superstars_out"] > 0).astype(int)
    seen_both = df.groupby("matchup")["superstar_out"].nunique() == 2
    return df[df["matchup"].isin(seen_both[seen_both].index)]

if __name__ == "__main__":
    telecasts = load_telecasts()
    check(telecasts)

    main = add_model_columns(rated(telecasts, MAIN_NETWORKS))
    result = fit(main)
    print("\n=== Main model: ABC, CBS, ESPN, ESPN2 ===")
    print(f"Rows: {int(result.nobs)}  R-squared: {result.rsquared:.3f}"
          f"  Adjusted: {result.rsquared_adj:.3f}")
    print(effects_table(result).to_string())

    # Robustness 1: all networks. ION and NBA TV enter; ESPN stays the baseline.
    all_networks = add_model_columns(rated(telecasts))
    # Robustness 2: main model without rule 10 rows.
    no_rule_10 = main[~is_rule_10(main)]

    runs = {
        "main": result,
        "all_networks": fit(all_networks),
        "no_rule_10": fit(no_rule_10),
    }
    print("\n=== Robustness: percent change in viewers (p-value) ===")
    print("Rows: " + ", ".join(f"{k} {int(r.nobs)}" for k, r in runs.items()))
    print(compare(runs).to_string())

    # Same matchup with and without a superstar (research question 1).
    pairs = same_matchup(main)
    print("\n=== Same matchup: average viewers, all superstars playing vs one out ===")
    print(pairs.pivot_table(index="matchup", columns="superstar_out",
                            values="viewers", aggfunc=["count", "mean"])
          .round(0).to_string())
    pair_result = fit(pairs, SAME_MATCHUP_FORMULA)
    print(f"Rows: {int(pair_result.nobs)}  "
          "(matchup fixed effects + season + playoff + NFL overlap)")
    print(effects_table(pair_result).loc[["superstar_out"]].to_string())