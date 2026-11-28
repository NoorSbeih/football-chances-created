import Link from "next/link";

import { IntervalChart, PairChart } from "@/components/charts";
import { count, includesZero, interval, num, pct, shareGap } from "@/lib/format";
import { COVERAGE_ORDER, TEAM_CHART, groupLabel, groupShort, metricLabel } from "@/lib/labels";
import { correlation, highestShare, reliability, teamEffect } from "@/lib/select";
import type { Sample, Thresholds } from "@/lib/types";

export function SampleStory({ sample, thresholds }: { sample: Sample; thresholds: Thresholds }) {
  return (
    <>
      <p className="measure status">
        {count(sample.players_in_study)} players with at least {count(thresholds.minutes_floor)}{" "}
        minutes. {count(sample.mixed)} of them spent under{" "}
        {pct(thresholds.primary_share)} of those minutes in one position, so they stay in the
        overall numbers and out of the position splits. Rates are per 90. Every correlation is
        Spearman, with a 95% interval from {count(thresholds.bootstrap_draws)} resamples of players.
      </p>
      <Quality sample={sample} thresholds={thresholds} />
      <Coverage sample={sample} />
      <Stability sample={sample} thresholds={thresholds} />
      <Dependence sample={sample} thresholds={thresholds} />
      <RankCheck sample={sample} thresholds={thresholds} />
    </>
  );
}

function joinLabels(labels: string[]): string {
  if (labels.length <= 1) return labels[0] ?? "";
  const rest = labels.slice(1).map((label) => label.toLowerCase());
  if (rest.length === 1) return `${labels[0]} and ${rest[0]}`;
  return `${labels[0]}, ${rest.slice(0, -1).join(", ")}, and ${rest[rest.length - 1]}`;
}

function Quality({ sample, thresholds }: { sample: Sample; thresholds: Thresholds }) {
  const xa = correlation(sample, "overall", "xa");
  const cross = highestShare(sample, "cross_share");
  const low = highestShare(sample, "low_quality_share");
  const open = highestShare(sample, "open_play_share");
  return (
    <section className="question" id="quality">
      <p className="index">01 · Quality</p>
      <h2>What are the chances made of?</h2>
      <p className="measure verdict">
        {xa
          ? `Chances created and xA correlate ${num(xa.rho)} (${interval(xa.ci_low, xa.ci_high)}, n=${count(xa.n)}). Weighting the same pass by the shot does not produce a different order of players.`
          : "The correlation with xA is not in this export."}{" "}
        {cross
          ? `${cross.label} have the highest share of chances that are crosses (${pct(cross.cross_share)}, ${count(cross.chances)} chances).`
          : null}{" "}
        {low
          ? `${low.label} have the highest share under ${thresholds.low_quality_xg} xG (${pct(low.low_quality_share)}).`
          : null}{" "}
        {open ? `${open.label} are the most often open play (${pct(open.open_play_share)}).` : null}
      </p>
      <figure className="figure">
        <PairChart
          primary="Dead ball or cross"
          secondary={`Shot under ${thresholds.low_quality_xg} xG`}
          rows={sample.groups.map((group) => ({
            label: group.label,
            primary: shareGap(group.open_play_share),
            secondary: group.low_quality_share,
          }))}
        />
        <figcaption>
          Dead ball or cross is the share that is not open play. A cross can also be a shot under{" "}
          {thresholds.low_quality_xg} xG, so the two bars are not a split of the same chances. Open
          play means the pass was neither a dead ball nor a cross.
        </figcaption>
      </figure>
      <details>
        <summary>Numbers</summary>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Group</th>
                <th>Players</th>
                <th>Chances</th>
                <th>Dead ball</th>
                <th>Cross</th>
                <th>Under {thresholds.low_quality_xg} xG</th>
                <th>Open play</th>
                <th>Median xA</th>
              </tr>
            </thead>
            <tbody>
              {sample.groups.map((group) => (
                <tr key={group.key}>
                  <td>
                    <Link href={`/position/${sample.key}/${group.key}`}>{group.label}</Link>
                  </td>
                  <td>{count(group.players)}</td>
                  <td>{count(group.chances)}</td>
                  <td>{pct(group.dead_ball_share)}</td>
                  <td>{pct(group.cross_share)}</td>
                  <td>{pct(group.low_quality_share)}</td>
                  <td>{pct(group.open_play_share)}</td>
                  <td>{num(group.median_xa, 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}

function Coverage({ sample }: { sample: Sample }) {
  const rows = COVERAGE_ORDER.map((metric) => correlation(sample, "overall", metric)).filter(
    (row) => row !== undefined,
  );
  const ranked = [...rows].filter((row) => row.rho !== null).sort((left, right) => (right.rho ?? 0) - (left.rho ?? 0));
  const closest = ranked[0];
  const furthest = ranked[ranked.length - 1];
  return (
    <section className="question" id="coverage">
      <p className="index">02 · Coverage</p>
      <h2>What does the count never see?</h2>
      <p className="measure verdict">
        {closest && furthest
          ? `The closest is ${metricLabel(closest.metric).toLowerCase()} (${num(closest.rho)}, ${interval(closest.ci_low, closest.ci_high)}, n=${count(closest.n)}). The furthest is ${metricLabel(furthest.metric)} (${num(furthest.rho)}, ${interval(furthest.ci_low, furthest.ci_high)}, n=${count(furthest.n)}).`
          : "The coverage correlations are not in this export."}{" "}
        xGBuildup is the shot’s xG for everyone in the possession except the shooter and the key
        passer. That is the part chances created cannot see.
      </p>
      <figure className="figure">
        <IntervalChart
          rows={rows.map((row) => ({
            label: metricLabel(row.metric),
            value: row.rho,
            low: row.ci_low,
            high: row.ci_high,
          }))}
        />
        <figcaption>
          Spearman correlation with chances created per 90, all players in the study. The bar is the
          correlation. The line is the 95% interval.
        </figcaption>
      </figure>
      <details>
        <summary>Numbers, including inside positions</summary>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Group</th>
                <th>Alternative</th>
                <th>Correlation</th>
                <th>Interval</th>
                <th>n</th>
              </tr>
            </thead>
            <tbody>
              {sample.correlations.map((row) => (
                <tr key={`${row.group_key}-${row.metric}`}>
                  <td>{groupLabel(row.group_key)}</td>
                  <td>{metricLabel(row.metric)}</td>
                  <td>{num(row.rho)}</td>
                  <td>{interval(row.ci_low, row.ci_high)}</td>
                  <td>{count(row.n)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}

function Stability({ sample, thresholds }: { sample: Sample; thresholds: Thresholds }) {
  const rows = sample.reliability.filter((row) => row.metric === "chances_created");
  const overall = reliability(sample, "overall", "chances_created");
  const positions = rows.filter((row) => row.group_key !== "overall");
  const unstable = positions.filter((row) => includesZero(row.ci_low, row.ci_high));
  const predictors = ["chances_created", "xa", "sca", "xt_added"];
  return (
    <section className="question" id="stability">
      <p className="index">03 · Stability</p>
      <h2>Does one half of the season predict the other?</h2>
      <p className="measure verdict">
        {overall
          ? `Across the league, odd matches against even matches, corrected to a full season, chances created is ${num(overall.spearman_brown)} (${interval(overall.ci_low, overall.ci_high)}, n=${count(overall.n)}).`
          : "The league-wide reliability is not in this export."}{" "}
        {unstable.length === 0
          ? "Inside every position group that was large enough to report, the interval stays positive."
          : `The interval includes no relationship for ${joinLabels(unstable.map((row) => groupLabel(row.group_key)))}.`}{" "}
        A group under {count(thresholds.min_players)} players is merged with the larger adjacent
        group. The merge is only for this check, the correlations, and the prediction.
      </p>
      <figure className="figure">
        <IntervalChart
          rows={rows.map((row) => ({
            label: groupShort(row.group_key),
            value: row.spearman_brown,
            low: row.ci_low,
            high: row.ci_high,
          }))}
        />
        <figcaption>
          Spearman–Brown reliability of chances created. The bar is the corrected correlation. The
          line is the 95% interval. A skill should survive the split.
        </figcaption>
      </figure>
      <p className="measure">
        The same players, split by the league calendar instead of odd and even matches. First-half
        rates predicting second-half xA, overall:
      </p>
      <ul className="plain">
        {predictors.map((predictor) => {
          const row = sample.prediction.find(
            (item) =>
              item.group_key === "overall" && item.predictor === predictor && item.target === "xa",
          );
          if (!row) return null;
          return (
            <li key={predictor}>
              {metricLabel(predictor)}: {num(row.rho)} ({interval(row.ci_low, row.ci_high)}, n={count(row.n)})
            </li>
          );
        })}
      </ul>
      <details>
        <summary>Reliability and prediction, every metric</summary>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Group</th>
                <th>Metric</th>
                <th>Split-half</th>
                <th>Full season</th>
                <th>Interval</th>
                <th>n</th>
              </tr>
            </thead>
            <tbody>
              {sample.reliability.map((row) => (
                <tr key={`${row.group_key}-${row.metric}`}>
                  <td>{groupLabel(row.group_key)}</td>
                  <td>{metricLabel(row.metric)}</td>
                  <td>{num(row.split_r)}</td>
                  <td>{num(row.spearman_brown)}</td>
                  <td>{interval(row.ci_low, row.ci_high)}</td>
                  <td>{count(row.n)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Group</th>
                <th>Predictor</th>
                <th>Second-half target</th>
                <th>Correlation</th>
                <th>Interval</th>
                <th>n</th>
              </tr>
            </thead>
            <tbody>
              {sample.prediction.map((row) => (
                <tr key={`${row.group_key}-${row.predictor}-${row.target}`}>
                  <td>{groupLabel(row.group_key)}</td>
                  <td>{metricLabel(row.predictor)}</td>
                  <td>{metricLabel(row.target)}</td>
                  <td>{num(row.rho)}</td>
                  <td>{interval(row.ci_low, row.ci_high)}</td>
                  <td>{count(row.n)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}

function Dependence({ sample, thresholds }: { sample: Sample; thresholds: Thresholds }) {
  const chances = teamEffect(sample, "chances_created");
  const buildup = teamEffect(sample, "xg_buildup");
  const adjusted = teamEffect(sample, "adjusted_chances");
  const bands = [...sample.receiver.bands];
  const low = bands.find((band) => band.band === "low");
  const high = bands.find((band) => band.band === "high");
  const chartRows = TEAM_CHART.map((metric) => teamEffect(sample, metric)).filter(
    (row) => row !== undefined,
  );
  return (
    <section className="question" id="dependence">
      <p className="index">04 · Dependence</p>
      <h2>Is it the player, the team, or the receiver?</h2>
      <p className="measure verdict">
        {chances && buildup
          ? chances.eta_squared !== null &&
            buildup.eta_squared !== null &&
            chances.eta_squared < buildup.eta_squared
            ? `Less of chances created is the team than of xGBuildup. η² is ${num(chances.eta_squared, 3)} against ${num(buildup.eta_squared, 3)}, across ${count(chances.n_players)} players and ${count(chances.n_teams)} teams.`
            : `Chances created is at least as tied to the team as xGBuildup. η² is ${num(chances.eta_squared, 3)} against ${num(buildup.eta_squared, 3)}.`
          : "The team effects are not in this export."}{" "}
        {adjusted
          ? `Dividing a player’s chances created per 90 by his team’s shots per possession brings η² to ${num(adjusted.eta_squared, 3)}.`
          : null}{" "}
        {low && high
          ? `A pass into the box becomes a key pass ${pct(low.key_pass_rate)} of the time for the receivers who shoot least and ${pct(high.key_pass_rate)} for the receivers who shoot most (${count(sample.receiver.n_passes)} passes, ${count(sample.receiver.n_receivers)} receivers with at least ${count(thresholds.receiver_min_receptions)} such receptions). The correlation is ${num(sample.receiver.rho)} (${interval(sample.receiver.ci_low, sample.receiver.ci_high)}).`
          : null}
      </p>
      <figure className="figure">
        <IntervalChart
          floor={0}
          ceiling={1}
          rows={chartRows.map((row) => ({
            label: metricLabel(row.metric),
            value: row.eta_squared,
          }))}
        />
        <figcaption>
          Share of the variance between players that a one-way ANOVA puts between teams. There is no
          interval on η². The intraclass correlation is in the table.
        </figcaption>
      </figure>
      {bands.length > 0 ? (
        <figure className="figure">
          <PairChart
            primary="Become a key pass"
            secondary="Receiver’s shot rate"
            rows={bands.map((band) => ({
              label: band.band,
              primary: band.key_pass_rate,
              secondary: band.shot_rate,
            }))}
          />
          <figcaption>
            Completed passes into the box, split by how often that receiver shoots later in the same
            possession. The passer did not take a different kind of pass.
          </figcaption>
        </figure>
      ) : null}
      <details>
        <summary>Team effects</summary>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Metric</th>
                <th>η²</th>
                <th>ICC</th>
                <th>Players</th>
                <th>Teams</th>
              </tr>
            </thead>
            <tbody>
              {sample.team_effects.map((row) => (
                <tr key={row.metric}>
                  <td>{metricLabel(row.metric)}</td>
                  <td>{num(row.eta_squared, 3)}</td>
                  <td>{num(row.icc, 3)}</td>
                  <td>{count(row.n_players)}</td>
                  <td>{count(row.n_teams)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}

function RankCheck({ sample, thresholds }: { sample: Sample; thresholds: Thresholds }) {
  const named = sample.rank_shifts.filter((row) => row.named);
  return (
    <section className="question" id="ranks">
      <p className="index">05 · A check for mis-ordered players</p>
      <h2>Does the count promote the wrong names?</h2>
      <p className="measure verdict">
        Inside a position of at least {count(thresholds.min_players)} players, a flattered player is
        in the top quarter of chances created per 90 and below the median on both xT added and xA.
        A hidden player is the reverse. Names need {count(thresholds.named_player_floor)} minutes.
        {sample.rank_shifts.length === 0
          ? " No player met either rule."
          : ` ${count(sample.rank_shifts.length)} players met a rule, ${count(named.length)} of them with enough minutes to name.`}
      </p>
      {named.length > 0 ? (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Group</th>
                <th>Rule</th>
                <th>Player</th>
                <th>Team</th>
                <th>Minutes</th>
                <th>Chances</th>
                <th>xA</th>
                <th>xT</th>
              </tr>
            </thead>
            <tbody>
              {named.map((row) => (
                <tr key={`${row.kind}-${row.player_id}`}>
                  <td>{groupLabel(row.group_key)}</td>
                  <td>{row.kind}</td>
                  <td>
                    <Link href={`/player/${sample.key}/${row.player_id}`}>{row.player_name}</Link>
                  </td>
                  <td>{row.team_name}</td>
                  <td>{count(row.minutes)}</td>
                  <td>{num(row.chances_per_90)}</td>
                  <td>{num(row.xa_per_90, 3)}</td>
                  <td>{num(row.xt_per_90, 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      <p className="measure">
        The list would not be a ranking of creativity. The study is about the stat.
      </p>
    </section>
  );
}
