# WNBA Viewership Drivers

An analytics engineering and research project that models national WNBA telecast data in dbt and Snowflake to measure what actually brings viewers to a game. Is it the star players such A'ja Wilson & Caitlin Clark or is it the matchup quality? Does the broadcast placement matter? or does current competitative landscape of televised sports a major factor?

**Headline finding:** Star availability drives national WNBA TV audiences more than anything else measured: each superstar playing adds about 58% to viewers, while an overlapping NFL broadcast cuts them by about 46%.

**Status:** Complete.

---

## 1. Introduction

### Background

The WNBA's television audience has grown sharply over the last two seasons, and much of the public conversation credits a single player. The 2025 season opener between the Indiana Fever and Chicago Sky drew 2.7 million viewers on ABC making it the most watched WNBA game since Caitlin Clark and Angel Reese entered the league. When the same two teams met in July without either star, the game drew 1.5 million ([Front Office Sports](https://frontofficesports.com/?p=195040)). The growth was not only about one team, though. By mid 2025, games without the Fever were averaging 549,000 viewers which was a 37% jump from 2024 ([Just Women's Sports](https://justwomenssports.com/?p=28233)). ESPN saw the same lift across its schedule, finishing 2025 with its most watched WNBA season ever at 1.2 million viewers per game ([ESPN Press Room](https://espnpressroom.com/us/press-releases/2025/10/espns-monumental-wnba-season-sets-new-viewership-records/)). In 2026, the league began new 11 year media rights deals worth about $2.2 billion, adding NBC Sports alongside ESPN as a broadcast partner ([Just Women's Sports](https://justwomenssports.com/?p=28233)). Networks, advertisers and the league itself now need a clear answer to a simple question.

**Is this audience built on one star, one team, or something more durable?**

### Problem Statement

Viewership for a WNBA game is shaped by many factors at once. A game featuring a star is also more likely to be a strong matchup, to air on a bigger network, and to land in a better time slot. Headline numbers mix these effects together, so it is hard to say how much of an audience comes from the player, the game, or the broadcast decision. There is also no single public dataset that ties game level viewership to the game, player and schedule context needed to separate them.

### Research Questions

The primary question is: **what explains differences in viewership across nationally televised WNBA games?** It is broken into four parts.

1. **Star Power.** How much does a star player's availability change viewership, holding the matchup constant?
2. **Matchup quality.** Do games between stronger teams, measured by Elo rating, draw larger audiences regardless of who plays?
3. **Broadcast context.** How much do network, day and time slot, and direct competition from NFL games affect viewership?
4. **Durable growth.** After accounting for stars, matchups and broadcast context, has baseline viewership grown from 2024 to 2025?

### Scope

The project covers nationally televised WNBA regular season and playoff games from the 2024 and 2025 seasons in the United States. Local and streaming only broadcasts are excluded because their audiences are not reported consistently. The unit of analysis is a single national telecast. A methodological note shapes the scope: in 2025 Nielsen moved to a Big Data plus Panel measurement model, which raised reported audiences across all sports ([Front Office Sports](https://frontofficesports.com/article/wnba-finals-draws-1-5m-viewer-second-highest-series-on-espn/)). Year over year comparisons in this project account for that change rather than treating it as real growth.

### Audiences
**For the league,** the results inform which games to push for national windows and how to grow audiences that do not depend on a single player's health.
**For networks and advertisers,** they show which game characteristics justify premium placement and pricing under the new media agreements.
**For data teams,** the project demonstrates how scattered third party media data can be standardized into a tested, documented data model with one governed definition for each viewership metric, which is the foundation any reporting or AI tool on top of it depends on.

---

## 2. Literature Review

**Stars Power:** A seminal paper [Hausman and Leonard (1997)](https://doi.org/10.1086/209839) found NBA TV ratings were substantially higher when superstars played, and put Michael Jordan's value to other NBA teams at about $53 million. This pattern holds outside team sports. For instance, German tennis audiences favored highly ranked players and home-country players ([Konjer et al., 2017](https://doi.org/10.1177/1527002515577882)). This project tests the same idea in the WNBA by comparing telecasts with and without a star available.

**Close games vs. good teams:** In sports economics there is a long assumed idea where fans prefer contests with uncertain outcomes. However, The evidence is mixed when we shift the focus to the perspective of the 21st century which includes media such TVs, Radios and Live Streaming. A study by [Buraimo and Simmons (2015)](https://doi.org/10.1080/13571516.2015.1010282) found that outcome uncertainty did not raise audiences, and viewers favored talent instead in the case of the English Premier League. Another study by [Tainsky et al., (2014)](https://doi.org/10.1177/1527002512457946), on NFL playoffs  found that evenly matched games drew more viewers outside the home team markets but not inside them. That split matters for national WNBA telecasts, where most viewers are neutral. This project measure both things: how strong the two teams are combined, and how close they are.

**Broadcast context:** Another crucial point when discussing sports viewership is to understand when, where and how a sporting event is broadcasted. Research shows that overlapping sporting events cut audiences in every sport. For example, NBA regular-season games lose 20.0% of viewers to MLB regular-season games ([Pagels, 2018](https://doi.org/10.3233/JSA-170117)). In these models, network and time slot are usually controls rather than findings. It is therefore crucial to consider the impact of these settings.

Women's sports in general get far less attention from both media and researchers. This claim is substantiated by [Cooky et al. (2021)](https://doi.org/10.1177/21674795211003524) where the authors found that women athletes got 5.4% of airtime on telecasted sports news and highlight shows in 2019. The current research on WNBA demand has often relied on attendance in venues rather than a modern perspective of considering TV audiences. Additionally,  
[Agha & Berri (2023)](https://doi.org/10.32731/IJSF.181.022023.03) found the WNBA's demand drivers differ enough from the NBA's that comparing the two leagues might not provide significant insights. This study will look into the drivers that led to a surge in WNBA TV audiences during the 2024–2025 season.

## 3. Methodology

### Data

| Source | What it gives |
|---|---|
| [wehoop](https://github.com/sportsdataverse/wehoop) (ESPN data) | Schedule, tip-off times, network, box scores |
| FiveThirtyEight WNBA Elo ([method](https://web.archive.org/web/2022/https://fivethirtyeight.com/methodology/how-our-wnba-predictions-work/)) | Game-by-game team ratings through 2022 |
| [nflverse](https://github.com/nflverse/nfldata) | NFL schedule and kickoff times |
| `seeds/telecasts.csv` (hand built) | Viewers per national telecast, one source link per row (ESPN Press Room, Sports Media Watch, Front Office Sports) |

No public dataset gives per-game WNBA viewership, so the viewership table was built by hand. A game with no published number stays in the table with a blank, so coverage can be measured.

### Pipeline

Raw files load into Snowflake unchanged. dbt cleans them (staging), builds star availability, Elo and NFL overlap (intermediate), and produces one fact table, `fct_telecasts`, with one row per national telecast, plus game, team, network and date dimensions. dbt tests check that every telecast matches exactly one game, that viewer counts are positive and that the Elo model reproduces FiveThirtyEight's ratings. MetricFlow defines the headline metrics (average viewers, coverage, star lift, season growth). On every push, GitHub Actions checks that the dbt project parses and the metric definitions are valid; a manually triggered job builds every model and runs every test on Snowflake. The regression runs in Python (statsmodels) on the exported fact table.

### Key decisions

Full log in [docs/decisions.md](docs/decisions.md).

**Scope.** 305 national TV games (147 in 2024, 158 in 2025), of which 123 have a published audience. The main model uses the 81 rated games on ABC, CBS, ESPN and ESPN2, the networks where most games have a number (48 of 54 in 2024, 33 of 58 in 2025). ION and NBA TV are mostly unrated, and the games that do get a number are likely their biggest, so they are only used in a robustness check. All results describe games with published ratings.

**Star rule.** Set before looking at any viewership, and the same for every player. A superstar is in the top 2% of the final All-Star fan vote (the top 3 each season), following the cutoff in [Brandes, Franck and Nüesch (2008)](https://doi.org/10.1177/1527002507302026). A star is on the previous season's All-WNBA First Team and is not a superstar. Popularity and performance get separate tiers because star power has both parts ([Grimshaw and Larson, 2021](https://doi.org/10.1177/1527002520959127)). A player who has no box score row for a team game counts as not playing.

**Elo.** FiveThirtyEight's file ends with the 2022 season, so I extended it through 2025 with their published method (K-factor 28, 80 points for home court, ratings pulled halfway back to 1500 between seasons). To check it, the model replays 2022 from end-of-2021 ratings and matches FiveThirtyEight's published 2022 ratings to within about 2e-11 Elo points. Each game gets two measures: strength (the average pregame Elo of the two teams) and gap (how far apart they are).

**NFL overlap.** A WNBA telecast overlaps the NFL when the two broadcast windows touch: NFL kickoff plus 3 hours 15 minutes, WNBA tip-off plus 2 hours. Only September and October games can overlap, and Saturday games never do because there were no Saturday NFL games in those months.

**Measurement change.** Nielsen made Big Data + Panel its official number on [Sept 1, 2025](https://www.nielsen.com/news-center/2025/nielsen-begins-updated-era-of-tv-ratings-with-big-data-panel-for-this-falls-tv-season), partway through the 2025 season, not between seasons. Each viewer number is recorded exactly as reported and tagged with its measurement, so the model gets a measurement flag on top of the season effect. In practice the flag is hard to separate from 2025 playoffs: 16 of the 17 Big Data + Panel games in the main model are 2025 playoff games.

### Model

Ordinary least squares on log(viewers), so each effect reads as a percent change in viewers, with robust (HC1) standard errors. Controls: season, measurement flag, number of superstars and stars playing, Elo strength and gap (per 100 points), network (ESPN as the baseline), prime time (tip-off 7 pm ET or later), NFL overlap and playoff. There is no separate weekend flag, because every weekday game in the main model is in prime time, so the two flags would measure the same thing.

Four robustness checks rerun the model with all networks (123 games), without the 7 games sourced from reporters or unattributed roundups (74 games), with the superstar tier widened to the fan vote top 5, and with a 2.5 hour WNBA window for NFL overlap.

A separate same-matchup test looks only at matchups seen both with every superstar playing and with one out (5 matchups, 33 games). It compares each matchup with itself, controlling for season, playoff and NFL overlap.

## 4. Results

The main model explains about 74% of the variation in viewers across the 81 games (R-squared 0.744, adjusted 0.699). Each bar below is the percent change in viewers for one factor, holding everything else constant.

![Main model effects](docs/figures/main_model_effects.png)

### 1. Star power

Stars are the largest and most consistent driver. Each superstar playing adds about 58% to viewers (95% interval +47% to +69%), and each star adds about 23% (+9% to +38%).

The same-matchup test backs this up. When the same two teams meet with every superstar playing and with at least one out, games with a superstar out draw about 43% fewer viewers (95% interval 26% to 56% fewer). That is close to the 37% drop the main model implies for one fewer superstar. The sample is small (5 matchups, 33 games), and 3 of the 5 matchups have only one game with a superstar out.

![Same matchup, with and without a superstar](docs/figures/same_matchup.png)

### 2. Matchup quality

Stronger matchups do not draw more viewers once stars are counted. Each 100 points of combined Elo strength goes with about 10% fewer viewers (p = 0.049), and each 100 points of gap between the teams goes with about 10% fewer (p = 0.017). Both effects are small and point the opposite way from team strength mattering on its own.

### 3. Broadcast context

Network and NFL competition both matter. Compared with ESPN, games on ABC draw about 58% more viewers, CBS about 28% more and ESPN2 about 32% fewer. A game that overlaps an NFL broadcast loses about 46% of its viewers (95% interval 28% to 59% fewer). Playoff games draw about 50% more than regular season games. Prime time (+22%) is not statistically significant.

### 4. Durable growth

Once stars, matchups and broadcast context are accounted for, 2025 games drew about 8% more viewers than 2024, and that difference is not statistically significant (p = 0.254). The Big Data + Panel flag is close to zero (+1.9%), though it is hard to separate from the 2025 playoffs.

### Robustness

The star, NFL, playoff and network effects keep their direction and significance in all four robustness checks (all networks, without loosely sourced games, superstar tier widened to the fan vote top 5, a 2.5 hour NFL window). The 2.5 hour window does not change a single game's NFL overlap flag. The season effect is the one that moves: it rises to +17.6% and becomes significant (p = 0.009) when all networks are included, likely because NBA TV games appear only in 2024. ION (−33.8% vs ESPN) and NBA TV (−76.3%) show up only in the all-networks model and are likely overstated, since their few rated games tend to be their biggest.

Full output: `python analysis/viewership_model.py`.

## 5. Discussion and Conclusion

### Caveats

**The network effect is partly selection.** Networks pick their games, and the biggest ones go to ABC. The model controls for stars, matchup strength and playoffs, but not for everything that makes a game attractive to a network, so the +58% for ABC mixes the network's reach with its choice of game. It should be read as "games on ABC draw more," not "moving a game to ABC adds 58%."

**Coverage leans toward bigger games.** Only 123 of 305 national telecasts have a published audience, and smaller games are the ones that go unreported. Coverage on the four main networks fell from 48 of 54 games in 2024 to 33 of 58 in 2025. Results describe games with published ratings, not every national game.

**2024 to 2025 growth is the weakest result.** The season effect is small and not significant in the main model, but grows and becomes significant when ION and NBA TV are added. Nielsen's mid-2025 switch to Big Data + Panel also falls almost entirely on the 2025 playoffs, so measurement and real growth cannot be fully separated here.

The sample is small (81 games in the main model) and observational, so these are associations measured with controls, not experiments.

### Results

**Stars drive the audience.** This is the strongest finding, and two different methods agree on it: the full model across all games and the same-matchup comparison, where the teams are held fixed. A superstar sitting out costs roughly 40% of a game's audience. That is a real risk for networks and the league, since one player's health moves the numbers that much.

**Team strength adds nothing on top of stars.** The Elo effects are small and negative. The most likely reason is that stars already carry most of what makes a matchup appealing, and strong teams tend to have stars, so once stars are in the model, Elo has little left to explain. This fits [Buraimo and Simmons (2015)](https://doi.org/10.1080/13571516.2015.1010282), who found viewers favored talent over close contests.

**Scheduling is a lever the league controls.** Overlapping an NFL broadcast costs about 46% of viewers, the largest negative effect in the model, and it held in every robustness check. In line with [Pagels (2018)](https://doi.org/10.3233/JSA-170117), avoiding NFL windows in September and October is the clearest change the league and its partners can make without depending on any one player.

**Growth beyond stars is not yet proven.** Raw audiences rose in 2025, but after counting stars, matchups, networks and the playoffs, the leftover growth is small and depends on which networks are included. This data does not show durable baseline growth. It doesn't rule it out either.

### Conclusion

Across 2024 and 2025 national telecasts, WNBA viewership is driven mainly by star availability and broadcast context. Stars move audiences by more than half per superstar, NFL competition cuts them nearly in half, and network placement matters, though partly through game selection. Matchup quality adds nothing once stars are counted, and growth beyond stars is not clear in this data. As the new media deals begin in 2026, the open question is whether the league can build audiences that hold up when its biggest names are off the floor. More seasons and fuller ratings coverage would answer it better than this data can.

## 6. Deliverable

An interactive page that lets you explore the 81 main-model telecasts: filter by season, network and whether a superstar played, and see the model's effects next to the raw numbers.

**Live page:** [amitp13.github.io/WNBA-viewership-analysis](https://amitp13.github.io/WNBA-viewership-analysis/)

The page is static: `analysis/build_page.py` fits the main model and writes the data and results into `docs/index.html`, which GitHub Pages serves.

## How to run it

**Analysis only (no Snowflake needed).** The regression and charts run from the exported fact table in `data/exports/fct_telecasts.csv`.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows Git Bash: source .venv/Scripts/activate
pip install -r requirements.txt
python analysis/viewership_model.py   # main model, robustness, same-matchup test
python analysis/charts.py             # rebuilds docs/figures/
python analysis/build_page.py         # rebuilds docs/index.html
```

`analysis/robustness_raw.py` (fan-vote top 5 and 2.5 hour NFL window checks) also needs the raw files in `data/raw/`, which are kept local.

**Full pipeline.** Needs a Snowflake account.

1. Run `snowflake/setup.sql` to create the role, warehouse, database and dbt service user.
2. Add a `wnba_dbt` profile to `~/.dbt/profiles.yml` with key-pair login, and set `SNOWFLAKE_KEY_PASSPHRASE`.
3. Put the raw files in `data/raw/` (wehoop schedule and player box scores by season, FiveThirtyEight `wnba_elo.csv`, nflverse games). Sources are linked in Methodology.
4. `python ingestion/load_raw.py` loads them into `WNBA.RAW`.
5. From `wnba_dbt/`: `dbt deps`, then `dbt build` (seeds, models and every test).
6. Export `fct_telecasts` from Snowflake to `data/exports/fct_telecasts.csv`, then run the analysis above.

## Repo structure

```
├── analysis/            regression, robustness checks, charts
├── data/exports/        fct_telecasts.csv (input to the analysis)
├── docs/
│   ├── index.html       deliverable page (GitHub Pages)
│   ├── decisions.md     every modeling decision, with sources
│   ├── data_dictionary.md
│   └── figures/         README charts
├── ingestion/           load_raw.py: raw files into Snowflake
├── snowflake/           setup.sql: role, warehouse, database, user
├── wnba_dbt/
│   ├── seeds/           telecasts.csv (hand-built viewership), team_map, star_tiers
│   ├── models/
│   │   ├── staging/       clean and standardize each source
│   │   ├── intermediate/  Elo, star availability, NFL overlap
│   │   ├── marts/         fct_telecasts + game, team, network, date dimensions
│   │   └── semantic/      MetricFlow metrics
│   └── tests/           custom data tests (Elo backtest, star games, NFL overlap)
└── .github/workflows/   dbt CI
```


## References

Agha, N., & Berri, D. (2023). Demand for basketball: A comparison of the WNBA and NBA. *International Journal of Sport Finance, 18*(1), 35–44. https://doi.org/10.32731/IJSF.181.022023.03

Buraimo, B., & Simmons, R. (2015). Uncertainty of outcome or star quality? Television audience demand for English Premier League football. *International Journal of the Economics of Business, 22*(3), 449–469. https://doi.org/10.1080/13571516.2015.1010282

Cooky, C., Council, L. D., Mears, M. A., & Messner, M. A. (2021). One and done: The long eclipse of women's televised sports, 1989–2019. *Communication & Sport, 9*(3), 347–371. https://doi.org/10.1177/21674795211003524

Hausman, J. A., & Leonard, G. K. (1997). Superstars in the National Basketball Association: Economic value and policy. *Journal of Labor Economics, 15*(4), 586–624. https://doi.org/10.1086/209839

Konjer, M., Meier, H. E., & Wedeking, K. (2017). Consumer demand for telecasts of tennis matches in Germany. *Journal of Sports Economics, 18*(4), 351–375. https://doi.org/10.1177/1527002515577882

Pagels, J. (2018). Competition between sports hurts TV ratings: How to shift league calendars to optimize viewership. *Journal of Sports Analytics, 4*(3), 193–199. https://doi.org/10.3233/JSA-170117

Tainsky, S., Xu, J., & Zhou, Y. (2014). Qualifying the game uncertainty effect: A game-level analysis of NFL postseason broadcast ratings. *Journal of Sports Economics, 15*(3), 219–236. https://doi.org/10.1177/1527002512457946

---

Built by Amit Phadke. [LinkedIn](https://www.linkedin.com/in/amit-phadke12/)
