# Event fields

Written from one real match in each league, then checked on the whole season. `statsbombpy` with no credentials. Lists and dicts are JSON strings in the parquet cache. Nullable bools stay booleans.

| Sample | Match | Date | Events | Columns in that file |
| --- | --- | --- | --- | --- |
| Premier League 2015/16 | `3754217`, Chelsea 2–0 Arsenal | 2015-09-19 | 3,732 | 90 |
| WSL 2020/21 | `3764234`, Aston Villa 0–2 Manchester City | 2020-09-05 | 3,758 | 91 |

`raw.events` is loaded with `union_by_name=true`, so the table has 119 columns. A column that one match never uses is null there. This file does not treat one match's counts as the season's.

## What the cache stores

`sb.events(match_id)` with the default `flatten_attrs=True`. `location` in DuckDB is the string `[85.9, 35.9]`, not two numeric columns.

Lineups are one row per player, with `team_id`, `team_name`, and `positions` as a JSON list of spells. `cards` is a JSON list too.

## Names the study uses

Checked on Chelsea–Arsenal unless a WSL row is named.

| Column | This match | Notes |
| --- | --- | --- |
| `type` | `Pass` | 1,046 passes, 33 shots, 814 carries. WSL match: 1,026 passes, 24 shots. |
| `id` | `ca8ca21a-6bf5-4e8d-b9fe-11aec9ed6e73` | Event UUID. The key-pass link uses this, not `index`. |
| `pass_shot_assist` | `true` or null | Never `false` in the Chelsea match (24 true). |
| `pass_goal_assist` | `true` or null | One true in the Chelsea match. Not set on the same pass as `pass_shot_assist`. |
| `pass_assisted_shot_id` | the shot UUID | Set on all 25 key passes in the Chelsea match. |
| `shot_key_pass_id` | the pass UUID | Set on 25 of 33 shots. The other 8 shots have no key pass. |
| `shot_statsbomb_xg` | `0.19744614` | On the shot, not the pass. |
| `shot_type` | `Open Play`, `Free Kick` | No `Penalty` in this match. |
| `pass_type` | null on 867 of 1,046 | Also `Recovery`, `Throw-in`, `Free Kick`, `Goal Kick`, `Corner`, `Interception`, `Kick Off`. Same set in the WSL match. |
| `pass_cross` | `true` | Chloe Kelly's key pass in the WSL match. Null when it is not a cross. |
| `pass_height` | `Ground Pass`, `High Pass`, `Low Pass` | Filled on every pass in the Chelsea match. |
| `pass_end_location` | `[114.5, 44.8]` | JSON `[x, y]`. |
| `location` | `[85.9, 35.9]` | JSON `[x, y]` for the event. Shot median x is 104.6 in the Premier League and 105.8 in the WSL, so the stored frame already attacks towards x = 120. |
| `play_pattern` | `From Free Kick` | Also `Regular Play`, `From Throw In`, `From Goal Kick`, `From Corner`, `From Kick Off`, `From Counter`, `From Keeper`, `Other`. |
| `possession`, `possession_team` | present | Team name is the string, `possession_team_id` is separate. |
| `timestamp` | `00:48:38.326` | Clock from the start of the period. Period 1 in the Chelsea match ends at 48:38. Period 2 ends at 50:38. |
| `minute`, `second` | `48`, `38` | Broadcast clock. Period 2 starts at minute 45, so it overlaps the first-half stoppage minutes. |
| `period` | `1` or `2` | Both league seasons. Period 5 would be a shootout and is ignored for minutes. |

`pass_cut_back`, `pass_through_ball`, `pass_switch`, and `pass_recipient_id` are columns on these matches. They are not counted above because the key-pass check does not use them.

## Key pass ↔ shot

A key pass is `pass_shot_assist` or `pass_goal_assist`. On both full seasons the link is one-to-one, including `pass_assisted_shot_id` pointing back at the shot, and no key pass is attached to a penalty.

| Season | Passes | Key passes | Shots | Shots with a key pass |
| --- | --- | --- | --- | --- |
| Premier League 2015/16 | 368,619 | 7,175 | 9,908 | 7,175 |
| WSL 2020/21 | 121,382 | 2,214 | 3,248 | 2,214 |

Chelsea–Arsenal example: Fàbregas, `pass_type` Free Kick, `pass_goal_assist` true, `pass_assisted_shot_id` `a9494c8c-9355-42c5-a020-dcc392b465f0`. That shot is Zouma, `shot_type` Open Play, `shot_statsbomb_xg` 0.197, `shot_key_pass_id` equal to the pass.

WSL example: Chloe Kelly, `pass_cross` true, `pass_shot_assist` true, from `[112.4, 20.5]` to `[107.9, 38.4]`.

A completed dribble is `dribble_outcome = Complete` (8,050 of 13,721 dribbles in the Premier League). A foul won and the free kick that follows are never the same possession (0 of 7,611 pairs), so the foul is not a shot-creating action for that kick. 91 open-play shots sit on the other team's possession number, after a turnover that StatsBomb did not renumber; those shots are credited to the shooter's team.

## Lineups and minutes

A spell looks like this (Begović, whole match):

```json
{"position_id": 1, "position": "Goalkeeper", "from": "00:00", "to": null, "from_period": 1, "to_period": null, "start_reason": "Starting XI", "end_reason": "Final Whistle"}
```

`from` and `to` are broadcast clocks (`91:05` means minute 91), not the period `timestamp`. A null `to` runs to the last event of the last period, so stoppage counts. The same shape is in the WSL file (Ellie Roebuck, `00:00` to null).

Sum of spell minutes against 22 players times the match length:

| Season | Spell minutes | 22 × match length | Ratio | Spell lists reordered |
| --- | --- | --- | --- | --- |
| Premier League 2015/16 | 806,269 | 806,079 | 1.0002 | 3 |
| WSL 2020/21 | 279,185 | 279,136 | 1.000 | 0 |

The three reordered lists are all in Chelsea–Arsenal. Özil, Ramsey, and Gabriel have a tactical shift stored as period 2 `45:12` then period 1 `47:40`. The events put `47:40` in first-half stoppage and `45:12` twelve seconds into the second half. The position order in the list is kept; the clocks are sorted into match order. See `ordered_intervals`.

The warehouse then cuts a player at a substitution or a sending-off. The lineup sometimes continues them anyway: a half-time substitution stored again as a tactical shift, or a return from treatment that is also the moment they are replaced. A player who goes off for treatment and comes back keeps the minutes in between. One spell ends `Player Off (Permanent)` (Fernando, Manchester City), and that team finished with 10. The ratio above is the raw spell sum, before that cut.

## Position names and minutes

Every name below appeared, except Secondary Striker, which is in the map so a later season is not an unknown name. Minutes are the sum of spells, to the nearest minute, and are not filtered by the 900-minute rule.

| Group | Position | Premier League | WSL |
| --- | --- | --- | --- |
| CB | Left Center Back | 73,338 | 25,314 |
| CB | Right Center Back | 73,322 | 25,327 |
| CB | Center Back | 3,245 | 3,544 |
| FB | Right Back | 70,096 | 21,955 |
| FB | Left Back | 70,014 | 21,957 |
| FB | Left Wing Back | 3,245 | 3,490 |
| FB | Right Wing Back | 3,245 | 3,451 |
| DM | Right Defensive Midfield | 38,036 | 9,331 |
| DM | Left Defensive Midfield | 37,768 | 9,421 |
| DM | Center Defensive Midfield | 16,550 | 12,843 |
| CM | Right Center Midfield | 35,695 | 16,295 |
| CM | Left Center Midfield | 35,691 | 16,118 |
| CM | Center Midfield | 103 | 511 |
| AM | Center Attacking Midfield | 44,654 | 9,476 |
| AM | Right Attacking Midfield | 1,252 | 532 |
| AM | Left Attacking Midfield | 1,239 | 528 |
| W | Right Wing | 43,255 | 16,955 |
| W | Left Wing | 43,196 | 17,116 |
| W | Left Midfield | 25,337 | 5,057 |
| W | Right Midfield | 25,104 | 5,034 |
| ST | Center Forward | 57,115 | 21,211 |
| ST | Left Center Forward | 15,791 | 4,167 |
| ST | Right Center Forward | 15,699 | 4,181 |
| ST | Secondary Striker | 0 | 0 |
| GK | Goalkeeper | 73,282 | 25,376 |

Left Midfield and Right Midfield are in `W`. In the Premier League their passes start where wingers' passes start, not where central midfielders' passes start (median x about 77 against 63, and a wide share of about 0.62 against 0.36). The numbers are in `config/positions.yaml`. In the WSL those two names are as wide as the wingers and about ten yards deeper. Both seasons use this one mapping.
