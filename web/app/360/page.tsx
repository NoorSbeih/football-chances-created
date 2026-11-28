import { count, num } from "@/lib/format";
import { loadFrames } from "@/lib/load";
import type { FrameGroup, FrameSample } from "@/lib/types";

export const metadata = {
  title: "360 · Chances created",
};

export default function FramesPage() {
  const frames = loadFrames();
  const pooled = frames?.samples.find((sample) => sample.key === "pooled");
  if (!frames || !pooled) {
    return (
      <main className="page">
        <p className="kicker">Tournaments · freeze frames</p>
        <h1>Line-breaking passes</h1>
        <p className="measure">
          The World Cup and Euro freeze frames have not been exported yet. This page stays empty
          until they are.
        </p>
      </main>
    );
  }
  const overall = pooled.groups.find((group) => group.key === "overall");
  const tournaments = frames.samples.filter((sample) => sample.key !== "pooled");

  return (
    <main className="page">
      <p className="kicker">World Cup 2022, Euro 2020, Euro 2024</p>
      <h1>Line-breaking passes</h1>
      <p className="measure claim">
        A completed pass that goes past {frames.line_break_defenders} opponents and ends in the
        final third becomes a chance created {rate(overall?.line_breaking_rate)} of the time
        ({count(overall?.line_breaking_key_passes)} of {count(overall?.line_breaking)}). Other
        completed passes that end in the final third without breaking a line do it{" "}
        {rate(overall?.other_final_third_rate)} of the time ({count(overall?.other_final_third_key_passes)}{" "}
        of {count(overall?.other_final_third)}).
        Getting past the defenders does not make the pass the last one before a shot.
      </p>
      <p className="measure">
        {count(pooled.matches)} matches, pooled because a tournament does not give a player a
        league season. {count(pooled.framed_passes)} of {count(pooled.completed_passes)} completed
        passes had a freeze frame. A player the camera did not see is not counted as absent.{" "}
        {count(pooled.unplaced)} framed passes had no lineup spell and stay out of the table.
        Goalkeeper passes stay out too. The two league seasons have no freeze frames, so they are
        not in this count.
      </p>
      <p className="measure">
        Defenders bypassed are opponents, including the goalkeeper, whose x sits strictly between
        the pass start and the pass end. Teammates and the passer do not count. The final third
        starts at x = {num(frames.final_third_x, 0)} on the 120-yard pitch, attacking left to
        right. The receiver of a line-breaking pass is {num(overall?.line_breaking_receiver_space, 1)}{" "}
        yards from the nearest visible opponent. The receiver of another final-third pass is{" "}
        {num(overall?.other_final_third_receiver_space, 1)} yards away.
      </p>
      <FrameTable sample={pooled} />
      {tournaments.map((sample) => (
        <details key={sample.key}>
          <summary>{sample.name}</summary>
          <p className="measure">
            {count(sample.matches)} matches. {count(sample.framed_passes)} of{" "}
            {count(sample.completed_passes)} completed passes had a frame.
          </p>
          <FrameTable sample={sample} />
        </details>
      ))}
    </main>
  );
}

function FrameTable({ sample }: { sample: FrameSample }) {
  return (
    <div className="table-wrap">
        <table className="data wide">
        <thead>
          <tr>
            <th>{sample.name}</th>
            <th>Line-breaking</th>
            <th>Became a chance</th>
            <th>Other final third</th>
            <th>Became a chance</th>
          </tr>
        </thead>
        <tbody>
          {sample.groups.map((group) => (
            <tr key={group.key}>
              <td>{group.label}</td>
              <td>{count(group.line_breaking)}</td>
              <td>{rateCell(group)}</td>
              <td>{count(group.other_final_third)}</td>
              <td>{otherCell(group)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function rate(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "n/a";
  return `${(value * 100).toFixed(1)}%`;
}

function rateCell(group: FrameGroup): string {
  return `${rate(group.line_breaking_rate)} (${count(group.line_breaking_key_passes)})`;
}

function otherCell(group: FrameGroup): string {
  return `${rate(group.other_final_third_rate)} (${count(group.other_final_third_key_passes)})`;
}
