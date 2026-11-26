-- One chain per shooting team inside a StatsBomb possession. A turnover can
-- leave the next shot on the previous possession number; that shot is credited
-- to the shooter's team, not to the team that used to have the ball.
-- xGChain is the possession's shot xG, once per player who touched the ball.
-- xGBuildup is the same figure, except a shot or a key pass in that possession
-- zeroes it.

CREATE OR REPLACE TABLE staging.xg_chain AS
WITH shots AS (
    SELECT
        competition_key,
        match_id,
        possession,
        team_id,
        sum(shot_xg) AS shot_xg
    FROM staging.events
    WHERE type = 'Shot'
    GROUP BY 1, 2, 3, 4
),
involved AS (
    SELECT
        competition_key,
        match_id,
        possession,
        team_id,
        player_id,
        any_value(player) AS player_name
    FROM staging.events
    WHERE player_id IS NOT NULL
        AND type IN (
            'Pass',
            'Carry',
            'Dribble',
            'Shot',
            'Ball Receipt*',
            'Foul Won',
            'Miscontrol',
            'Dispossessed',
            'Ball Recovery',
            'Clearance',
            'Interception'
        )
    GROUP BY 1, 2, 3, 4, 5
),
shooters AS (
    SELECT DISTINCT competition_key, match_id, possession, team_id, player_id
    FROM staging.events
    WHERE type = 'Shot'
),
key_passers AS (
    SELECT DISTINCT competition_key, match_id, possession, team_id, player_id
    FROM staging.events
    WHERE type = 'Pass'
        AND (pass_shot_assist OR pass_goal_assist)
)
SELECT
    involved.competition_key,
    involved.match_id,
    involved.possession,
    involved.team_id,
    involved.player_id,
    involved.player_name,
    shots.shot_xg AS xg_chain,
    shooters.player_id IS NOT NULL AS is_shooter,
    key_passers.player_id IS NOT NULL AS is_key_passer,
    CASE
        WHEN shooters.player_id IS NOT NULL OR key_passers.player_id IS NOT NULL THEN 0
        ELSE shots.shot_xg
    END AS xg_buildup
FROM involved
INNER JOIN shots
    ON shots.competition_key = involved.competition_key
    AND shots.match_id = involved.match_id
    AND shots.possession = involved.possession
    AND shots.team_id = involved.team_id
LEFT JOIN shooters
    ON shooters.competition_key = involved.competition_key
    AND shooters.match_id = involved.match_id
    AND shooters.possession = involved.possession
    AND shooters.team_id = involved.team_id
    AND shooters.player_id = involved.player_id
LEFT JOIN key_passers
    ON key_passers.competition_key = involved.competition_key
    AND key_passers.match_id = involved.match_id
    AND key_passers.possession = involved.possession
    AND key_passers.team_id = involved.team_id
    AND key_passers.player_id = involved.player_id;

-- One credit per possession, taken from the shooters, against the match's shot xG.
CREATE OR REPLACE TABLE staging.xg_chain_audit AS
WITH credited AS (
    SELECT
        competition_key,
        match_id,
        possession,
        team_id,
        any_value(xg_chain) AS xg_chain
    FROM staging.xg_chain
    WHERE is_shooter
    GROUP BY 1, 2, 3, 4
),
shot_totals AS (
    SELECT competition_key, match_id, sum(shot_xg) AS shot_xg
    FROM staging.events
    WHERE type = 'Shot'
    GROUP BY 1, 2
),
credited_totals AS (
    SELECT competition_key, match_id, sum(xg_chain) AS xg_chain
    FROM credited
    GROUP BY 1, 2
)
SELECT
    shot_totals.competition_key,
    shot_totals.match_id,
    shot_totals.shot_xg,
    coalesce(credited_totals.xg_chain, 0) AS credited_xg,
    abs(shot_totals.shot_xg - coalesce(credited_totals.xg_chain, 0)) AS gap
FROM shot_totals
LEFT JOIN credited_totals
    ON credited_totals.competition_key = shot_totals.competition_key
    AND credited_totals.match_id = shot_totals.match_id;
