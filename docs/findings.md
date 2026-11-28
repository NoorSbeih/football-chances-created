# Findings, Premier League 2015/16

Chances created is the last pass before a shot. This note says what that count does, and does not do, in this one season. It is about the stat. It is not a ranking of players.

The season is 380 matches. A player is in the study with at least 900 outfield minutes: 305 players. Sixty-six of them spent under 60% of those minutes in one position group, so they are in the overall numbers and out of the position splits. Rates are per 90. Overall rates use every outfield minute. A position rate uses the minutes and the events from spells in the player's primary group. Every correlation is Spearman, with a 95% interval from 2,000 resamples of players.

Two groups were too small for their own correlation. Six players were central midfielders and six were attacking midfielders. A group under 20 is merged with the larger adjacent group. Central midfielders join the 27 defensive midfielders. Attacking midfielders join the 54 wingers. The merge is only for the correlations, the reliability, and the prediction. The composition below is still shown for each group on its own.

## Quality

A chance is not the same kind of pass in every position. Shares can overlap: a cross can also be a shot under 0.05 xG. Open play means the pass was neither a dead ball nor a cross. The median xA is the xG of the typical chance.

| Group | Players | Chances | Dead ball | Cross | Under 0.05 xG | Open play | Median xA |
|---|---:|---:|---:|---:|---:|---:|---:|
| Centre-backs | 59 | 235 | 9% | 7% | 48% | 84% | 0.052 |
| Fullbacks | 54 | 944 | 14% | 39% | 42% | 48% | 0.059 |
| Defensive midfielders | 27 | 280 | 18% | 9% | 61% | 77% | 0.036 |
| Central midfielders | 6 | 91 | 19% | 9% | 55% | 75% | 0.042 |
| Attacking midfielders | 6 | 289 | 30% | 14% | 35% | 59% | 0.066 |
| Wingers | 54 | 1,611 | 20% | 25% | 39% | 58% | 0.065 |
| Strikers | 33 | 669 | 0.3% | 10% | 47% | 90% | 0.055 |

Fullbacks are the cross-heavy group: 39% of their chances are crosses, and under half are open play. Defensive midfielders are the low-quality group: 61% of their chances assist a shot under 0.05 xG, and the typical chance is worth 0.036 xG. Strikers' chances are almost all open play. Wingers produce the most chances and a higher typical xA than fullbacks.

Weighting the same pass by the shot's xG barely changes the order of players. Chances created per 90 and xA per 90 correlate 0.93 (0.91 to 0.95, n=305). Inside each position the agreement stays high: centre-backs 0.75 (0.59 to 0.86, n=59), fullbacks 0.84 (0.75 to 0.90, n=54), defensive and central midfielders 0.80 (0.54 to 0.93, n=33), attacking midfielders and wingers 0.86 (0.75 to 0.92, n=60), strikers 0.78 (0.55 to 0.90, n=33). The count and the quality-weighted count describe the same players. The position difference is in what the chances are made of.

## Coverage

Chances created only sees the last pass. The alternatives see earlier links.

Against chances created per 90, all 305 players:

| Alternative | Correlation | Interval |
|---|---:|---:|
| Shot-creating actions | 0.96 | 0.94 to 0.97 |
| xA | 0.93 | 0.91 to 0.95 |
| Box entries | 0.87 | 0.83 to 0.90 |
| xGChain | 0.71 | 0.65 to 0.77 |
| xT added | 0.66 | 0.58 to 0.73 |
| Progressive passes | 0.49 | 0.40 to 0.57 |
| xGBuildup | 0.24 | 0.13 to 0.34 |

Shot-creating actions are the last two actions before the shot, so they move with chances created. xGBuildup is the shot's xG for everyone in the possession except the shooter and the key passer. That is the part chances created cannot see, and the correlation is 0.24.

The same gap shows up in the levels. The median player, per 90 in their own group: wingers 1.44 chances created and 0.30 xGBuildup; fullbacks 0.63 and 0.36; defensive midfielders 0.43 and 0.37; centre-backs 0.13 and 0.26. Fullbacks and defensive midfielders build as much possession xG as wingers and appear in far fewer chances created.

Inside the positions, xGBuildup against chances created is 0.36 for fullbacks (0.09 to 0.58, n=54), 0.57 for attacking midfielders and wingers (0.34 to 0.74, n=60), 0.21 for defensive and central midfielders (−0.18 to 0.54, n=33), 0.14 for centre-backs (−0.13 to 0.41, n=59), and 0.04 for strikers (−0.29 to 0.34, n=33). For centre-backs, midfielders, and strikers the interval includes no relationship.

xT added, which credits a completed pass or carry that moves the ball somewhere more valuable even when nobody shoots, agrees with chances created for fullbacks (0.85, 0.73 to 0.91) and for attacking midfielders and wingers (0.74, 0.56 to 0.85). For strikers it does not: 0.10 (−0.24 to 0.41, n=33). Strikers' chances created are the final pass. Their movement of the ball is a different job.

## Stability

Odd and even matches are each player's own games, in date order. The correlation of the two halves is then stretched to a full season with the Spearman–Brown correction. A skill should survive that.

Chances created does, across the whole league: split-half 0.82, corrected 0.90 (0.87 to 0.92, n=305). xT added is 0.92 (0.90 to 0.94) and progressive passes are 0.94 (0.92 to 0.95). xA is a little lower, 0.84 (0.80 to 0.87), which fits a count that depends on a shot actually arriving.

It does not survive inside every position.

| Group | Chances created | xA | xT added | Progressive passes | n |
|---|---:|---:|---:|---:|---:|
| Centre-backs | 0.31 (−0.18 to 0.61) | 0.27 (−0.23 to 0.58) | 0.70 (0.48 to 0.84) | 0.76 (0.57 to 0.87) | 59 |
| Fullbacks | 0.64 (0.31 to 0.82) | 0.30 (−0.16 to 0.59) | 0.76 (0.53 to 0.88) | 0.83 (0.69 to 0.91) | 54 |
| Defensive and central midfielders | 0.53 (0.06 to 0.77) | 0.56 (−0.03 to 0.82) | 0.81 (0.53 to 0.94) | 0.84 (0.65 to 0.92) | 33 |
| Attacking midfielders and wingers | 0.82 (0.69 to 0.90) | 0.73 (0.53 to 0.84) | 0.82 (0.68 to 0.89) | 0.90 (0.83 to 0.94) | 60 |
| Strikers | 0.49 (−0.07 to 0.77) | 0.41 (−0.18 to 0.72) | 0.70 (0.39 to 0.85) | 0.82 (0.61 to 0.94) | 33 |

For centre-backs the interval on chances created runs from a negative number to 0.61. A centre-back's chances created in one half of his matches is not a guide to the other half. His progressive passes and his xT added are. Fullbacks sit in between: chances created is positive, and weaker than progressive passes. For wide attackers, chances created is as stable as xT added.

The same split, used as a prediction: the first half of the league calendar, then the second. Among 296 players who played in both halves, first-half chances created predicts second-half xA at 0.72 (0.66 to 0.77). First-half xA predicts it at 0.71 (0.64 to 0.76). First-half shot-creating actions predict it at 0.76 (0.71 to 0.81). First-half xT added predicts it at 0.55 (0.46 to 0.64). The intervals for chances created, xA, and shot-creating actions overlap. In this season the count is about as good a guide to later xA as xA itself is, and the action before the key pass has the highest point estimate.

For assists the same four predictors land at 0.48 (0.39 to 0.56), 0.47 (0.38 to 0.56), 0.52 (0.43 to 0.60), and 0.35 (0.24 to 0.46). Assists are rare, and the intervals overlap. Inside centre-backs and strikers, none of the four first-half numbers predicts second-half xA: every interval includes zero.

## Dependence

Very little of chances created is the team. Across 305 players and 20 clubs, a one-way ANOVA puts 5.3% of the variance between teams (η² = 0.053). A random-intercept model gives an intraclass correlation of 0.024. xA is similar (η² 0.075, ICC 0.016). Dividing a player's chances created per 90 by his team's shots per possession takes the η² down to 0.009.

xGBuildup is the opposite. η² is 0.520 and the ICC is 0.499. About half of that number is which team the player was on. xGChain is close behind (η² 0.369, ICC 0.338). The stat that removes the final pass is the one that picks up the team.

The receiver is a different dependence, and it is real. Of completed passes into the penalty box, the chance it becomes a key pass rises with how often that receiver shoots later in the same possession. Receivers need at least 20 such receptions, which leaves 164 of them and 7,571 passes. The correlation between the receiver's shot rate and the pass being a key pass is 0.21 (0.18 to 0.23). Split into three equal groups of receivers:

| Receiver's shot rate | Receivers | Passes | Become a key pass |
|---|---:|---:|---:|
| Low, about 24% | 55 | 2,266 | 23% |
| Middle, about 39% | 54 | 2,462 | 38% |
| High, about 55% | 55 | 2,843 | 53% |

A pass into the box to a receiver who shoots is more than twice as likely to be counted. The passer did not take a different kind of pass. The receiver finished it, or did not.

## The rank check

Within each position of at least 20 players, the rule for a flattered player was: top quarter of chances created per 90, and below the median on both xT added and xA. The reverse, a hidden player, was below the median on chances created and in the top quarter on both of the others. Names would have needed 1,500 minutes.

No player in centre-back, fullback, defensive midfield, winger, or striker met either rule. Chances created, xA, and xT added move together enough, inside a position, that the high-volume and low-danger combination does not occur. The position difference is in the mix of the chances and in the build-up the count never sees, not in a list of players the count has mis-ordered.

## Where it holds up

Three places, in this season.

It agrees with xA. Weighting the shot does not produce a different ranking. The failure on quality is that a fullback's chance is often a cross and a defensive midfielder's chance is usually a poor shot, not that the count and the xG disagree about who created more of them.

It is stable for the league as a whole, and for attacking midfielders and wingers. A wide attacker's chances created in one half of his matches agrees with the other half at 0.82 (0.69 to 0.90).

It is mostly the player, not the club. Two to five percent of the variance sits between teams. xGBuildup, which is easy to treat as the deeper measure of creativity, is about half team.

Soundbite, from the Premier League season: chances created agrees with the quality of the same pass, stays put for wide attackers, and in that league is mostly the player rather than the team. It misses some of the danger built earlier, it is unstable for centre-backs there, and a pass into the box is counted or not depending on whether the receiver shoots. The WSL section below keeps the first and the last of those, and drops the team sentence.

## What this season does not support

The count does not describe centre-backs. Their chances created are unstable, and they have no reliable link to xGBuildup. It is a weak description of strikers' movement of the ball: the link to xT added is 0.10 and the interval includes zero. It depends on the receiver. And the first half of the season does not separate chances created from xA as a predictor of the second half.

Fullbacks are the group whose chances are crosses. They are not the group where the stat falls apart. Centre-backs are.

Expected threat charges a failed pass as zero in the chance of moving or shooting, and a failed pass still adds nothing to the player. Three wide cells in the Premier League grid differ from the full-season grid by 11 to 13 percent, above the 10 percent bar the fit was held to. xGBuildup rewards a team that shoots. None of these numbers is a creativity score.

## Replication, WSL 2020/21

131 matches, 12 teams. The same rules: 900 minutes, 60% in one group, the same correlations. 138 players clear the minutes. 41 are mixed and stay out of the position splits. Only centre-backs (25) and fullbacks (24) are large enough for their own correlation. Defensive midfielders (10) are merged with fullbacks. Central midfielders (5), the one attacking midfielder, wingers (18), and strikers (14) collapse into one attacking group. Composition below is still each group on its own. The position correlations are coarser than the Premier League's, and they are not compared group-for-group except for centre-backs and the league overall.

The expected-threat grid still rises toward the goal (0.004, 0.010, 0.035 by third) and the centre in front of the box is still higher than the wings (0.034 against 0.022). The half-season grids do not hold the 10 percent bar: 72 of 190 cells with enough actions differ by more than 10 percent, the largest by 21.5 percent. A 131-match season does not pin the surface down the way 380 matches did.

**Carried over.**

Chances created and xA still rank the same players: 0.93 (0.90 to 0.95, n=138), the same figure as the Premier League. Shot-creating actions are 0.95 (0.92 to 0.96). Box entries are 0.85 (0.78 to 0.90). xT added is 0.66 (0.54 to 0.75). Progressive passes are 0.51 (0.37 to 0.63). Those five sit on top of the Premier League intervals.

League-wide stability carries. Odd against even, corrected, is 0.84 (0.76 to 0.89, n=138), against 0.90 in the Premier League. The attacking group, broad as it is, is 0.88 (0.74 to 0.94, n=38).

Strikers' chances are still open play: 83%, and none of them are dead balls (161 chances, 14 players). In the Premier League that was 90% and 0.3%.

A pass into the box still depends on the receiver. Among 53 receivers with at least 20 box receptions (2,073 passes), the low group becomes a key pass 26% of the time, the middle 39%, the high 53%. The Premier League was 23%, 38%, and 53%. The correlation is 0.15 (0.10 to 0.19).

**Did not carry.**

The team sentence does not. In the Premier League, 5% of chances created sat between clubs (η² 0.053, ICC 0.024, 20 teams). In this league it is 31% (η² 0.314, ICC 0.265, 12 teams). xA and shot-creating actions move with it (η² 0.35 and 0.38). xGBuildup is still the most team-bound number in both seasons, and here it is extreme: η² 0.833, ICC 0.830. Dividing chances created per 90 by the team's shots per possession brings the ANOVA share down to 0.033. The random-intercept fit on that adjusted rate did not agree with the ANOVA, so that ICC is not reported.

Build-up is less invisible. Chances created against xGBuildup is 0.49 (0.35 to 0.62), against 0.24 (0.13 to 0.34) in the Premier League. The intervals do not overlap. It is still the weakest of the seven alternatives, and it is not the near-split the men's season showed. For centre-backs the link is 0.51 (0.15 to 0.76, n=25), where the Premier League interval included zero.

Centre-back instability does not repeat as a clear result. Corrected reliability is 0.61 (0.04 to 0.88, n=25). The interval is too wide to say the stat fails, and too wide to say it holds. Their xGBuildup reliability is 0.91 (0.80 to 0.95). The Premier League finding was that chances created was the unstable one and progression was not. Only the second half of that is clear here.

Fullbacks are not the cross group in the same way. Their chances are 31% crosses and 32% dead balls, and 41% open play (24 players, 278 chances). Wingers cross as often (35%) and are less dead-ball (11%). In the Premier League the fullback signature was the cross (39%, against 25% for wingers) and dead balls were 14%. What carries is that fullbacks' chances are the least open-play. What changes is that the rest of them are set pieces as much as crosses.

Defensive midfielders are still on the lower-quality side (45% under 0.05 xG, median xA 0.054, 10 players), and wingers are the higher-quality side (27% under 0.05 xG, median xA 0.085). The Premier League gap was wider: 61% and 0.036 xG for defensive midfielders. Ten players is a thin group.

No player in a group of 20 or more met the flattered or hidden rule here either. That check had little room to find anyone, because most positions were merged before it ran.

## Line-breaking passes, 360

World Cup 2022 (64 matches), Euro 2020 (51), and Euro 2024 (51), pooled. A tournament does not give a player 900 minutes, so this is a count of passes, not a player-season correlation, and it is not mixed into the league results.

A line-breaking pass is a completed pass that bypasses at least two opponents and ends in the final third (x ≥ 80 on the 120-yard pitch). An opponent counts when their x sits strictly between the pass start and the pass end and they appear in the freeze frame, including the goalkeeper. Teammates and the passer do not count. A player the camera did not see is not treated as absent.

147,507 completed passes. 125,022 of them had a freeze frame. 232 of those had no lineup spell and stay out of the position split. 4,958 were goalkeeper passes and stay out too. 119,832 outfield passes remain.

Of those, 20,968 were line-breaking, and 1,714 became a chance created: 8.2%. Other completed passes that ended in the final third without breaking a line became a chance created 7.9% of the time (737 of 9,299). The three tournaments agree: 8.0% against 7.4% at the World Cup, 8.1% against 8.2% at Euro 2020, 8.4% against 8.3% at Euro 2024.

The position of the passer moves the rate. Centre-backs 3.5% (109 of 3,073), fullbacks 7.4% (358 of 4,847), defensive midfielders 5.9% (236 of 4,006), central midfielders 8.3% (197 of 2,385), attacking midfielders 10.9% (166 of 1,516), wingers 12.3% (409 of 3,329), strikers 13.2% (239 of 1,812). The passes that reached the final third without breaking a line follow the same order, from 4.1% for centre-backs to 12.8% for strikers.

The receiver of a line-breaking pass is 9.5 yards from the nearest visible opponent. The receiver of another final-third pass is 7.9 yards away. Breaking the line does not find a closer shot, and it does not make the pass the last one before a shot. Ending in the final third, and who plays the pass, already account for the chance.
