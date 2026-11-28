-- Completed passes that have a freeze frame.
-- A defender off the frame is not treated as absent. Passes with no frame
-- stay out of staging.pass_frames and are counted only in the coverage table.
-- Opponents include the goalkeeper. The actor and teammates do not count.
-- "Between" is strict, so a player standing on the start or end x is not bypassed.

CREATE OR REPLACE TABLE staging.frame_players AS
SELECT
    competition_key::VARCHAR AS competition_key,
    try_cast(match_id AS BIGINT) AS match_id,
    id::VARCHAR AS event_id,
    try_cast(json_extract(location, '$[0]') AS DOUBLE) AS x,
    try_cast(json_extract(location, '$[1]') AS DOUBLE) AS y,
    coalesce(try_cast(teammate AS BOOLEAN), FALSE) AS teammate,
    coalesce(try_cast(actor AS BOOLEAN), FALSE) AS actor,
    coalesce(try_cast(keeper AS BOOLEAN), FALSE) AS keeper
FROM raw.freeze_frames
WHERE location IS NOT NULL;

CREATE OR REPLACE TABLE staging.pass_frame_coverage AS
WITH framed AS (
    SELECT DISTINCT competition_key, match_id, event_id
    FROM staging.frame_players
)
SELECT
    events.competition_key,
    count(*) AS completed_passes,
    count(*) FILTER (WHERE framed.event_id IS NOT NULL) AS framed_passes
FROM staging.events AS events
LEFT JOIN framed
    ON framed.competition_key = events.competition_key
    AND framed.match_id = events.match_id
    AND framed.event_id = events.id
WHERE events.type = 'Pass'
    AND events.pass_outcome IS NULL
    AND events.pass_end_x IS NOT NULL
    AND events.competition_key IN (SELECT DISTINCT competition_key FROM staging.frame_players)
GROUP BY 1;

CREATE OR REPLACE TABLE staging.pass_frames AS
WITH framed AS (
    SELECT DISTINCT competition_key, match_id, event_id
    FROM staging.frame_players
),
passes AS (
    SELECT
        events.competition_key,
        events.match_id,
        events.id AS pass_id,
        events.player_id,
        events.x AS start_x,
        events.y AS start_y,
        events.pass_end_x AS end_x,
        events.pass_end_y AS end_y,
        (events.pass_shot_assist OR events.pass_goal_assist) AS is_key_pass,
        clock.offset_s
            + greatest(events.minute * 60 + events.second - clock.origin_s, 0) AS at_s
    FROM staging.events AS events
    INNER JOIN framed
        ON framed.competition_key = events.competition_key
        AND framed.match_id = events.match_id
        AND framed.event_id = events.id
    INNER JOIN staging.period_clock AS clock
        ON clock.competition_key = events.competition_key
        AND clock.match_id = events.match_id
        AND clock.period = events.period
    WHERE events.type = 'Pass'
        AND events.pass_outcome IS NULL
        AND events.x IS NOT NULL
        AND events.pass_end_x IS NOT NULL
),
opponents AS (
    SELECT
        passes.competition_key,
        passes.match_id,
        passes.pass_id,
        count(*) FILTER (
            WHERE players.x > least(passes.start_x, passes.end_x)
                AND players.x < greatest(passes.start_x, passes.end_x)
        ) AS defenders_bypassed,
        count(*) AS visible_opponents,
        min(
            sqrt(
                power(passes.end_x - players.x, 2) + power(passes.end_y - players.y, 2)
            )
        ) AS receiver_space
    FROM passes
    INNER JOIN staging.frame_players AS players
        ON players.competition_key = passes.competition_key
        AND players.match_id = passes.match_id
        AND players.event_id = passes.pass_id
        AND NOT players.teammate
        AND NOT players.actor
    GROUP BY 1, 2, 3
),
placed AS (
    SELECT
        passes.*,
        spells.group_key,
        spells.excluded,
        row_number() OVER (
            PARTITION BY passes.competition_key, passes.pass_id
            ORDER BY spells.from_s DESC
        ) AS spell_rank
    FROM passes
    LEFT JOIN staging.player_spells AS spells
        ON spells.competition_key = passes.competition_key
        AND spells.match_id = passes.match_id
        AND spells.player_id = passes.player_id
        AND spells.from_s <= passes.at_s
        AND passes.at_s < spells.to_s
)
SELECT
    placed.competition_key,
    placed.match_id,
    placed.pass_id,
    placed.player_id,
    placed.group_key,
    coalesce(placed.excluded, FALSE) AS excluded,
    placed.start_x,
    placed.start_y,
    placed.end_x,
    placed.end_y,
    coalesce(opponents.defenders_bypassed, 0)::INTEGER AS defenders_bypassed,
    opponents.receiver_space,
    coalesce(opponents.visible_opponents, 0)::INTEGER AS visible_opponents,
    placed.is_key_pass,
    placed.end_x >= (SELECT final_third_x FROM staging.thresholds) AS final_third,
    (
        coalesce(opponents.defenders_bypassed, 0)
            >= (SELECT line_break_defenders FROM staging.thresholds)
        AND placed.end_x >= (SELECT final_third_x FROM staging.thresholds)
    ) AS line_breaking
FROM placed
LEFT JOIN opponents
    ON opponents.competition_key = placed.competition_key
    AND opponents.match_id = placed.match_id
    AND opponents.pass_id = placed.pass_id
WHERE placed.spell_rank = 1;
