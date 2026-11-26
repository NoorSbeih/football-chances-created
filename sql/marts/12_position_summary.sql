-- Composition of chances created while the player was in their primary group.
-- Shares can overlap: a cross can also be a low-xG shot. Open play is the
-- chance that is neither a dead ball nor a cross.
-- Team shots per possession and passes into the box feed the dependence checks.

CREATE OR REPLACE TABLE marts.position_summary AS
WITH players AS (
    SELECT *
    FROM marts.player_season
    WHERE in_study AND primary_group <> 'mixed'
),
rolled AS (
    SELECT
        competition_key,
        primary_group AS group_key,
        count(*) AS players,
        sum(primary_chances) AS chances,
        sum(primary_dead_ball)::DOUBLE / nullif(sum(primary_chances), 0) AS dead_ball_share,
        sum(primary_crosses)::DOUBLE / nullif(sum(primary_chances), 0) AS cross_share,
        sum(primary_low_quality)::DOUBLE / nullif(sum(primary_chances), 0) AS low_quality_share,
        sum(primary_open_play)::DOUBLE / nullif(sum(primary_chances), 0) AS open_play_share,
        median(primary_xa / nullif(primary_chances, 0)) FILTER (WHERE primary_chances > 0)
            AS median_player_xa_per_chance
    FROM players
    GROUP BY 1, 2
),
chance_xa AS (
    SELECT
        key_passes.competition_key,
        players.primary_group AS group_key,
        median(key_passes.xa) AS median_chance_xa
    FROM staging.key_passes AS key_passes
    INNER JOIN marts.event_group AS grouped
        ON grouped.competition_key = key_passes.competition_key
        AND grouped.match_id = key_passes.match_id
        AND grouped.event_id = key_passes.pass_id
    INNER JOIN players
        ON players.competition_key = key_passes.competition_key
        AND players.player_id = key_passes.passer_id
        AND players.primary_group = grouped.group_key
    GROUP BY 1, 2
)
SELECT
    rolled.competition_key,
    rolled.group_key,
    rolled.players,
    rolled.chances,
    rolled.dead_ball_share,
    rolled.cross_share,
    rolled.low_quality_share,
    rolled.open_play_share,
    chance_xa.median_chance_xa,
    rolled.median_player_xa_per_chance
FROM rolled
LEFT JOIN chance_xa
    ON chance_xa.competition_key = rolled.competition_key
    AND chance_xa.group_key = rolled.group_key;

CREATE OR REPLACE TABLE marts.team_rates AS
WITH possessions AS (
    SELECT
        competition_key,
        possession_team_id AS team_id,
        any_value(possession_team) AS team_name,
        count(*) AS possessions
    FROM (
        SELECT
            competition_key,
            match_id,
            possession,
            possession_team_id,
            any_value(possession_team) AS possession_team
        FROM staging.events
        WHERE possession IS NOT NULL
            AND possession_team_id IS NOT NULL
        GROUP BY 1, 2, 3, 4
    )
    GROUP BY 1, 2
),
shots AS (
    SELECT competition_key, team_id, count(*) AS shots
    FROM staging.events
    WHERE type = 'Shot'
    GROUP BY 1, 2
)
SELECT
    possessions.competition_key,
    possessions.team_id,
    possessions.team_name,
    possessions.possessions,
    coalesce(shots.shots, 0) AS shots,
    coalesce(shots.shots, 0)::DOUBLE / nullif(possessions.possessions, 0) AS shots_per_possession
FROM possessions
LEFT JOIN shots
    ON shots.competition_key = possessions.competition_key
    AND shots.team_id = possessions.team_id;

CREATE OR REPLACE TABLE marts.box_passes AS
WITH pitch AS (
    SELECT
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
        events.player_id AS passer_id,
        events.pass_recipient_id AS receiver_id,
        events.possession,
        events.index
    FROM staging.events AS events
    CROSS JOIN pitch
    WHERE events.type = 'Pass'
        AND events.pass_outcome IS NULL
        AND events.pass_recipient_id IS NOT NULL
        AND events.pass_end_x >= pitch.box_x
        AND events.pass_end_y BETWEEN pitch.box_y0 AND pitch.box_y1
),
followed AS (
    SELECT DISTINCT passes.competition_key, passes.match_id, passes.pass_id
    FROM passes
    INNER JOIN staging.events AS shots
        ON shots.competition_key = passes.competition_key
        AND shots.match_id = passes.match_id
        AND shots.possession = passes.possession
        AND shots.player_id = passes.receiver_id
        AND shots.type = 'Shot'
        AND shots.index > passes.index
)
SELECT
    passes.competition_key,
    passes.match_id,
    passes.pass_id,
    passes.passer_id,
    passes.receiver_id,
    key_passes.pass_id IS NOT NULL AS is_key_pass,
    followed.pass_id IS NOT NULL AS receiver_shot
FROM passes
LEFT JOIN staging.key_passes AS key_passes
    ON key_passes.competition_key = passes.competition_key
    AND key_passes.match_id = passes.match_id
    AND key_passes.pass_id = passes.pass_id
LEFT JOIN followed
    ON followed.competition_key = passes.competition_key
    AND followed.match_id = passes.match_id
    AND followed.pass_id = passes.pass_id;
