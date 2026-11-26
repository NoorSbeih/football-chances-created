-- Progressive pass: completed, starting outside the defensive third, and either
-- closing at least the configured share of the distance to the goal centre
-- or ending in the penalty box. Box entry is separate: a completed pass or
-- carry that starts outside the box and ends inside it, from any third.
-- The pitch is 120 by 80 yards. The box is 18 yards deep and 44 wide.

CREATE OR REPLACE TABLE staging.progressive_passes AS
WITH pitch AS (
    SELECT
        pitch_length AS length,
        pitch_width AS width,
        progressive_remaining_share AS share,
        pitch_length / 3 AS third_x,
        pitch_length - 18 AS box_x,
        (pitch_width - 44) / 2 AS box_y0,
        (pitch_width + 44) / 2 AS box_y1
    FROM staging.thresholds
),
passes AS (
    SELECT
        events.competition_key,
        events.match_id,
        events.id AS pass_id,
        events.player_id,
        events.player AS player_name,
        events.team_id,
        events.team AS team_name,
        events.x,
        events.y,
        events.pass_end_x AS end_x,
        events.pass_end_y AS end_y,
        sqrt(pow(pitch.length - events.x, 2) + pow(pitch.width / 2 - events.y, 2)) AS start_dist,
        sqrt(
            pow(pitch.length - events.pass_end_x, 2) + pow(pitch.width / 2 - events.pass_end_y, 2)
        ) AS end_dist,
        events.pass_end_x >= pitch.box_x
            AND events.pass_end_y BETWEEN pitch.box_y0 AND pitch.box_y1 AS ends_in_box,
        events.x >= pitch.box_x
            AND events.y BETWEEN pitch.box_y0 AND pitch.box_y1 AS starts_in_box,
        pitch.share
    FROM staging.events AS events
    CROSS JOIN pitch
    WHERE events.type = 'Pass'
        AND events.pass_outcome IS NULL
        AND events.x IS NOT NULL
        AND events.y IS NOT NULL
        AND events.pass_end_x IS NOT NULL
        AND events.pass_end_y IS NOT NULL
        AND events.x >= pitch.third_x
)
SELECT
    competition_key,
    match_id,
    pass_id,
    player_id,
    player_name,
    team_id,
    team_name,
    x,
    y,
    end_x,
    end_y,
    CASE
        WHEN start_dist > 0 THEN (start_dist - end_dist) / start_dist
        ELSE NULL
    END AS distance_closed
FROM passes
WHERE (start_dist > 0 AND end_dist <= start_dist * (1 - share))
    OR (ends_in_box AND NOT starts_in_box);

CREATE OR REPLACE TABLE staging.box_entries AS
WITH pitch AS (
    SELECT
        pitch_length - 18 AS box_x,
        (pitch_width - 44) / 2 AS box_y0,
        (pitch_width + 44) / 2 AS box_y1
    FROM staging.thresholds
),
actions AS (
    SELECT
        competition_key,
        match_id,
        id AS action_id,
        player_id,
        player AS player_name,
        team_id,
        team AS team_name,
        type AS action_type,
        x,
        y,
        pass_end_x AS end_x,
        pass_end_y AS end_y
    FROM staging.events
    WHERE type = 'Pass'
        AND pass_outcome IS NULL
        AND x IS NOT NULL
        AND pass_end_x IS NOT NULL
    UNION ALL
    SELECT
        competition_key,
        match_id,
        id,
        player_id,
        player,
        team_id,
        team,
        type,
        x,
        y,
        carry_end_x,
        carry_end_y
    FROM staging.events
    WHERE type = 'Carry'
        AND x IS NOT NULL
        AND carry_end_x IS NOT NULL
)
SELECT
    actions.competition_key,
    actions.match_id,
    actions.action_id,
    actions.player_id,
    actions.player_name,
    actions.team_id,
    actions.team_name,
    actions.action_type,
    actions.x,
    actions.y,
    actions.end_x,
    actions.end_y
FROM actions
CROSS JOIN pitch
WHERE NOT (
        actions.x >= pitch.box_x
        AND actions.y BETWEEN pitch.box_y0 AND pitch.box_y1
    )
    AND actions.end_x >= pitch.box_x
    AND actions.end_y BETWEEN pitch.box_y0 AND pitch.box_y1;
