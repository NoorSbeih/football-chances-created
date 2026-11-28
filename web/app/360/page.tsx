export const metadata = {
  title: "360 · Chances created",
};

export default function FramesPage() {
  return (
    <main className="page">
      <p className="kicker">Tournaments · freeze frames</p>
      <h1>Line-breaking passes</h1>
      <p className="claim">
        A pass that moves the ball past two defenders can be the creative act, and still not count
        as a chance created unless the next touch is a shot.
      </p>
      <p className="measure">
        The World Cup 2022, Euro 2020, and Euro 2024 frames are the remaining pass of this study.
        From the freeze frame on the pass, in the attacking direction: defenders bypassed are
        opponents whose x sits between the pass start and the pass end, inside the area the camera
        saw. A line-breaking pass bypasses at least two and ends in the final third. The question
        is how often that pass becomes a key pass, by position.
      </p>
      <p className="measure">
        A defender off-frame is not absent. The page will say how many passes had a usable frame.
        It will not show a number until those matches are built. The two league seasons do not have
        freeze frames, so they cannot answer this.
      </p>
    </main>
  );
}
