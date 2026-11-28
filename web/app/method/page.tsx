import { Pitch } from "@/components/pitch";
import { count, pct } from "@/lib/format";
import { loadFrames, loadGrid, loadStudy } from "@/lib/load";

export const metadata = {
  title: "Method · Chances created",
};

export default function MethodPage() {
  const study = loadStudy();
  const thresholds = study.thresholds;
  const frames = loadFrames();
  const premier = loadGrid("pl2015");
  const wsl = loadGrid("wsl2020");
  const premierName = study.samples.pl2015?.name ?? "Premier League 2015/16";
  const wslName = study.samples.wsl2020?.name ?? "WSL 2020/21";

  return (
    <main className="page">
      <p className="kicker">Definitions</p>
      <h1>Method</h1>
      <p className="measure claim">
        There is no ground truth for creativity. The study tests properties a creativity stat
        should have. It does not produce a creativity score.
      </p>

      <section className="question">
        <h2>Samples</h2>
        <p className="measure">
          {premierName} is the main sample because it is the only full men’s league season in the
          StatsBomb open data. {wslName} is the replication, a second full league season. La Liga,
          the Bundesliga, and Ligue 1 seasons in the open data are one club’s matches, so they are
          not used. World Cup 2022, Euro 2020, and Euro 2024 are the freeze-frame sample. They are
          pooled, and they are not mixed into the league correlations.
        </p>
      </section>

      <section className="question">
        <h2>Minutes and position</h2>
        <p className="measure">
          Minutes come from the lineup spell, not from a fixed 45. A spell with no end runs to the
          last event of that period, so stoppage time counts. A player is in the study with at
          least {count(thresholds.minutes_floor)} outfield minutes. The primary position is the
          group with the most minutes. The player stays in the position splits only when at least{" "}
          {pct(thresholds.primary_share)} of those minutes are in that group. Otherwise the player
          is mixed. Goalkeepers are excluded.
        </p>
        <p className="measure">
          Left and right midfielders are grouped with wingers. In the Premier League season their
          passes started as wide as the wingers’. One mapping is used for both seasons. Overall
          rates use every outfield minute. A position rate uses the minutes and the events from
          spells in the primary group.
        </p>
      </section>

      <section className="question">
        <h2>Chances created</h2>
        <p className="measure">
          A chance created is a pass with a shot assist or a goal assist: the last pass before a
          teammate’s shot. xA is the xG of the shot that pass assisted. It is not a separate model.
          A dead ball is a {thresholds.dead_ball_types.join(", ")}. A cross is marked as a cross. A
          low-quality chance assists a shot under {thresholds.low_quality_xg} xG. Open play is
          neither a dead ball nor a cross. Those categories overlap. A pass cannot assist a penalty
          in this data, and the build checks that none does.
        </p>
      </section>

      <section className="question">
        <h2>The rest of the chain</h2>
        <p className="measure">
          Shot-creating actions are the last {count(thresholds.sca_actions)} on-ball actions by the
          attacking team before a shot, inside the same possession. Counted actions are a pass, a
          successful dribble, a foul won, and a shot that leads to another shot.
          {thresholds.sca_count_carries
            ? " Carries are counted."
            : " Carries are not counted, which is the FBref-style convention, not an identical copy of it."}{" "}
          xGChain gives every player who touched the ball in a possession the total xG of its
          shots, once. xGBuildup is that total with the shooter and the key passer removed.
        </p>
        <p className="measure">
          A progressive pass is a completed pass that moves the ball at least{" "}
          {pct(thresholds.progressive_remaining_share)} of the remaining distance to the centre of
          the goal, or into the penalty box from outside it, starting outside the defensive third.
          A box entry is a completed pass or carry that ends in the penalty box and starts outside
          it.
        </p>
      </section>

      <section className="question">
        <h2>Expected threat</h2>
        <p className="measure">
          The one model is a {thresholds.xt_grid_x} by {thresholds.xt_grid_y} grid on the{" "}
          {thresholds.xt_pitch_length} by {thresholds.xt_pitch_width} pitch. From completed passes
          and carries it estimates, per cell, the chance of a shot, the chance of a move, where the
          move goes, and the average xG of a shot from that cell. It iterates until the largest
          change is under {thresholds.xt_convergence}. xT added is the value of the end cell minus
          the value of the start cell. A failed action adds {thresholds.xt_failed_action_value}.
        </p>
        <p className="measure">
          The grid applied to a match is the one fitted on the other half of the season, so a
          result is not scored on the grid that was fitted on it. The picture below is the
          full-season fit. A cell is compared across the two fits only when it has at least{" "}
          {count(thresholds.xt_min_actions)} actions in the full season and in that half. Actions
          are shots, completed moves, and failed passes.
        </p>
        {premier ? (
          <section>
            <h3>{premierName}</h3>
            <Pitch grid={premier} />
          </section>
        ) : null}
        {wsl ? (
          <section>
            <h3>{wslName}</h3>
            <Pitch grid={wsl} />
          </section>
        ) : null}
      </section>

      <section className="question">
        <h2>Freeze frames</h2>
        <p className="measure">
          A line-breaking pass is a completed pass that bypasses at least{" "}
          {count(frames?.line_break_defenders ?? 2)} opponents and ends at or beyond x ={" "}
          {count(frames?.final_third_x ?? 80)} on the 120-yard pitch. An opponent counts when their
          x sits strictly between the pass start and the pass end, and they are in the freeze
          frame. That includes the goalkeeper. It does not include teammates or the passer. A
          player the camera did not see is not treated as absent, and passes with no frame are
          left out of the rate. The question is how often that pass is a chance created, set
          against other completed passes that end in the final third.
        </p>
      </section>

      <section className="question">
        <h2>How the comparison was made</h2>
        <p className="measure">
          Correlations are Spearman, with a 95% interval from {count(thresholds.bootstrap_draws)}{" "}
          resamples of players. The seed is fixed. Reliability splits each player’s matches into
          odd and even in date order, correlates the two halves, and stretches that correlation to
          a full season with the Spearman–Brown correction. Prediction uses the first half of the
          league calendar against the second. Team dependence is a one-way ANOVA η² and an
          intraclass correlation from a random-intercept model. A group under{" "}
          {count(thresholds.min_players)} players is merged with the larger adjacent group, and the
          merge is named. No correlation is shown without n and an interval.
        </p>
      </section>

      <section className="question">
        <h2>What this does not claim</h2>
        <p className="measure">
          It does not say that one player is more creative than another. It does not say that xT or
          xGBuildup is the right creativity stat. xT ignores the value of a failed action. xGBuildup
          rewards a team that shoots. One season does not prove a general rule. The replication says
          how far the Premier League results carry, and where they do not. Profiles are only for
          players with {count(thresholds.named_player_floor)} minutes, and only as an illustration
          of the chain.
        </p>
      </section>
    </main>
  );
}
