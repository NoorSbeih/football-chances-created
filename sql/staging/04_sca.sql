-- Shot-creating actions: the last N on-ball actions by the shooting team
-- before a shot, inside the same possession. N is staging.thresholds.
-- Counted: a pass (live or dead), a completed dribble, a foul won, and a
-- shot that leads to another shot. Carries are skipped unless the config
-- says to count them. A player can have both actions.
-- StatsBomb opens a new possession for the free kick, so the foul that
-- earned it is not an action of the shot that follows.

CREATE OR REPLACE TABLE staging.sca AS
WITH limits AS (
    SELECT sca_actions_before_shot AS keep_n, sca_count_carries
    FROM staging.thresholds
),
counted AS (
    SELECT
        events.competition_key,
        events.match_id,
        events.possession,
        events.team_id,
        events.index,
        events.id,
        events.player_id,
        events.player,
        events.team,
        events.type
    FROM staging.events AS events
    CROSS JOIN limits
    WHERE events.type = 'Pass'
        OR events.type = 'Foul Won'
        OR events.type = 'Shot'
        OR (events.type = 'Dribble' AND events.dribble_outcome = 'Complete')
        OR (events.type = 'Carry' AND limits.sca_count_carries)
),
ranked AS (
    SELECT
        shots.competition_key,
        shots.match_id,
        shots.possession,
        shots.id AS shot_id,
        counted.id AS action_id,
        counted.player_id,
        counted.player AS player_name,
        counted.team_id,
        counted.team AS team_name,
        counted.type AS action_type,
        row_number() OVER (
            PARTITION BY shots.competition_key, shots.id
            ORDER BY counted.index DESC
        ) AS action_order
    FROM staging.events AS shots
    INNER JOIN counted
        ON counted.competition_key = shots.competition_key
        AND counted.match_id = shots.match_id
        AND counted.possession = shots.possession
        AND counted.team_id = shots.team_id
        AND counted.index < shots.index
    CROSS JOIN limits
    WHERE shots.type = 'Shot'
)
SELECT
    ranked.competition_key,
    ranked.match_id,
    ranked.possession,
    ranked.shot_id,
    ranked.action_id,
    ranked.player_id,
    ranked.player_name,
    ranked.team_id,
    ranked.team_name,
    ranked.action_type,
    ranked.action_order
FROM ranked
CROSS JOIN limits
WHERE ranked.action_order <= limits.keep_n;

-- The counted action immediately before the key pass, when someone else played it.
CREATE OR REPLACE TABLE staging.pre_assists AS
WITH limits AS (
    SELECT sca_count_carries FROM staging.thresholds
),
counted AS (
    SELECT
        events.competition_key,
        events.match_id,
        events.possession,
        events.team_id,
        events.index,
        events.id,
        events.player_id,
        events.player
    FROM staging.events AS events
    CROSS JOIN limits
    WHERE events.type = 'Pass'
        OR events.type = 'Foul Won'
        OR events.type = 'Shot'
        OR (events.type = 'Dribble' AND events.dribble_outcome = 'Complete')
        OR (events.type = 'Carry' AND limits.sca_count_carries)
),
ranked AS (
    SELECT
        key_passes.competition_key,
        key_passes.match_id,
        key_passes.pass_assisted_shot_id AS shot_id,
        key_passes.id AS key_pass_id,
        counted.id AS action_id,
        counted.player_id,
        counted.player AS player_name,
        row_number() OVER (
            PARTITION BY key_passes.competition_key, key_passes.id
            ORDER BY counted.index DESC
        ) AS action_order
    FROM staging.events AS key_passes
    INNER JOIN counted
        ON counted.competition_key = key_passes.competition_key
        AND counted.match_id = key_passes.match_id
        AND counted.possession = key_passes.possession
        AND counted.team_id = key_passes.team_id
        AND counted.index < key_passes.index
        AND counted.player_id IS DISTINCT FROM key_passes.player_id
    WHERE key_passes.type = 'Pass'
        AND (key_passes.pass_shot_assist OR key_passes.pass_goal_assist)
)
SELECT
    competition_key,
    match_id,
    shot_id,
    key_pass_id,
    action_id,
    player_id,
    player_name
FROM ranked
WHERE action_order = 1;
