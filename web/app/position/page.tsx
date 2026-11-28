import Link from "next/link";

import { count } from "@/lib/format";
import { loadStudy } from "@/lib/load";

export const metadata = {
  title: "Positions · Chances created",
};

const SAMPLE_ORDER = ["pl2015", "wsl2020"];

export default function PositionsPage() {
  const study = loadStudy();
  const keys = [
    ...SAMPLE_ORDER.filter((key) => study.samples[key]),
    ...Object.keys(study.samples).filter((key) => !SAMPLE_ORDER.includes(key)),
  ];

  return (
    <main className="page">
      <p className="kicker">By position</p>
      <h1>The same count, different jobs</h1>
      <p className="measure">
        Each chart is chances created per 90 against xT added per 90, for players with at least{" "}
        {count(study.thresholds.minutes_floor)} minutes and {count(study.thresholds.primary_share * 100)}
        % of them in that group. The lines are the medians of those players.
      </p>
      {keys.map((key) => {
        const sample = study.samples[key];
        return (
          <section key={key} className="question">
            <h2>{sample.name}</h2>
            <ul className="index-list">
              {sample.groups.map((group) => (
                <li key={group.key}>
                  <Link href={`/position/${sample.key}/${group.key}`}>{group.label}</Link>
                  <span>
                    {count(group.chart_players)} players · {count(group.chances)} chances
                  </span>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
    </main>
  );
}
