import Link from "next/link";

import { count, interval, num, pct } from "@/lib/format";
import { COVERAGE_ORDER, metricLabel } from "@/lib/labels";
import { loadStudy } from "@/lib/load";
import { correlation, intervalsOverlap, reliability, teamEffect } from "@/lib/select";

export const metadata = {
  title: "Replication · Chances created",
};

export default function ReplicationPage() {
  const study = loadStudy();
  const premier = study.samples.pl2015;
  const wsl = study.samples.wsl2020;
  if (!premier || !wsl) {
    return (
      <main className="page">
        <h1>Replication</h1>
        <p className="measure">
          Both seasons need to be exported before this page can put them side by side.
        </p>
      </main>
    );
  }

  const rows = COVERAGE_ORDER.map((metric) => {
    const left = correlation(premier, "overall", metric);
    const right = correlation(wsl, "overall", metric);
    return { metric, left, right, overlap: intervalsOverlap(left, right) };
  });
  const premierStable = reliability(premier, "overall", "chances_created");
  const wslStable = reliability(wsl, "overall", "chances_created");
  const premierTeam = teamEffect(premier, "chances_created");
  const wslTeam = teamEffect(wsl, "chances_created");
  const premierBuild = teamEffect(premier, "xg_buildup");
  const wslBuild = teamEffect(wsl, "xg_buildup");

  return (
    <main className="page">
      <p className="kicker">A second league</p>
      <h1>What carried, and what did not</h1>
      <p className="measure claim">
        {premier.name} is the main sample ({count(premier.players_in_study)} players,{" "}
        {count(premier.mixed)} mixed). {wsl.name} is the replication ({count(wsl.players_in_study)}{" "}
        players, {count(wsl.mixed)} mixed). Where an interval from one season sits on top of the
        other, the result carried.
      </p>
      <div className="table-wrap">
        <table className="data">
          <thead>
            <tr>
              <th>Chances created against</th>
              <th>{premier.name}</th>
              <th>{wsl.name}</th>
              <th>Intervals</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.metric}>
                <td>{metricLabel(row.metric)}</td>
                <td>{cell(row.left)}</td>
                <td>{cell(row.right)}</td>
                <td>{row.overlap === null ? "n/a" : row.overlap ? "Overlap" : "Do not overlap"}</td>
              </tr>
            ))}
            <tr>
              <td>Reliability, full season</td>
              <td>{reliabilityCell(premierStable)}</td>
              <td>{reliabilityCell(wslStable)}</td>
              <td>
                {premierStable && wslStable
                  ? intervalsOverlap(
                      {
                        ...premierStable,
                        rho: premierStable.spearman_brown,
                        metric: "chances_created",
                      },
                      { ...wslStable, rho: wslStable.spearman_brown, metric: "chances_created" },
                    )
                    ? "Overlap"
                    : "Do not overlap"
                  : "n/a"}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div className="compare">
        <section>
          <h2>{premier.name}</h2>
          <TeamBlock effect={premierTeam} buildup={premierBuild} receiver={premier.receiver} />
          <p>
            <Link href="/">The full case</Link>
          </p>
        </section>
        <section>
          <h2>{wsl.name}</h2>
          <TeamBlock effect={wslTeam} buildup={wslBuild} receiver={wsl.receiver} />
          <p>
            <Link href="/position">Position charts</Link>
          </p>
        </section>
      </div>
      <p className="measure">
        Position groups under {count(study.thresholds.min_players)} players are merged, and the WSL
        merges are coarser. Centre-backs and fullbacks are the groups large enough to read on their
        own in both seasons. The written comparison is in{" "}
        <a href="https://github.com/noorsbeih/football-chances-created/blob/main/docs/findings.md">
          docs/findings.md
        </a>
        .
      </p>
    </main>
  );
}

function cell(row: { rho: number | null; ci_low: number | null; ci_high: number | null; n: number } | undefined) {
  if (!row) return "n/a";
  return `${num(row.rho)} (${interval(row.ci_low, row.ci_high)}, n=${count(row.n)})`;
}

function reliabilityCell(
  row: { spearman_brown: number | null; ci_low: number | null; ci_high: number | null; n: number } | undefined,
) {
  if (!row) return "n/a";
  return `${num(row.spearman_brown)} (${interval(row.ci_low, row.ci_high)}, n=${count(row.n)})`;
}

function TeamBlock({
  effect,
  buildup,
  receiver,
}: {
  effect: { eta_squared: number | null; icc: number | null; n_teams: number } | undefined;
  buildup: { eta_squared: number | null } | undefined;
  receiver: {
    rho: number | null;
    ci_low: number | null;
    ci_high: number | null;
    n_passes: number;
    n_receivers: number;
    bands: { band: string; key_pass_rate: number | null }[];
  };
}) {
  const low = receiver.bands.find((band) => band.band === "low");
  const high = receiver.bands.find((band) => band.band === "high");
  return (
    <>
      <p>
        Team η² for chances created is {num(effect?.eta_squared, 3)}
        {effect ? ` (ICC ${num(effect.icc, 3)}, ${count(effect.n_teams)} teams)` : ""}. xGBuildup is{" "}
        {num(buildup?.eta_squared, 3)}.
      </p>
      <p>
        Passes into the box become a key pass {pct(low?.key_pass_rate)} of the time in the low
        group and {pct(high?.key_pass_rate)} in the high group ({count(receiver.n_passes)} passes,{" "}
        {count(receiver.n_receivers)} receivers). Correlation {num(receiver.rho)} (
        {interval(receiver.ci_low, receiver.ci_high)}).
      </p>
    </>
  );
}
