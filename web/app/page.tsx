const questions = [
  {
    index: "01",
    title: "Quality",
    text: "How much of the count is a set piece, a hopeful cross, or a shot under 0.05 xG?",
  },
  {
    index: "02",
    title: "Coverage",
    text: "How much danger never appears, because it happened one action earlier or the move ended without a shot?",
  },
  {
    index: "03",
    title: "Stability",
    text: "Does one half of a season predict the other half, the way a skill should?",
  },
  {
    index: "04",
    title: "Dependence",
    text: "How much of the count is the team, and how often teammates choose to shoot?",
  },
];

export default function HomePage() {
  return (
    <main className="cover">
      <p className="kicker">A study · Premier League 2015/16</p>
      <h1>Chances created</h1>
      <p className="claim">
        The last pass before a shot is the creativity number on every broadcast graphic. This
        study rebuilds one season and asks whether that number describes creativity, and for
        which positions it fails.
      </p>
      <ol className="questions">
        {questions.map((question) => (
          <li key={question.index}>
            <span className="index">{question.index}</span>
            <div>
              <h2>{question.title}</h2>
              <p>{question.text}</p>
            </div>
          </li>
        ))}
      </ol>
      <p className="status">
        The season has not been built. This page is the cover. The four answers wait on the
        events.
      </p>
    </main>
  );
}
