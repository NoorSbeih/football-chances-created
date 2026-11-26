-- Two splits of the same player-match rows.
-- Odd and even are the player's own matches, in date order. The first is odd.
-- First and second are the league calendar: the earlier half of the matches,
-- the same cut the expected-threat cross-fit uses.

CREATE OR REPLACE TABLE marts.player_halves AS
WITH played AS (
    SELECT
        competition_key,
        player_id,
        match_id,
        sum(minutes) AS minutes
    FROM marts.player_group_match
    GROUP BY 1, 2, 3
    HAVING sum(minutes) > 0
),
calendar AS (
    SELECT
        competition_key,
        try_cast(match_id AS BIGINT) AS match_id,
        match_date,
        row_number() OVER (
            PARTITION BY competition_key
            ORDER BY match_date, try_cast(match_id AS BIGINT)
        ) AS season_ord,
        count(*) OVER (PARTITION BY competition_key) AS season_n
    FROM raw.matches
),
dated AS (
    SELECT
        played.competition_key,
        played.player_id,
        played.match_id,
        calendar.match_date,
        row_number() OVER (
            PARTITION BY played.competition_key, played.player_id
            ORDER BY calendar.match_date, played.match_id
        ) AS appearance,
        calendar.season_ord,
        calendar.season_n
    FROM played
    INNER JOIN calendar
        ON calendar.competition_key = played.competition_key
        AND calendar.match_id = played.match_id
),
sides AS (
    SELECT
        competition_key,
        player_id,
        match_id,
        'odd_even' AS split,
        CASE WHEN appearance % 2 = 1 THEN 'odd' ELSE 'even' END AS side
    FROM dated
    UNION ALL
    SELECT
        competition_key,
        player_id,
        match_id,
        'season' AS split,
        CASE
            WHEN season_ord <= floor(season_n / 2) THEN 'first'
            ELSE 'second'
        END AS side
    FROM dated
)
SELECT
    sides.competition_key,
    sides.player_id,
    sides.split,
    sides.side,
    sum(played.minutes) AS minutes,
    sum(played.chances) AS chances,
    sum(played.xa) AS xa,
    sum(played.assists) AS assists,
    sum(played.sca) AS sca,
    sum(played.xt_added) AS xt_added,
    sum(played.xg_chain) AS xg_chain,
    sum(played.xg_buildup) AS xg_buildup,
    sum(played.progressive_passes) AS progressive_passes,
    sum(played.box_entries) AS box_entries,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.minutes ELSE 0 END)
        AS primary_minutes,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.chances ELSE 0 END)
        AS primary_chances,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.xa ELSE 0 END)
        AS primary_xa,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.assists ELSE 0 END)
        AS primary_assists,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.sca ELSE 0 END)
        AS primary_sca,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.xt_added ELSE 0 END)
        AS primary_xt_added,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.xg_chain ELSE 0 END)
        AS primary_xg_chain,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.xg_buildup ELSE 0 END)
        AS primary_xg_buildup,
    sum(
        CASE
            WHEN played.group_key = season.primary_group THEN played.progressive_passes
            ELSE 0
        END
    ) AS primary_progressive_passes,
    sum(CASE WHEN played.group_key = season.primary_group THEN played.box_entries ELSE 0 END)
        AS primary_box_entries
FROM sides
INNER JOIN marts.player_group_match AS played
    ON played.competition_key = sides.competition_key
    AND played.match_id = sides.match_id
    AND played.player_id = sides.player_id
INNER JOIN staging.player_primary AS season
    ON season.competition_key = sides.competition_key
    AND season.player_id = sides.player_id
GROUP BY sides.competition_key, sides.player_id, sides.split, sides.side;
