import type { Metadata } from "next";
import Link from "next/link";

import { PairChart } from "@/components/charts";
import { Scatter } from "@/components/scatter";
import { count, num, pct } from "@/lib/format";
import { groupLabel } from "@/lib/labels";
import { loadPosition, loadStudy } from "@/lib/load";
import { reliabilityForGroup } from "@/lib/select";

type Props = { params: Promise<{ sample: string; group: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  const study = loadStudy();
  return Object.values(study.samples).flatMap((sample) =>
    sample.groups
      .filter((group) => group.chart_players > 0)
      .map((group) => ({ sample: sample.key, group: group.key })),
  );
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { sample, group } = await params;
  const position = loadPosition(sample, group);
  return { title: `${position.label} · Chances created` };
}

export default async function PositionPage({ params }: Props) {
  const { sample, group } = await params;
  const study = loadStudy();
  const position = loadPosition(sample, group);
  const season = study.samples[sample];
  const composition = position.composition;
  const stable = season ? reliabilityForGroup(season, group, "chances_created") : undefined;
  const merged = stable !== undefined && stable.group_key !== group;
  const roster = [...position.players].sort((left, right) => left.name.localeCompare(right.name));
  const other = season
    ? Object.values(study.samples).find(
        (item) => item.key !== sample && item.groups.some((entry) => entry.key === group),
      )
    : undefined;

  return (
    <main className="page">
      <p className="kicker">
        {position.sample_name} · {count(position.players.length)} players
      </p>
      <h1>{position.label}</h1>
      {composition ? (
        <p className="measure verdict">
          {count(composition.players)} players created {count(composition.chances)} chances while
          playing here. {pct(composition.cross_share)} of them are crosses,{" "}
          {pct(composition.dead_ball_share)} are dead balls, {pct(composition.low_quality_share)}{" "}
          assist a shot under {study.thresholds.low_quality_xg} xG, and{" "}
          {pct(composition.open_play_share)} are open play. The median chance is worth{" "}
          {num(composition.median_xa, 3)} xG.
        </p>
      ) : (
        <p className="measure">This group has no aggregated chances in the export.</p>
      )}
      {composition ? (
        <figure className="figure">
          <PairChart
            primary="Dead ball or cross"
            secondary={`Shot under ${study.thresholds.low_quality_xg} xG`}
            rows={[
              {
                label: position.label,
                primary:
                  composition.open_play_share === null ? null : 1 - composition.open_play_share,
                secondary: composition.low_quality_share,
              },
            ]}
          />
          <figcaption>
            Shares can overlap. A cross can also be a low-xG shot. Open play is neither a dead ball
            nor a cross.
          </figcaption>
        </figure>
      ) : null}
      <figure className="figure">
        <Scatter sample={position.sample} players={position.players} />
        <figcaption>
          Each point is a player with at least {count(study.thresholds.minutes_floor)} minutes and
          at least {pct(study.thresholds.primary_share)} of them in this group. The lines are the
          medians. Volume without danger is the right-hand side, below the horizontal line. Hidden
          creators are the left-hand side, above it. Players with{" "}
          {count(study.thresholds.named_player_floor)} minutes can be opened. This is not a ranking.
        </figcaption>
      </figure>
      {stable ? (
        <p className="measure">
          {merged
            ? `This group is reported with ${groupLabel(stable.group_key)} because a group under ${count(study.thresholds.min_players)} players does not get its own correlation. `
            : null}
          Chances created, odd matches against even, corrected: {num(stable.spearman_brown)} (
          {num(stable.ci_low)} to {num(stable.ci_high)}, n={count(stable.n)}).
        </p>
      ) : null}
      {other ? (
        <p className="measure">
          <Link href={`/position/${other.key}/${group}`}>The same chart for {other.name}</Link>
        </p>
      ) : null}
      <details>
        <summary>Players, alphabetical</summary>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th>Player</th>
                <th>Team</th>
                <th>Minutes</th>
                <th>In group</th>
                <th>Chances / 90</th>
                <th>xT / 90</th>
                <th>xA / 90</th>
              </tr>
            </thead>
            <tbody>
              {roster.map((player) => (
                <tr key={player.id}>
                  <td>
                    {player.profile ? (
                      <Link href={`/player/${position.sample}/${player.id}`}>{player.name}</Link>
                    ) : (
                      player.name
                    )}
                  </td>
                  <td>{player.team}</td>
                  <td>{count(player.minutes)}</td>
                  <td>{count(player.primary_minutes)}</td>
                  <td>{num(player.chances_per_90)}</td>
                  <td>{num(player.xt_per_90)}</td>
                  <td>{num(player.xa_per_90, 3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </main>
  );
}
