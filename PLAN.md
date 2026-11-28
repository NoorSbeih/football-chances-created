# Chances Created — build plan (prompt this file)

This is **not** a scouting tool, **not** a player-ranking site, **not** the pitchboard, the gegenpress clock, the corner study, or the luck table. It is a **study** with one claim to test.

Paste this file into this repo and tell the agent:

> Follow `PLAN.md`. Start at Phase 0. Stop after each phase and show how to run it. Inspect real StatsBomb passes, shots, and lineups before writing SQL. Do not build a scouting page or a "best creators" leaderboard as the headline.

Repo name: **`football-chances-created`**

Pitch (one paragraph): "Chances created" is the creativity number on every broadcast graphic and stats app. It counts the last pass before a shot, any shot. A corner that leads to a 30-yard hopeful strike counts the same as a cut-back for a tap-in. The pass that broke the lines one action earlier counts for nothing. This study rebuilds a full Premier League season from StatsBomb events and asks whether chances created describes creativity, and for which positions it fails worst. It compares it with stats that weight danger, credit earlier actions, and move the ball forward, and checks which of them are stable for a player and which mostly measure the teammates.

---

## Context (do not ignore)

Builder: **Noor Sbeih**, full-stack engineer moving toward data roles, with hands-on ML from FitScoop.

Where this fits:

- The **luck table** is the data engineering project: live data, cloud, dbt.
- **This** is the data science project: a claim, a method, statistics, and a model (expected threat) that is simple enough to defend line by line.
- It reuses the stack you already know from gegenpress and corner-routines (StatsBomb, DuckDB, Prefect, static Next.js), so the time goes into the analysis, not the plumbing.

It costs nothing. All data is free StatsBomb open data.

Honest baseline:

- There is no ground truth for "creativity." The study never says "this is the true creativity score." It tests **properties** a good creativity stat should have, and shows where chances created has them and where it does not.
- One season of one league is the main sample. A second league replicates it. Findings are about these seasons.
- Descriptive and comparative. The one model (expected threat) is fitted on the same open data and evaluated with cross-fitting.

---

## The claim, made testable

"Chances created is not representative of a player's creativity" becomes four questions. Each one is a section of the site.

1. **Quality.** How much of a player's chances-created count is low-quality: set pieces, hopeful crosses, shots under 0.05 xG? Does that share differ by position?
2. **Coverage.** How much of the danger a player creates never shows up in chances created, because it happened one action earlier, or the move ended without a shot?
3. **Stability.** Is a player's chances created per 90 in one half of the season a good guide to the other half, compared with the alternatives? A stat that measures a skill should be stable.
4. **Dependence.** How much of a player's chances created is explained by their **team**, and by how often their teammates choose to shoot, rather than by the player?

Then, by position: fullbacks, central midfielders, attacking midfielders, wingers, and strikers create in different ways. The expectation to test: chances created flatters crossing fullbacks and set-piece takers, and undersells deep midfielders who progress the ball.

Interview soundbite: "I took a stat everyone quotes and tested it the way you'd test any metric: is it weighted by quality, does it cover what it claims to measure, is it stable, and is it measuring the player or the team? Chances created fails two of four, and it fails worst for fullbacks."

(Fill in the real result after Phase 5. Do not keep this sentence if the data says otherwise.)

---

## How the stats connect: the creation chain

Every attacking possession is a chain. Each stat looks at a different link. Chances created only sees one.

```
   build-up          progression          entry             final pass          shot            goal
 ─────────────▶ ───────────────────▶ ──────────────▶ ───────────────────▶ ──────────▶ ─────────────▶
  xGBuildup        xT added              box entries        CHANCES CREATED     xG              goals
  (involved,       progressive passes    passes into box    (key passes)        (the shooter)   assists
   not last two)   progressive carries   final-third        xA = xG of the
                   line-breaking (360)   entries            assisted shot
                                                            
 ◀──────────────────────────── xGChain: everyone involved in the possession ────────────────────────▶
 ◀─────────────── shot-creating actions: the last two actions before the shot ──────────────▶
```

How to read it for the study:

- **Chances created vs xA:** same pass, weighted by how good the shot was. The gap is the "quality" question.
- **Chances created vs shot-creating actions:** adds the action before the key pass (the pre-assist, a dribble, a foul won). The gap is part of "coverage."
- **Chances created vs xT added:** credits any pass or carry that moves the ball somewhere more dangerous, shot or not. The gap is the rest of "coverage."
- **xGChain vs xGBuildup:** xGChain credits everyone in a dangerous possession. xGBuildup removes the key pass and the shot, so it shows players who build danger without being the last link. A deep midfielder should be high here and low on chances created.
- **Per position:** the same comparison inside each position group, because a winger and a centre-back should not be judged on one scale.

The headline chart idea: for each player, a **creation profile** across the chain (build-up, progression, entry, final pass), each as a percentile within their position. Chances created is one bar of four. Two players with the same chances created can have completely different profiles.

---

## Data scope

Confirmed on 2026-11-10 against the live StatsBomb open data:

| Sample | Role | Matches | 360 frames | Why |
|---|---|---|---|---|
| **Premier League 2015/16** (competition 2, season 27) | Main study | 380, all 20 teams | No | The only full men's league season in the open data. Every player, every position |
| **FA Women's Super League 2020/21** (competition 37, season 90) | Replication | 131, 12 teams | No | A second full league season. If the findings hold here, they are not a 2015/16 quirk |
| **FIFA World Cup 2022, Euro 2020, Euro 2024** | 360 add-on | 64 + 51 + 51 | Yes | Line-breaking passes and receiver space need freeze frames. Small samples per player, so pooled and reported separately |

Not used as samples: La Liga, Bundesliga 2023/24, and Ligue 1 seasons in the open data are one club's matches only (Barcelona, Leverkusen, PSG). A study of one team's players says nothing about a league.

Verified fields in the 2015/16 events (one real match, 3754217):

- `pass_shot_assist`, `pass_goal_assist` (True on the key pass), `pass_assisted_shot_id`, and `shot_key_pass_id` on the shot. In that match, 24 shot assists + 1 goal assist = the 25 shots that have a key pass.
- `pass_cross`, `pass_cut_back`, `pass_through_ball`, `pass_switch`, `pass_type` (Corner, Free Kick, Throw-in, Goal Kick, Kick Off, Recovery, Interception), `pass_height`, `pass_end_location`, `pass_recipient_id`.
- `possession` and `possession_team`, `play_pattern`.
- `shot_statsbomb_xg` on shots.
- Lineups: one row per player with `positions`, a list of `{position, from, to, from_period, to_period, start_reason, end_reason}`. Minutes per position come from this.

Write `docs/event-fields.md` in Phase 1 from real dumps of both leagues. Map the names you actually see.

---

## Definitions (lock with tests)

### Minutes and position

- **Minutes** per player per match from lineup `positions` intervals. A spell with `to = None` runs to the end of that period (use the last event timestamp of the period, not a fixed 45). Stoppage time counts.
- **Position group** per spell, from `config/positions.yaml`:

| Group | StatsBomb positions |
|---|---|
| `CB` | Center Back, Left Center Back, Right Center Back |
| `FB` | Left Back, Right Back, Left Wing Back, Right Wing Back |
| `DM` | Center Defensive Midfield, Left Defensive Midfield, Right Defensive Midfield |
| `CM` | Center Midfield, Left Center Midfield, Right Center Midfield, Left Midfield, Right Midfield |
| `AM` | Center Attacking Midfield, Left Attacking Midfield, Right Attacking Midfield |
| `W` | Left Wing, Right Wing |
| `ST` | Center Forward, Left Center Forward, Right Center Forward, Secondary Striker |
| `GK` | Goalkeeper (excluded from the study) |

  Check the real list in Phase 1. Wide midfielders (Left/Right Midfield) may behave like wingers in 2015/16 4-4-2s. Decide after looking at their pass maps, write the reason down, and keep it.

- **Primary position** for a player-season = the group with the most minutes. A player is in the study if they have **≥ 900 minutes** in total and **≥ 60%** of them in the primary group. Players below 60% are listed as "mixed" and left out of position comparisons.
- Every per-90 rate uses minutes in **all** positions for "overall" and minutes in the **primary group** for position comparisons. Events are attributed to the group the player was in at that moment.

### Chances created and its parts

- **Chance created (key pass):** a pass with `pass_shot_assist = True` or `pass_goal_assist = True`. This matches the broadcast and Opta-style definition: the last pass before a teammate's shot.
- **xA:** the `shot_statsbomb_xg` of the shot linked by `pass_assisted_shot_id`. Not a model, just the shot's xG credited to the passer.
- Split every key pass by:
  - **dead ball:** `pass_type` in Corner, Free Kick, Throw-in
  - **cross:** `pass_cross = True`
  - **low quality:** assisted shot xG < **0.05** (threshold in `config/study.yaml`)
  - **open play, not a cross:** everything else
- Penalties: a pass cannot assist a penalty in StatsBomb. Check that no key pass links to a `shot_type = Penalty`, and test it.

### Coverage stats

- **Shot-creating actions (SCA):** the last **two** on-ball actions by the attacking team before a shot, inside the same `possession`. Counted actions: pass (live or dead), successful dribble, foul won, a shot that leads to another shot. Carries are not counted (follow the common FBref-style convention, and say "FBref-style, not identical" on the site). A player can get both actions.
- **Pre-assist:** the SCA action immediately before the key pass, if it was by a different player.
- **xGChain:** for each possession, the total xG of all its shots. Every player with at least one on-ball event in that possession gets that total once.
- **xGBuildup:** xGChain, but a player gets nothing for a possession in which they took a shot or made the key pass. What remains is danger they helped build.
- **Progressive pass:** a completed pass that moves the ball at least **25%** of the remaining distance to the goal centre, or into the penalty box, starting outside the defensive third. Thresholds in config.
- **Box entry:** a completed pass or carry that ends inside the penalty box and starts outside it.

### Expected threat (xT)

The one model in the project. Karun Singh's grid formulation:

- 16 × 12 grid on the 120 × 80 pitch.
- From completed passes and carries, estimate per cell: probability of shooting, probability of moving, the move-transition matrix, and the average xG of a shot from that cell (from `shot_statsbomb_xg`).
- Iterate `xT = P(shot)·xG + P(move)·Σ T·xT` until the largest change is < 1e-6.
- **xT added** for a completed pass or carry = xT(end cell) − xT(start cell). Failed actions get 0 in v1 (documented; a later version can charge them).

Cross-fitting, so the model is never evaluated on the data it was fitted on: fit xT on matches in the **first half** of the season and apply it to the **second half**, and the other way round. Also fit it on the whole season once, and report that the two agree.

Write the fit in Python (numpy), with the grid and parameters in config. Store the fitted grids as a table so SQL can join them.

### 360 add-on (tournaments only)

From freeze frames on the pass event, in the attacking frame:

- **Defenders bypassed:** opponents with x between the pass start and pass end x, inside the visible area of the frame.
- **Receiver space:** distance from the pass end location to the nearest visible opponent.
- **Line-breaking pass:** defenders bypassed ≥ 2 and the pass ends in the final third.

Frames show only the area the camera saw. A defender off-frame is not "absent." Say this, and report how many passes had a usable frame.

---

## The analysis (what Phase 5 computes)

All on player-seasons that pass the minutes rule, per 90, by position group and overall.

1. **Composition of chances created.** Share that are dead ball, crosses, low quality, and open play, by position. Median xA per chance created by position.
2. **Agreement.** Spearman rank correlation between chances created per 90 and each alternative (xA, SCA, xT added, xGChain, xGBuildup, progressive passes, box entries), overall and per position. Bootstrap 95% intervals (resample players, 2,000 draws).
3. **Rank shifts.** Within each position: players in the top quartile of chances created but below the median on xT added and xA (flattered), and the reverse (hidden). Show them with their numbers, not as a verdict.
4. **Stability.** Split each player's season into odd and even matches. Correlation of the two halves for every metric, corrected with Spearman–Brown to a full-season reliability. A metric that measures a skill should be stable.
5. **Prediction, out of sample.** Does chances created in the first half of the season predict xA and assists in the second half better than xA, SCA, or xT added from the first half do?
6. **Team dependence.** For each metric, the share of variance between players that is explained by team (one-way ANOVA η², and an intraclass correlation from a random-intercept model in `statsmodels`). Then a team-adjusted chances created: divide by the team's shots per possession.
7. **Receiver dependence.** For passes into the box: how often they become a key pass, depending on who received them (the receiver's shot rate on receptions in the box). A pass to a striker who rarely shoots earns fewer chances created for the same pass.
8. **Replication.** Repeat 1, 2, 4, and 6 on WSL 2020/21. Report where the results agree and where they do not.
9. **360 add-on.** On the pooled tournaments: how many line-breaking passes become key passes, by position.

Minimum sample rules:

- A player needs ≥ 900 minutes. A position group needs ≥ 20 players to get its own correlation; smaller groups are merged with the closest group and the merge is stated.
- Every correlation shows n and its interval. No correlation is reported without one.
- Lists of named players only show players with ≥ 1,500 minutes, so a 900-minute hot streak is not presented as a finding.

What not to claim:

- "Player X is more creative than player Y." The study is about the stat, not a ranking of players.
- That xT or xGBuildup is "the right answer." They have their own blind spots (xT ignores failed actions in v1; xGBuildup rewards playing for a team that shoots a lot). The site says so.
- That one season proves a general rule. The replication section says how far it carries.

---

## Locked stack (do not re-decide)

| Layer | Choice |
|---|---|
| Language | Python 3.11+, `src/` layout, `pyproject.toml`, ruff, pytest |
| Source | StatsBomb open data via `statsbombpy`: events, lineups, 360 frames for the tournaments |
| Raw cache | Parquet under `data/raw/` (**gitignored**) |
| Warehouse | **DuckDB**, SQL in `sql/`, layers `raw` → `staging` → `marts` |
| Model | numpy for xT. `scipy` and `statsmodels` for correlations, bootstrap, and the random-intercept model. No scikit-learn needed |
| Orchestration | **Prefect 2.x**: extract → load → transform → fit xT → analyse → export |
| Serving | **No API.** JSON in `web/public/data/`. Static Next.js (App Router, TypeScript) on GitHub Pages, deployed by GitHub Actions |
| Charts | SVG only, written by hand, no chart library. Same as the other repos |
| CI | GitHub Actions: ruff, pytest, `next lint`, `next build` |

**Do not add:** a database server, a cloud warehouse (that is the luck table's job), scikit-learn or deep learning, a scraping step, player market values, scouting pages, a "best creator" leaderboard as the headline.

---

## Warehouse model (DuckDB)

```
raw.matches, raw.events, raw.lineups, raw.freeze_frames

staging.events                 typed, attacking-frame coordinates, possession id, period, timestamp
staging.player_spells          one row per player per position spell: match, from_s, to_s, group
staging.player_minutes         player × match × group → minutes
staging.key_passes             one row per key pass: passer, receiver, shot_id, xA, dead_ball, cross, low_quality
staging.shot_creating_actions  one row per (shot, action) for the last two actions
staging.possession_xg          possession → total xG, players involved, key passer, shooter
staging.progressions           completed passes and carries with start/end cells, progressive flag, box entry
staging.pass_frames            360 only: defenders bypassed, receiver space

model.xt_grid                  fold, cell_x, cell_y, xt
model.xt_actions               action id → xT added (cross-fitted)

marts.player_season            one row per player-season: minutes, primary group, every metric total and per 90
marts.player_halves            same, split into odd / even matches and into first / second half of the season
marts.position_summary         group → composition of chances created, medians, n
marts.correlations             metric pair × group → rho, ci_low, ci_high, n
marts.reliability              metric × group → split-half r, Spearman–Brown, ci, n
marts.prediction               predictor × target × group → out-of-sample rho, ci, n
marts.team_effects             metric → eta², ICC, n_teams
marts.rank_shifts              group → flattered / hidden players with their numbers
```

`CREATE OR REPLACE TABLE` everywhere. The data is about 1.3 million events for 2015/16, small for DuckDB.

---

## Repo layout

```
football-chances-created/
  PLAN.md
  README.md
  LICENSE                          MIT, Noor Sbeih
  .gitignore                       data/raw, *.duckdb, .venv, node_modules, .next, out
  pyproject.toml
  config/
    competitions.yaml              pl2015, wsl2020, wc2022, euro2020, euro2024
    positions.yaml                 StatsBomb position → group
    study.yaml                     minutes floors, xG threshold, progressive rule, xT grid, bootstrap draws
  src/chances_created/
    config.py
    extract.py                     events, lineups, frames → parquet; skip if cached
    load.py
    transform.py                   runs sql/ in order
    xt.py                          fit and apply expected threat, cross-fitted
    analysis.py                    correlations, bootstrap, reliability, prediction, team effects
    export.py                      marts → web/public/data/*.json
    flows.py
    cli.py                         `chances-created build --competition pl2015`
  sql/
    staging/01_events.sql
    staging/02_minutes.sql
    staging/03_key_passes.sql
    staging/04_sca.sql
    staging/05_possessions.sql
    staging/06_progressions.sql
    staging/07_pass_frames.sql
    marts/10_player_season.sql
    marts/11_player_halves.sql
    marts/12_position_summary.sql
  tests/
    harness.py                     tiny event and lineup builders, run the real SQL in DuckDB
    test_minutes.py
    test_key_passes.py
    test_sca.py
    test_xgchain.py
    test_xt.py
    test_analysis.py
  docs/
    event-fields.md
    findings.md                    written in Phase 5 from the real output, before the UI
  web/
  .github/workflows/ci.yml
```

---

## Tests (no network)

Hand-built events and lineups, same harness style as corner-routines:

- A player who starts at right back and moves to right wing at 60:00 gets 60 minutes in `FB` and the rest in `W`. A substitute's minutes start at the substitution time. A spell with `to = None` ends at the period's last event.
- A player with 899 minutes is excluded. A player with 60% in one group gets that group; 59% is "mixed."
- A pass with `pass_shot_assist = True` is one chance created, with the linked shot's xG as xA. A corner key pass is `dead_ball`. A key pass to a 0.03 xG shot is `low_quality`.
- No key pass links to a penalty.
- SCA: pass → dribble → shot gives the pass and the dribble one SCA each. A foul won, then a free-kick pass, then a shot gives the fouled player and the free-kick taker one each. Actions from a previous possession do not count.
- xGChain: three players in a possession that ends in a 0.3 xG shot each get 0.3. A player who touches twice still gets 0.3 once. xGBuildup gives 0 to the shooter and the key passer, 0.3 to the third.
- xT: on a toy 2 × 2 grid with known transition counts, the fitted values match a hand calculation. Values converge. A pass from a low-xT cell to a high-xT cell has positive xT added. Cross-fitting never applies a grid to the fold it was fitted on.
- Analysis: Spearman–Brown on a split-half r of 0.5 gives 0.667. The bootstrap is seeded and returns the same interval twice. A group with 19 players is merged.

If the real StatsBomb names differ, fix the mapping and update the fixture. Do not weaken a test to match a bug.

---

## UI

Static Next.js. It reads as a **study**, not a stats app.

Concept to develop with the `ui-ux-design` skill: **"the cross-examination."** The stat is in the dock. Each section is a question put to it (quality, coverage, stability, dependence), with the evidence and a verdict per position. Do not reuse the look of the other football repos.

Views:

1. **The case** (`/`): the claim in one sentence, then four sections, one per question, each with one chart and a verdict per position. The answer first, the evidence under it.
2. **By position** (`/position/[group]`): a scatter of chances created per 90 against xT added per 90 for every player in that group. Quadrants labelled ("volume without danger," "hidden creators"). The composition bar of their chances created. Hover shows the player and their minutes.
3. **Creation profile** (`/player/[id]`): for players with ≥ 1,500 minutes only. Percentiles within their position for build-up, progression, entry, and final pass, with chances created as one of four bars. Labelled as an illustration of the study, not a scouting card.
4. **Replication** (`/replication`): the same four verdicts on WSL 2020/21, side by side with the Premier League.
5. **360** (`/360`): line-breaking passes against key passes, pooled tournaments.
6. **Method** (`/method`): every definition, every threshold, the xT fit, the cross-fitting, the limitations.

JSON:

- `study.json` (verdicts, correlations, reliability, prediction, team effects, per sample)
- `positions/{sample}/{group}.json` (player points for the scatter)
- `players/{sample}/{player_id}.json` (profile, ≥ 1,500 minutes only)
- `xt/{sample}.json` (the grid, for a small heatmap on the method page)

---

## Phases (stop after each)

About 8–10 weeks at 10 hours a week, alongside applications.

### Phase 0 — scaffold (week 1)

Layout, MIT licence, `.gitignore`, `pyproject.toml`, empty package, Next.js hello page, CI, first commit.

**Done when:** CI is green on the skeleton.

### Phase 1 — extract, and write down the real fields (week 1–2)

Cache PL 2015/16 and WSL 2020/21 events and lineups. Load `raw`. Print match, event, pass, key-pass, and shot counts. Check that every shot with `shot_key_pass_id` links to exactly one pass with `pass_shot_assist` or `pass_goal_assist`. List every position name and its minutes.

Write `docs/event-fields.md` from one real match in each league.

**Done when:** the key-pass ↔ shot link is one-to-one on the whole season, and the position list is mapped in `config/positions.yaml` with a reason for each judgement call.

### Phase 2 — minutes, positions, key passes (week 3)

`player_spells`, `player_minutes`, `key_passes`, and their tests. Print the season's top 20 by chances created per 90 with their dead-ball and low-quality shares.

**Done when:** total minutes per team per match equal 11 players × match length within one minute (red cards excepted), and the top-20 list looks like players a fan would recognise.

### Phase 3 — the rest of the chain (week 4–5)

SCA, possessions, xGChain, xGBuildup, progressive passes, box entries, and their tests.

**Done when:** for each match, the sum of xGChain credited to the shooters equals the match's total shot xG, and every test passes.

### Phase 4 — expected threat (week 5–6)

`xt.py`: fit, converge, cross-fit, apply. Plot the grid as a heatmap in the method page JSON.

**Done when:** the grid rises toward the goal, the central area in front of the box is higher than the wings at the same x, and the cross-fitted grids differ from the full-season grid by less than 10% in every cell with enough actions.

### Phase 5 — the analysis, written down before the UI (week 6–7)

`analysis.py` and the analysis marts. Then write `docs/findings.md` in plain language: the answer to each of the four questions, per position, with the numbers. Rewrite the interview soundbite from the real result.

**Done when:** `findings.md` answers all four questions with intervals, and states at least one place where chances created holds up well. A study that only finds what it set out to find has not been checked.

### Phase 6 — replication and 360 (week 8)

Run the same build on WSL 2020/21. Then the pooled tournaments for the 360 section.

**Done when:** `findings.md` has a replication section that says which verdicts carried over and which did not.

### Phase 7 — the site and ship (week 9–10)

The six views. Browser check at desktop and phone width. README with the claim, the chain diagram, the method, the findings, the limitations, a GIF, and the live URL. Add to the portfolio with screenshots.

**Done when:** the live URL is in the README and CI is green.

---

## Cost

| Item | Cost |
|---|---|
| StatsBomb open data | Free |
| Compute | Your laptop. DuckDB handles 1.3M events in seconds |
| GitHub Pages | Free |
| GitHub Actions (public repo) | Free |
| **Total** | **$0** |

The only cost is time: about 80–100 hours.

---

## README outline

1. The claim in one sentence, and the live link.
2. The creation chain diagram, and where chances created sits on it.
3. The four questions and the verdict on each, by position.
4. Data: which seasons, why those, what is missing.
5. Definitions: minutes, positions, key passes, SCA, xGChain, xGBuildup, xT, the 360 measures.
6. How the comparison was made: correlations with intervals, split-half reliability, out-of-sample prediction, team effects.
7. Replication.
8. What this does not claim.
9. How to run it.

---

## Definition of done (v1)

- [x] Public repo, MIT licence, method-first README
- [x] PL 2015/16 and WSL 2020/21 built from events and lineups, minutes and positions from lineup spells
- [x] Key passes, xA, SCA, xGChain, xGBuildup, progressive passes, box entries, xT, all tested
- [x] xT cross-fitted
- [x] Four questions answered per position, with intervals, in `docs/findings.md`
- [x] Replication section
- [x] The case, positions, profiles, replication, 360, method views, with n visible
- [x] CI green
- [x] Live URL (GitHub Pages)
- [x] Added to the portfolio

---

## Agent rules while building

- First commit early. One phase at a time. Stop after each phase.
- Read real passes, shots, and lineups before writing SQL.
- Keep every threshold in `config/study.yaml` or `config/positions.yaml`. Tests read the same files.
- Every correlation ships with n and an interval. Every rate ships with its count.
- Write `findings.md` before building the UI. The UI presents the findings, it does not discover them.
- If the data does not support the claim, the site says so. Do not tune thresholds until the stat looks bad.
- Never commit Parquet, the DuckDB file, or the raw 360 dumps.
- Do not build a "most creative players" leaderboard as the headline.
- Do not copy the UI of the other football repos.

---

## Ideas for later (not v1)

- **Charge failed actions in xT** (a failed pass loses the value of the cell it started from) and see whether the position verdicts change.
- **Possession value from the luck-table warehouse:** not possible with match-level data, but the forecasting project could test whether team-level xGBuildup predicts results better than team chances created.
- **Receiver-adjusted chances created:** a model of how likely each receiver was to shoot, so a passer is not penalised for passing to a striker who rarely shoots.
- **More seasons** if StatsBomb releases another full league season.
- **A short written piece** (blog or LinkedIn post) of the findings, linking to the site. This is a take, and a take with evidence is the kind of thing that gets shared.
