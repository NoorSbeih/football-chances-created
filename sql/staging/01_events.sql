-- Typed events. Locations stay as stored: shot median x is about 105, so the
-- frame already attacks towards x = 120. Period 5 is a shootout and is left out.

CREATE OR REPLACE MACRO parse_clock(value) AS (
    CASE
        WHEN value IS NULL OR value = '' THEN NULL
        WHEN length(value) - length(replace(value, ':', '')) = 2
            THEN split_part(value, ':', 1)::DOUBLE * 3600
                + split_part(value, ':', 2)::DOUBLE * 60
                + split_part(value, ':', 3)::DOUBLE
        ELSE split_part(value, ':', 1)::DOUBLE * 60 + split_part(value, ':', 2)::DOUBLE
    END
);

CREATE OR REPLACE TABLE staging.events AS
SELECT
    competition_key::VARCHAR AS competition_key,
    try_cast(match_id AS BIGINT) AS match_id,
    id::VARCHAR AS id,
    try_cast(index AS INTEGER) AS index,
    try_cast(period AS INTEGER) AS period,
    parse_clock(timestamp) AS timestamp_s,
    try_cast(minute AS INTEGER) AS minute,
    try_cast(second AS INTEGER) AS second,
    type::VARCHAR AS type,
    team::VARCHAR AS team,
    try_cast(team_id AS BIGINT) AS team_id,
    player::VARCHAR AS player,
    try_cast(player_id AS BIGINT) AS player_id,
    try_cast(possession AS INTEGER) AS possession,
    possession_team::VARCHAR AS possession_team,
    try_cast(possession_team_id AS BIGINT) AS possession_team_id,
    play_pattern::VARCHAR AS play_pattern,
    try_cast(json_extract(location, '$[0]') AS DOUBLE) AS x,
    try_cast(json_extract(location, '$[1]') AS DOUBLE) AS y,
    try_cast(json_extract(pass_end_location, '$[0]') AS DOUBLE) AS pass_end_x,
    try_cast(json_extract(pass_end_location, '$[1]') AS DOUBLE) AS pass_end_y,
    try_cast(json_extract(carry_end_location, '$[0]') AS DOUBLE) AS carry_end_x,
    try_cast(json_extract(carry_end_location, '$[1]') AS DOUBLE) AS carry_end_y,
    pass_type::VARCHAR AS pass_type,
    pass_outcome::VARCHAR AS pass_outcome,
    pass_height::VARCHAR AS pass_height,
    coalesce(try_cast(pass_cross AS BOOLEAN), FALSE) AS pass_cross,
    coalesce(try_cast(pass_cut_back AS BOOLEAN), FALSE) AS pass_cut_back,
    coalesce(try_cast(pass_through_ball AS BOOLEAN), FALSE) AS pass_through_ball,
    coalesce(try_cast(pass_switch AS BOOLEAN), FALSE) AS pass_switch,
    coalesce(try_cast(pass_shot_assist AS BOOLEAN), FALSE) AS pass_shot_assist,
    coalesce(try_cast(pass_goal_assist AS BOOLEAN), FALSE) AS pass_goal_assist,
    pass_assisted_shot_id::VARCHAR AS pass_assisted_shot_id,
    pass_recipient::VARCHAR AS pass_recipient,
    try_cast(pass_recipient_id AS BIGINT) AS pass_recipient_id,
    try_cast(shot_statsbomb_xg AS DOUBLE) AS shot_xg,
    shot_type::VARCHAR AS shot_type,
    shot_outcome::VARCHAR AS shot_outcome,
    shot_key_pass_id::VARCHAR AS shot_key_pass_id,
    dribble_outcome::VARCHAR AS dribble_outcome,
    foul_committed_card::VARCHAR AS foul_committed_card,
    bad_behaviour_card::VARCHAR AS bad_behaviour_card
FROM raw.events
WHERE try_cast(period AS INTEGER) BETWEEN 1 AND 4;
