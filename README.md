# Chances created

Chances created counts the last pass before a shot. This study rebuilds Premier League 2015/16 from StatsBomb open data and tests whether that count describes creativity, and for which positions it fails.

Read it at [noorsbeih.github.io/football-chances-created](https://noorsbeih.github.io/football-chances-created/). The written answers, with every interval, are in [docs/findings.md](docs/findings.md).

![The case, the fullbacks chart, a player profile, and the replication](docs/site.gif)

Built by Noor Sbeih. MIT licence. The data is free.

## The chain

Chances created only sees the last pass.

```
   build-up          progression          entry             final pass          shot
 ─────────────▶ ───────────────────▶ ──────────────▶ ───────────────────▶ ──────────▶
  xGBuildup        progressive passes    box entries        CHANCES CREATED     xG
  (involved,       xT added              passes into box    xA = xG of the
   not last two)                                              assisted shot
```

xGChain credits everyone in the possession. Shot-creating actions are the last two actions before the shot.

## The four questions

Premier League 2015/16, 380 matches, 305 players with at least 900 minutes. The short version:

1. **Quality.** Chances created and xA correlate 0.93 (0.91 to 0.95). Weighting the shot does not change who created more. The difference is what the chances are made of: fullbacks' chances are crosses (39%), defensive midfielders' chances are usually a shot under 0.05 xG (61%).
2. **Coverage.** Shot-creating actions move with the count (0.96). xGBuildup, the danger built by everyone except the shooter and the key passer, does not (0.24, 0.13 to 0.34). Fullbacks and defensive midfielders build as much possession xG as wingers and appear in far fewer chances created.
3. **Stability.** Across the league the count is stable (split-half 0.82, corrected 0.90). For centre-backs the interval includes no relationship. For wide attackers it is as stable as xT added.
4. **Dependence.** In this league, 5% of chances created sits between clubs. About half of xGBuildup does. A pass into the box is more than twice as likely to be counted when the receiver is someone who shoots.

The count agrees with the quality of the same pass, stays put for wide attackers, and in the Premier League is mostly the player rather than the team. It misses danger built earlier, it is unstable for centre-backs there, and a pass into the box is counted or not depending on whether the receiver shoots.

## Replication

Women's Super League 2020/21, 131 matches, 138 players. The agreement with xA carries (0.93). League-wide stability carries. The receiver effect carries (26%, 39%, 53% against 23%, 38%, 53%). The team sentence does not: 31% of chances created sits between the 12 clubs. The gap to xGBuildup is smaller, and centre-back instability is too wide an interval to call.

## Line-breaking passes

World Cup 2022, Euro 2020, and Euro 2024, 166 matches, pooled. 125,022 of 147,507 completed passes had a freeze frame. A completed pass that bypasses at least two opponents and ends in the final third becomes a chance created 8.2% of the time (1,714 of 20,968). Other completed passes that end in the final third do it 7.9% of the time (737 of 9,299). Breaking the line does not make the pass the last one before a shot. Who plays it matters more: centre-backs 3.5%, strikers 13.2%.

## Data

| Sample | Role | Why |
|---|---|---|
| Premier League 2015/16 | Main study | The only full men's league season in the open data |
| FA Women's Super League 2020/21 | Replication | A second full league season |
| World Cup 2022, Euro 2020, Euro 2024 | 360 add-on, pooled | Freeze frames, for line-breaking passes. Not mixed into the league results |

La Liga, the Bundesliga, and Ligue 1 seasons in the open data are one club's matches, so they are not used.

## What this does not claim

It does not say that one player is more creative than another. It does not say that xT or xGBuildup is the right creativity stat. xT charges a failed action as zero. xGBuildup rewards a team that shoots. One season does not prove a general rule.

Definitions, thresholds, the cross-fit, and the limitations are on the method page and in [PLAN.md](PLAN.md).

## How to run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
chances-created build --competition pl2015
chances-created build --competition wsl2020
pytest
cd web
npm ci
npm run dev
```

On Windows, activate with `.venv\Scripts\Activate.ps1`.

The build downloads the season, loads DuckDB, and writes minutes, key passes, the rest of the chain, the expected-threat grid, the analysis, and `web/public/data/`. A later build prints `cache hit, skipped HTTP`. Parquet and `data/chances_created.duckdb` are gitignored. `chances-created export --competition pl2015` rewrites the JSON from a warehouse that is already built.

```bash
ruff check .
ruff format --check .
pytest
cd web
npm run lint
npm run build
```

`npm run lint` calls ESLint. Next.js 16 removed `next lint`. `npm run build` writes a static site to `web/out`.
