import { SampleStory } from "@/components/story";
import { loadStudy } from "@/lib/load";

export default function HomePage() {
  const study = loadStudy();
  const sample = study.samples.pl2015;
  if (!sample) {
    throw new Error("study.json has no pl2015 sample. Run chances-created build --competition pl2015.");
  }

  return (
    <main className="page">
      <p className="kicker">A study · {sample.name}</p>
      <h1>Chances created</h1>
      <p className="claim">
        The last pass before a shot is the creativity number on every broadcast graphic. This study
        rebuilds one season from StatsBomb events and asks whether that number describes creativity,
        and for which positions it fails.
      </p>
      <ol className="chain">
        <li>
          Build-up
          <span>xGBuildup</span>
        </li>
        <li>
          Progression
          <span>Progressive passes</span>
        </li>
        <li>
          Entry
          <span>Box entries</span>
        </li>
        <li className="marked">
          Final pass
          <span>Chances created</span>
        </li>
      </ol>
      <SampleStory sample={sample} thresholds={study.thresholds} />
      <p className="measure status">
        The same four questions on the 2020/21 Women’s Super League are on the{" "}
        <a href="/replication">replication</a> page. Definitions are on the <a href="/method">method</a>{" "}
        page. The written note is{" "}
        <a href="https://github.com/noorsbeih/football-chances-created/blob/main/docs/findings.md">
          docs/findings.md
        </a>
        .
      </p>
    </main>
  );
}
