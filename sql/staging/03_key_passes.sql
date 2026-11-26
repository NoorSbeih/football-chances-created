-- One row per chance created: the last pass before a shot.
-- A penalty is not one. Those rows are counted in staging.key_pass_audit and
-- left out of staging.key_passes.

CREATE OR REPLACE TABLE staging.key_pass_candidates AS
SELECT
    passes.competition_key,
    passes.match_id,
    passes.id AS pass_id,
    passes.player_id AS passer_id,
    passes.player AS passer_name,
    passes.team_id,
    passes.team AS team_name,
    passes.pass_recipient_id AS receiver_id,
    passes.pass_recipient AS receiver_name,
    passes.pass_assisted_shot_id AS shot_id,
    shots.shot_xg AS xa,
    shots.shot_type,
    coalesce(
        passes.pass_type IN (SELECT pass_type FROM staging.dead_ball_types),
        FALSE
    ) AS dead_ball,
    passes.pass_cross AS is_cross,
    coalesce(shots.shot_xg < (SELECT low_quality_xg FROM staging.thresholds), FALSE) AS low_quality,
    passes.x AS x,
    passes.y AS y,
    passes.pass_end_x AS end_x,
    passes.pass_end_y AS end_y
FROM staging.events AS passes
INNER JOIN staging.events AS shots
    ON shots.competition_key = passes.competition_key
    AND shots.match_id = passes.match_id
    AND shots.id = passes.pass_assisted_shot_id
    AND shots.type = 'Shot'
WHERE passes.type = 'Pass'
    AND (passes.pass_shot_assist OR passes.pass_goal_assist);

CREATE OR REPLACE TABLE staging.key_pass_audit AS
SELECT
    competition_key,
    count(*) FILTER (WHERE shot_type = 'Penalty') AS penalty_links
FROM staging.key_pass_candidates
GROUP BY 1;

CREATE OR REPLACE TABLE staging.key_passes AS
SELECT
    competition_key,
    match_id,
    pass_id,
    passer_id,
    passer_name,
    team_id,
    team_name,
    receiver_id,
    receiver_name,
    shot_id,
    xa,
    dead_ball,
    is_cross,
    low_quality,
    (NOT dead_ball AND NOT is_cross) AS open_play,
    x,
    y,
    end_x,
    end_y
FROM staging.key_pass_candidates
WHERE shot_type IS DISTINCT FROM 'Penalty';
