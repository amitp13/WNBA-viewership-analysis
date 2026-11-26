# Decisions log

## Raw data exploration (Oct 26, 2026)

### Grain of each raw table

| Table | Grain | Key | Proof |
|---|---|---|---|
| WNBA_SCHEDULE | One row per game | GAME_ID | 839 rows = 839 distinct GAME_IDs |
| PLAYER_BOX | One row per player per game | GAME_ID + ATHLETE_ID | 13,069 rows = 13,069 distinct pairs; no null athlete IDs; every schedule game has a box score |
| WNBA_ELO | One row per game | DATE + HOME_TEAM + AWAY_TEAM (no game ID) | Rows = distinct combinations in every season |
| NFL_GAMES | One row per game | GAME_ID | Rows = distinct IDs, 2023 to 2026 |

### Findings and decisions

1. **Filter game types on TYPE_ID, not SEASON_TYPE.** SEASON_TYPE 2 mixes regular season (TYPE_ID 1), All-Star (4) and the Commissioner's Cup Championship (39). Each TYPE_ID belongs to exactly one SEASON_TYPE. SEASON_TYPE 3 is the postseason. The first round abbreviation is RD16, so round labels get written in staging.
2. **Drop ID from the schedule.** It equals GAME_ID on every row.
3. **Commissioner's Cup.** TYPE_ID 39 is only the championship game, one per season. Group-stage Cup games are ordinary regular season games marked only by NOTES_HEADLINE = "WNBA Commissioner's Cup". Staging keeps an is_commissioners_cup flag.
4. **Star availability starts from team games, not box scores.** A player who sits out sometimes has a DID_NOT_PLAY row and sometimes no row at all. Caitlin Clark, 2025: 9 Fever games with no row, all away games. Availability = every game the team played, left joined to player rows; no row counts as unavailable. This is safe because a player who plays always has a row.
5. **FiveThirtyEight Elo ends with the 2022 season** (last game 2022-09-18). The extension covers 2023, 2024 and 2025, seeded from end-of-2022 ratings, so the 2023 schedule stays. With no overlap years, validation becomes a backtest: replay 2022 from end-of-2021 ratings and match their published 2022 ratings.
6. **NFL file has no preseason** (REG, WC, DIV, CON, SB only). August WNBA games always show no NFL competition, and NFL overlap only exists for September and October games. The file includes the 2026 season with unplayed games. Filter NFL by date, not season, because an NFL season runs into the next calendar year.
7. **Sample rows:** PLAYER_BOX.ACTIVE is unreliable (a starter who played 44 minutes had ACTIVE = false), so it is not used. REASON is filled even for players who played, so it only counts when DID_NOT_PLAY is true. BROADCAST_MARKET = "national" includes streaming, so it cannot define a national telecast.

## Schedule scope (Oct 27, 2026)

**All-Star games are dropped in staging.** The teams are not franchises (2024: Team WNBA vs Team USA; 2025: Team Clark vs Team Collier, with their own team IDs), so there is no Elo and star availability has no meaning. This also explains Clark's extra box score row: the 2025 All-Star game, listed under TEAM CLARK.

**Cup Championship games stay.** FiveThirtyEight rated them (2021 and 2022 Cup finals both change the home team's rating), so the Elo extension must include them. Both in-scope Cup finals were on Prime Video per ESPN, so they will likely fall outside the viewership analysis, which excludes streaming-only broadcasts. Whether either was also on TV is unverified.

**Staging drops only what is never valid.** The schedule feeds two things: Elo needs every rated game (regular season, Cup finals, playoffs, 2023 included), while viewership needs only national telecasts. Which games count as national telecasts is decided by matching the telecasts seed to games, not by a filter in staging.

| Game type | Staging | Elo | Viewership |
|---|---|---|---|
| Regular season (incl. Cup group games) | Keep | Yes | Only if in telecasts seed |
| Cup Championship | Keep, flagged | Yes | Only if in telecasts seed |
| Playoffs | Keep | Yes | Only if in telecasts seed |
| All-Star | Drop | No | No |

## Team mapping (Oct 30, 2026)

**One team key per franchise, defined in seeds/team_map.csv.** The key is the team nickname in lowercase (aces, sun), so it does not depend on any source's codes. Every model and the telecasts seed use it.

**wehoop maps on ESPN team_id, not abbreviation.** ESPN changed Connecticut's abbreviation from CONN (2023) to CON (2024 onward) while keeping team_id 18. Mapping on abbreviation would have split one franchise into two.

**FiveThirtyEight maps on its own codes or names.** Names match ESPN for all 12 teams in 2021 and 2022, but 5 codes differ (LVA/LV, LAS/LA, NYL/NY, PHO/PHX, WAS/WSH), so joining on codes without the map would silently drop those teams. FiveThirtyEight's older history (for example 1997 rows labeled "Las Vegas Aces") does not matter here, because the project uses 2021 onward.

**Golden State has no FiveThirtyEight row.** The team joined in 2025, after the Elo file ends, so its Elo starts fresh in 2025.

**NFL teams are not mapped.** NFL games are only matched to WNBA games by time overlap, never by team. This narrows the original plan, which said every source would use one team key.

**Tests:** team_key and espn_team_id are unique and not null; fivethirtyeight_abbr is unique (nulls allowed, for Golden State). Relationships tests confirm every home and away team in stg_wehoop__schedule exists in team_map.

## Elo staging (Nov 8, 2026)

**Kept 2021 and 2022 only.** 2021 seeds the 2022 backtest; end-of-2022 ratings seed the 2023-2025 extension.

**Row check:** 450 games. 408 regular season matches the arithmetic exactly (2021: 12 teams x 32 games / 2 = 192; 2022: 12 x 36 / 2 = 216), plus 2 Cup finals and 40 playoff games.

**PLAYOFF and COMMISSIONERS_CUP_FINAL are stored as 0/1 numbers.** Staging turns them into true/false (is_playoff, is_commissioners_cup_final) to match the schedule model.

**Dropped NEUTRAL.** It is 0 on all 450 games in 2021-2022, so it carries no information. If the extension needs neutral sites, it uses NEUTRAL_SITE from the schedule.

**Team codes stay as FiveThirtyEight's own.** Mapping to team_key happens in intermediate, the same way schedule staging keeps ESPN IDs. Relationships tests confirm every code exists in team_map.

## NFL staging (Nov 8, 2026)

**Kickoff times are Eastern (confirmed).** In September and October of 2024 and 2025, the most common Sunday kickoff is 13:00 (119 of 246 games), which is the standard 1:00 pm Eastern window. Other slots fit too: 16:05 and 16:25 Sunday afternoon, 20:15 Monday and Thursday nights, 20:20 Sunday night, and 09:30 Sunday for international games.

**No Saturday NFL games in September or October** of either season, so Saturday WNBA games never face NFL competition.

**Kept calendar years 2024 and 2025 only,** filtered on game date, not season, because an NFL season runs into the next calendar year. This also drops the unplayed 2026 games.

**Staging builds kickoff_et only.** Deciding when an NFL game "overlaps" a WNBA telecast needs an assumption about how long an NFL broadcast lasts, so that rule lives in intermediate.

## Viewership table rules (Nov 11, 2026)

These rules decide what goes into seeds/telecasts.csv. Each row is one national TV broadcast of one game.

1. **Which games count.** Every 2024 or 2025 regular season or playoff game on a national TV network: ABC, CBS, ESPN, ESPN2, ION, NBA TV, and CBS Sports Network if it appears in the schedule. ESPN and ESPN2 are separate network values. Streaming-only games (for example Prime Video) are left out. If a TV game was also streamed, the row uses the TV network. Step 4.2 confirms the exact network names from the schedule.
2. **Teams.** home_team and away_team use team_key from team_map (fever, sky).
3. **Viewers.** Whole number (2700000, not 2.7M). If the source only gives a rounded figure, notes = "rounded".
4. **Measurement.** Column measurement = panel or big_data_panel. Record the number exactly as the source reports it, never adjusted. Nielsen made Big Data + Panel the official number on Sept 1, 2025 ([Nielsen](https://www.nielsen.com/news-center/2025/nielsen-begins-updated-era-of-tv-ratings-with-big-data-panel-for-this-falls-tv-season)), and most 2025 regular season figures are panel only ([Sports Media Watch](https://www.sportsmediawatch.com/2025/10/wnba-playoff-ratings-aces-fever-game-five-viewership/)). The switch happened partway through 2025, not between seasons, so the regression needs a measurement flag on top of the season fixed effect. If a source gives both numbers, use big_data_panel and put the panel number in notes.
5. **Sources, in order.** The network's own press room (ESPN Press Room for ABC, ESPN and ESPN2), then Sports Media Watch, then Front Office Sports. One link per row, to the article that gives that game's number.
6. **No published number.** The game stays. viewers, measurement and source_url are blank, notes = "not published". This keeps coverage measurable ("X of Y national games had a published audience").
7. **Regional windows.** When ION airs different games in different markets in the same slot, the source gives one number for the whole window. If one game aired in nearly all markets (others only in their home markets), that game gets the window number with notes = "regional window"; the home-market games stay "not published". If no game was national, all games in the window stay "not published". Never split a window total.
8. **CBS Sports Network.** CBSSN was not Nielsen-rated in 2024, so its games have no published audience ([Awful Announcing](https://awfulannouncing.com/ratings/cbs-ion-nba-tv-wnba-viewership-records.html)). 2025: no published numbers found either (0 of 18 games across both seasons).
9. **Fourth source tier (2025 only).** If none of the first three sources has a game's number, a national sports or media outlet may be used when it quotes the network's own figure and names the network as the source (for example "per Scripps Sports PR"). One link per row as usual; notes = "<network> PR via <outlet>". Added Nov 14, 2026 because Sports Media Watch moved most 2025 game numbers to a tracker page with no per-game links.
10. **Looser sources (2025 only, added Nov 14, 2026).** Where no source under rules 5 and 9 has a game's number, a figure from a reporter, a network analyst, an unattributed ratings roundup, or an outlet that gives no source may be used. The notes column must say exactly where it came from (for example "NY Post reporter via Awful Announcing"). Vague figures ("nearly", "just shy of") are still left blank. These rows can be filtered out to check the results hold without them.

## National game list (Nov 11, 2026)

**Network names kept (7):** ABC, CBS, CBSSN (CBS Sports Network), ESPN, ESPN2, ION, NBA TV. Filtered on BROADCAST_NAME, not BROADCAST_MARKET, because "national" also includes streaming.

**Dropped:** WNBA League Pass, Prime Video and ESPN3 (streaming); MNMT, WWOR-TV and KFAA-TV (local channels). Each game has exactly one broadcast name, so a national game listed under a local or streaming name would be missed; step 4.9 found and added two (2024 NBA TV).

**Result:** 305 national TV games. 2024: 147. 2025: 158.

| Network | 2024 | 2025 |
|---|---|---|
| ABC | 12 | 16 |
| CBS | 8 | 9 |
| CBSSN | 12 | 11 |
| ESPN | 27 | 27 |
| ESPN2 | 7 | 6 |
| ION | 43 | 50 |
| NBA TV | 38 | 39 |

**Checked against ESPN's published 2025 counts:** 25 regular season games on ABC, ESPN and ESPN2, 12 of them on ABC, and 24 postseason games ([ESPN Press Room](https://espnpressroom.com/press-release/espn-networks-deliver-most-watched-wnba-regular-season-ever/), [ESPN Press Room](https://espnpressroom.com/press-release/espns-monumental-wnba-season-sets-new-viewership-records/)). All three match. The 2025 Finals networks match game by game ([Front Office Sports](https://frontofficesports.com/?p=205896)).

## Elo method (Nov 11, 2026)

Source: FiveThirtyEight, "How Our WNBA Predictions Work" ([archived copy](https://web.archive.org/web/2022/https://fivethirtyeight.com/methodology/how-our-wnba-predictions-work/)). The live page now redirects to ABC News, so the archived copy is the reference.

| Part | Rule |
|---|---|
| Starting rating | League average is 1500; every team started at 1500 in 1997 |
| Win probability | Pr(A) = 1 / (10^(-EloDiff / 400) + 1), where EloDiff = A's pregame Elo minus B's, after adjustments |
| Home court | +80 to the home team's side of EloDiff |
| Playoffs | EloDiff (after home court) x 1.25 |
| K-factor | 28 |
| Margin of victory multiplier | (winning margin + 3)^0.8 / (7.5 + 0.006 x EloDiff), EloDiff from the winner's side (negative when the underdog wins) |
| Update | shift = 28 x margin multiplier x (1 - winner's pregame win probability). Winner gains the shift, loser loses it |
| Between seasons | New preseason rating = 0.5 x last postgame rating + 0.5 x 1500 |
| New team | Not stated on the page. FiveThirtyEight's own file starts all 10 expansion teams (1998 to 2008) at 1300 in their first game, so Golden State starts 2025 at 1300 |

**Home court and the playoff factor change the rating update, not only the prediction.** Both adjust EloDiff, and EloDiff feeds the win probability and the margin multiplier.

**Team codes in the file follow the current franchise.** For example, LVA appears in 1997, so expansion was identified by first appearance, not by code.

## Where Elo runs (Nov 11, 2026)

**Elo is a dbt Python model** (int_elo_by_game.py), not SQL. Each game's rating depends on the result of the game before it, which SQL handles poorly. Options compared:

| Option | Why not chosen / chosen |
|---|---|
| dbt Python model | **Chosen.** Reads the staging models with ref(), so it stays in dbt's lineage and dbt tests run on its output |
| Recursive SQL | Carries all 13 teams' ratings through every game; hard to read and explain |
| Python script saved as a seed | Breaks lineage: dbt cannot tell when the CSV is out of date, and the script reads files outside dbt |

**No pandas.** A test model returning a pandas table failed when Snowpark saved it (TypeError: create_dataframe() did not accept the pandas DataFrame); the same model returning a Snowpark table built in 7 seconds. The Elo loop uses plain Python lists and returns a Snowpark table, so no extra packages are needed.

## Postponed game (Nov 11, 2026)

**2023 had 241 regular season games instead of 240 because of one postponed game.** Lynx at Liberty on June 7, 2023 was postponed over wildfire smoke ([Star Tribune](https://www.startribune.com/lynx-liberty-game-in-new-york-city-postponed-air-quality-alert-canadian-wildfires/600280921)) and made up on July 28 ([CBS News](https://www.cbsnews.com/minnesota/news/liberty-lynx-game-postponed-by-canada-wildfires-rescheduled-for-july-28-4)). ESPN kept the original as its own row with a 0-0 score, so the Lynx and Liberty each showed 41 games.

**Staging now keeps only completed games** (STATUS_TYPE_COMPLETED = true). Across 2023 to 2025, the postponed game is the only one not marked STATUS_FINAL, and the only 0-0 game. Filtering on status rather than one game ID also catches any future postponement. After the fix, every team has 40 regular season games in 2023 and 2024.

## Elo backtest (Nov 12, 2026)

**The between-seasons rule matches FiveThirtyEight's data exactly.** For all 12 teams, the first 2022 rating equals 0.5 x the last 2021 rating + 750 (differences around 1e-12, rounding noise).

**int_elo_by_game reproduces FiveThirtyEight's 2022 season.** Starting from their end-of-2021 ratings and replaying all 240 games of 2022 (regular season, Commissioner's Cup final and playoffs), the largest difference from their published pregame and postgame ratings is about 2e-11 Elo points, and about 4e-14 for win probability. This confirms every part of the method in "Elo method", including home court and the playoff factor in the rating update.

**Test: tests/assert_elo_matches_fivethirtyeight_2022.sql.** It fails if any 2022 game is missing on either side or differs by more than 0.001 Elo points. The tolerance is far above rounding noise and far below a real error. Proven to work: with K changed from 28 to 29, all 240 games failed; with K back at 28, it passes.

**Extended to 2025 (Nov 12).** The same model continues 2023 to 2025 from stg_wehoop__schedule, with the half-to-1500 rule each season; row counts match the schedule (261, 263, 311). Golden State starts at 1300. One neutral site, set by game ID: Storm vs Dream in Vancouver, Aug 15, 2025 ([Destination Vancouver](https://destinationvancouver.com/events/WNBA-Canada-Game-Atlanta-Dream-vs-Seattle-Storm-250815)). ESPN also flags Sky at Mystics on June 6, 2024, but that was a Washington home game at another DC arena ([FOX 5 DC](https://fox5dc.com/news/angel-reese-and-kamilla-cardoso-of-chicago-sky-head-to-dc-mystics-move-showdown-to-capital-one-arena)), so the flag isn't used.

## Star rule (Nov 13, 2026)

**Player-neutral, fixed before looking at viewership.** Star power has two parts, popularity and performance ([Grimshaw and Larson, 2021](https://doi.org/10.1177/1527002520959127)), so each gets its own tier. Defining stars by a cutoff on a distribution follows [Brandes, Franck and Nüesch (2008)](https://doi.org/10.1177/1527002507302026), who use the top 2% for superstars and test other cutoffs.

| Tier | Rule (per season) | 2024 | 2025 |
|---|---|---|---|
| Superstar (popularity) | Top 2% of the final All-Star fan vote | Clark, Boston, Wilson | Clark, Collier, Boston |
| Star (performance) | Previous season's All-WNBA First Team, minus superstars | Stewart, Thomas, Collier, Sabally | Wilson, Stewart, Thomas |
| Non-star | Everyone else | | |

**Cutoff from our data.** Players who played at least one game (stg_wehoop__player_box): 157 in 2024, 183 in 2025. Top 2% = rank 3 or better in both seasons (3.14 and 3.66).

**Sources.** 2024 fan vote: WNBA roster release, July 2, 2024 ([WNBA](https://www.wnba.com/news/all-star-2024-selections)). 2025 fan vote ([theScore](https://thescore.com/wnba/news/3306282)). All-WNBA First Teams: [2023](https://www.wnba.com/news/2023-all-wnba-first-and-second-team), [2024](https://www.wnba.com/news/2024-all-wnba-first-and-second-team).

**Why not a top 5% star tier.** The 2024 final fan vote was only published as a top five, so ranks 6 and 7 do not exist in any source. Local hero tier (best player on a team with no star) considered and dropped.

**Robustness.** Rerun with the superstar tier set to the fan-vote top 5 (about 3%), which is published for both seasons.

**Limitations.** Fever fans skew the fan vote (Boston is a superstar in both seasons). Fan voting closes in late June, so early-season games feed into it. Thomas and Sabally changed teams for 2025, so each player's team comes from that season's box scores.

**Model: int_star_availability (Nov 13).** One row per star per team game, including the Cup final and playoffs. Regular season games played match published counts for 5 star-seasons (tests/assert_star_games_match_published.sql, sources in the file).

## NFL overlap rule (Nov 14, 2026)

**NFL overlap rule (Nov 14).** A WNBA broadcast overlaps the NFL when the windows touch. NFL window: kickoff to kickoff + 3h15m ([SI](https://www.si.com/nfl/how-long-is-the-super-bowl-on-average-running-the-numbers), about 3h12m; [The Ringer](https://www.theringer.com/nfl/2024/9/5/24236291/nfl-2024-season-broadcast-windows-expansion-philadelphia-eagles-green-bay-packers-brazil), 3h15m). WNBA window: tip-off to tip-off + 2h ([MasterClass](https://www.masterclass.com/articles/how-long-are-basketball-games), 2 to 2.5h). Columns: has_nfl_overlap, nfl_games_overlapping. Robustness: WNBA window 2.5h.

## Analysis scope (Nov 17, 2026)

**Main model: ABC, CBS, ESPN and ESPN2 (81 rated games).** Most of their games have a published number (2024: 48 of 54; 2025: 33 of 58). ION (23 of 93) and NBA TV (19 of 77, none in 2025) are mostly unrated, and their rated games are likely the biggest ones, so their network effects would be overstated. CBS Sports Network has no rated games. Robustness: all networks (123 rated games). Research question 3 compares the four main networks only; ION and NBA TV are reported from the robustness model as likely overstated.

**Model (Nov 26).** analysis/viewership_model.py, run on data/exports/fct_telecasts.csv. OLS on log(viewers), so each effect reads as a percent change; robust (HC1) standard errors. Variables: season, Big Data + Panel flag, superstars and stars available, Elo strength and gap (per 100 points), network (ESPN = baseline), prime time (tip-off 7 pm ET or later), NFL overlap, playoff. No separate weekend flag: every weekday game in the main model is prime time and only 6 weekend games are, so the two flags measure the same thing and cancel each other out. The measurement flag cannot be separated from "2025 playoff": 16 of the 17 Big Data + Panel games are 2025 playoffs.

**Robustness (Nov 26).** Rule 10 rows are found by their notes (reporter, analyst, unattributed, source not named): 7 rows, all 2025, all in the main networks. The superstar top-5 check uses the final fan vote: 2024 Clark, Boston, Wilson, Stewart, Reese ([CBS Sports](https://www.cbssports.com/wnba/news/2024-wnba-all-star-game-roster-reveal-caitlin-clark-angel-reese-to-unite-for-the-first-time-vs-team-usa)); 2025 Clark, Collier, Boston, Wilson, Stewart ([theScore](https://thescore.com/wnba/news/3306282)). That check and the NFL 2.5h check rebuild their columns from data/raw in analysis/robustness_raw.py, which first rebuilds the main rule and matches fct_telecasts on all 305 telecasts (0 mismatches each). Star, NFL, playoff and network effects keep their sign and significance in all four checks. The 2025 season effect is not robust (+8%, not significant, in the main model; +18%, significant, with all networks, likely because NBA TV is 2024 only). The 2.5h NFL window changes no telecast's overlap flag.

**Same matchup (Nov 26).** Matchups seen both with every superstar playing and with one out: 5 matchups, 33 games. With matchup fixed effects plus season, playoff and NFL overlap, a superstar out means about 43% fewer viewers (95% interval 26 to 56% fewer), close to the about 37% the main model implies. Small sample: 3 of the 5 matchups have one "out" game.

## Open items

| # | Item | Status |
|---|---|---|
| A | 2023 has 241 regular season games vs 240 in 2024 | **Closed Nov 11:** one postponed game; see Postponed game |
| B | Clark has 45 rows but only 44 in Fever games | **Closed Oct 27:** the extra row is the 2025 All-Star game (TEAM CLARK) |
| C | Missing box score rows cluster in away games; cause unverified | Logged only; does not affect the design |
| D | 2025 = 13 teams x 44 games; 286 matches the arithmetic but is not verified from a league source | Partly confirmed Oct 30: the schedule has 12 teams in 2023 and 2024 and 13 in 2025. Games per team still unchecked |
| E | Include All-Star and the Cup Championship in scope? | **Closed Oct 27:** see Schedule scope |
| F | Convert GAME_DATE_TIME (TIMESTAMP_LTZ) to Eastern | **Closed Oct 27:** start_time_et in stg_wehoop__schedule. ESPN's game_date equals the Eastern date on every game, so it is safe to match on. Early (11:00 to 11:30 am, July weekdays) and late (10:30 to 11 pm, West Coast home games) starts checked and look real |
| H | Verify FiveThirtyEight's Elo method (K = 28, half-rating carryover) from their own source | **Closed Nov 11:** see Elo method |