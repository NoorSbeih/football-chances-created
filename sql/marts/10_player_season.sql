-- One row per player per match per position group, then one row per player-season.
-- An event belongs to the spell that contains its broadcast clock. Overall
-- rates use every outfield minute. Position rates use only the minutes and
-- the events in the player's primary group.

CREATE SCHEMA IF NOT EXISTS marts;

CREATE OR REPLACE TABLE marts.event_group AS
WITH first_touch AS (
    SELECT
        competition_key,
        match_id,
        id AS event_id,
        player_id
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
    QUALIFY row_number() OVER (
        PARTITION BY competition_key, match_id, possession, player_id
        ORDER BY index
    ) = 1
),
needed AS (
    SELECT competition_key, match_id, pass_id AS event_id, passer_id AS player_id
    FROM staging.key_passes
    UNION
    SELECT competition_key, match_id, action_id, player_id
    FROM staging.sca
    UNION
    SELECT competition_key, match_id, pass_id, player_id
    FROM staging.progressive_passes
    UNION
    SELECT competition_key, match_id, action_id, player_id
    FROM staging.box_entries
    UNION
    SELECT
        actions.competition_key,
        actions.match_id,
        actions.event_id,
        events.player_id
    FROM xt.actions AS actions
    INNER JOIN staging.events AS events
        ON events.competition_key = actions.competition_key
        AND events.match_id = actions.match_id
        AND events.id = actions.event_id
    WHERE events.player_id IS NOT NULL
    UNION
    SELECT competition_key, match_id, event_id, player_id
    FROM first_touch
),
clocked AS (
    SELECT
        needed.competition_key,
        needed.match_id,
        needed.event_id,
        needed.player_id,
        clock.offset_s
            + greatest(events.minute * 60 + events.second - clock.origin_s, 0) AS t
    FROM needed
    INNER JOIN staging.events AS events
        ON events.competition_key = needed.competition_key
        AND events.match_id = needed.match_id
        AND events.id = needed.event_id
    INNER JOIN staging.period_clock AS clock
        ON clock.competition_key = events.competition_key
        AND clock.match_id = events.match_id
        AND clock.period = events.period
)
SELECT
    clocked.competition_key,
    clocked.match_id,
    clocked.event_id,
    clocked.player_id,
    spells.group_key
FROM clocked
LEFT JOIN staging.player_spells AS spells
    ON spells.competition_key = clocked.competition_key
    AND spells.match_id = clocked.match_id
    AND spells.player_id = clocked.player_id
    AND spells.from_s <= clocked.t + 1e-6
    AND clocked.t <= spells.to_s + 1e-6
QUALIFY row_number() OVER (
    PARTITION BY clocked.competition_key, clocked.match_id, clocked.event_id
    ORDER BY spells.from_s DESC NULLS LAST
) = 1;

CREATE OR REPLACE TABLE marts.first_touch AS
SELECT
    competition_key,
    match_id,
    possession,
    player_id,
    id AS event_id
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
QUALIFY row_number() OVER (
    PARTITION BY competition_key, match_id, possession, player_id
    ORDER BY index
) = 1;

CREATE OR REPLACE TABLE marts.player_group_match AS
WITH minutes AS (
    SELECT
        competition_key,
        match_id,
        player_id,
        any_value(player_name) AS player_name,
        team_id,
        any_value(team_name) AS team_name,
        group_key,
        sum(minutes) AS minutes
    FROM staging.player_minutes
    WHERE NOT excluded AND group_key IS NOT NULL
    GROUP BY competition_key, match_id, player_id, team_id, group_key
),
chances AS (
    SELECT
        key_passes.competition_key,
        key_passes.match_id,
        key_passes.passer_id AS player_id,
        any_value(key_passes.passer_name) AS player_name,
        any_value(key_passes.team_id) AS team_id,
        any_value(key_passes.team_name) AS team_name,
        grouped.group_key,
        count(*) AS chances,
        sum(key_passes.xa) AS xa,
        count(*) FILTER (WHERE events.pass_goal_assist) AS assists,
        count(*) FILTER (WHERE key_passes.dead_ball) AS dead_ball,
        count(*) FILTER (WHERE key_passes.is_cross) AS crosses,
        count(*) FILTER (WHERE key_passes.low_quality) AS low_quality,
        count(*) FILTER (WHERE key_passes.open_play) AS open_play
    FROM staging.key_passes AS key_passes
    INNER JOIN staging.events AS events
        ON events.competition_key = key_passes.competition_key
        AND events.match_id = key_passes.match_id
        AND events.id = key_passes.pass_id
    LEFT JOIN marts.event_group AS grouped
        ON grouped.competition_key = key_passes.competition_key
        AND grouped.match_id = key_passes.match_id
        AND grouped.event_id = key_passes.pass_id
    GROUP BY key_passes.competition_key, key_passes.match_id, key_passes.passer_id, grouped.group_key
),
sca AS (
    SELECT
        sca.competition_key,
        sca.match_id,
        sca.player_id,
        any_value(sca.player_name) AS player_name,
        any_value(sca.team_id) AS team_id,
        any_value(sca.team_name) AS team_name,
        grouped.group_key,
        count(*) AS sca
    FROM staging.sca AS sca
    LEFT JOIN marts.event_group AS grouped
        ON grouped.competition_key = sca.competition_key
        AND grouped.match_id = sca.match_id
        AND grouped.event_id = sca.action_id
    GROUP BY sca.competition_key, sca.match_id, sca.player_id, grouped.group_key
),
threat AS (
    SELECT
        actions.competition_key,
        actions.match_id,
        events.player_id,
        any_value(events.player) AS player_name,
        any_value(events.team_id) AS team_id,
        any_value(events.team) AS team_name,
        grouped.group_key,
        sum(actions.xt_added) AS xt_added
    FROM xt.actions AS actions
    INNER JOIN staging.events AS events
        ON events.competition_key = actions.competition_key
        AND events.match_id = actions.match_id
        AND events.id = actions.event_id
    LEFT JOIN marts.event_group AS grouped
        ON grouped.competition_key = actions.competition_key
        AND grouped.match_id = actions.match_id
        AND grouped.event_id = actions.event_id
    WHERE events.player_id IS NOT NULL
    GROUP BY actions.competition_key, actions.match_id, events.player_id, grouped.group_key
),
chains AS (
    SELECT
        chain.competition_key,
        chain.match_id,
        chain.player_id,
        any_value(chain.player_name) AS player_name,
        any_value(chain.team_id) AS team_id,
        grouped.group_key,
        sum(chain.xg_chain) AS xg_chain,
        sum(chain.xg_buildup) AS xg_buildup
    FROM staging.xg_chain AS chain
    INNER JOIN marts.first_touch AS touch
        ON touch.competition_key = chain.competition_key
        AND touch.match_id = chain.match_id
        AND touch.possession = chain.possession
        AND touch.player_id = chain.player_id
    LEFT JOIN marts.event_group AS grouped
        ON grouped.competition_key = touch.competition_key
        AND grouped.match_id = touch.match_id
        AND grouped.event_id = touch.event_id
    GROUP BY chain.competition_key, chain.match_id, chain.player_id, grouped.group_key
),
progressive AS (
    SELECT
        passes.competition_key,
        passes.match_id,
        passes.player_id,
        any_value(passes.player_name) AS player_name,
        any_value(passes.team_id) AS team_id,
        any_value(passes.team_name) AS team_name,
        grouped.group_key,
        count(*) AS progressive_passes
    FROM staging.progressive_passes AS passes
    LEFT JOIN marts.event_group AS grouped
        ON grouped.competition_key = passes.competition_key
        AND grouped.match_id = passes.match_id
        AND grouped.event_id = passes.pass_id
    GROUP BY passes.competition_key, passes.match_id, passes.player_id, grouped.group_key
),
entries AS (
    SELECT
        entries.competition_key,
        entries.match_id,
        entries.player_id,
        any_value(entries.player_name) AS player_name,
        any_value(entries.team_id) AS team_id,
        any_value(entries.team_name) AS team_name,
        grouped.group_key,
        count(*) AS box_entries
    FROM staging.box_entries AS entries
    LEFT JOIN marts.event_group AS grouped
        ON grouped.competition_key = entries.competition_key
        AND grouped.match_id = entries.match_id
        AND grouped.event_id = entries.action_id
    GROUP BY entries.competition_key, entries.match_id, entries.player_id, grouped.group_key
),
keys AS (
    -- GROUP BY has to wrap the union. On the last SELECT alone it does not
    -- collapse the earlier copies, and the joins then repeat every chance.
    SELECT competition_key, match_id, player_id, group_key
    FROM (
        SELECT competition_key, match_id, player_id, group_key FROM minutes
        UNION ALL
        SELECT competition_key, match_id, player_id, group_key FROM chances
        UNION ALL
        SELECT competition_key, match_id, player_id, group_key FROM sca
        UNION ALL
        SELECT competition_key, match_id, player_id, group_key FROM threat
        UNION ALL
        SELECT competition_key, match_id, player_id, group_key FROM chains
        UNION ALL
        SELECT competition_key, match_id, player_id, group_key FROM progressive
        UNION ALL
        SELECT competition_key, match_id, player_id, group_key FROM entries
    )
    GROUP BY 1, 2, 3, 4
)
SELECT
    keys.competition_key,
    keys.match_id,
    keys.player_id,
    coalesce(
        minutes.player_name,
        chances.player_name,
        sca.player_name,
        threat.player_name,
        chains.player_name,
        progressive.player_name,
        entries.player_name
    ) AS player_name,
    coalesce(
        minutes.team_id,
        chances.team_id,
        sca.team_id,
        threat.team_id,
        chains.team_id,
        progressive.team_id,
        entries.team_id
    ) AS team_id,
    coalesce(
        minutes.team_name,
        chances.team_name,
        sca.team_name,
        threat.team_name,
        progressive.team_name,
        entries.team_name
    ) AS team_name,
    keys.group_key,
    coalesce(minutes.minutes, 0) AS minutes,
    coalesce(chances.chances, 0) AS chances,
    coalesce(chances.xa, 0) AS xa,
    coalesce(chances.assists, 0) AS assists,
    coalesce(chances.dead_ball, 0) AS dead_ball,
    coalesce(chances.crosses, 0) AS crosses,
    coalesce(chances.low_quality, 0) AS low_quality,
    coalesce(chances.open_play, 0) AS open_play,
    coalesce(sca.sca, 0) AS sca,
    coalesce(threat.xt_added, 0) AS xt_added,
    coalesce(chains.xg_chain, 0) AS xg_chain,
    coalesce(chains.xg_buildup, 0) AS xg_buildup,
    coalesce(progressive.progressive_passes, 0) AS progressive_passes,
    coalesce(entries.box_entries, 0) AS box_entries
FROM keys
LEFT JOIN minutes
    ON minutes.competition_key = keys.competition_key
    AND minutes.match_id = keys.match_id
    AND minutes.player_id = keys.player_id
    AND minutes.group_key IS NOT DISTINCT FROM keys.group_key
LEFT JOIN chances
    ON chances.competition_key = keys.competition_key
    AND chances.match_id = keys.match_id
    AND chances.player_id = keys.player_id
    AND chances.group_key IS NOT DISTINCT FROM keys.group_key
LEFT JOIN sca
    ON sca.competition_key = keys.competition_key
    AND sca.match_id = keys.match_id
    AND sca.player_id = keys.player_id
    AND sca.group_key IS NOT DISTINCT FROM keys.group_key
LEFT JOIN threat
    ON threat.competition_key = keys.competition_key
    AND threat.match_id = keys.match_id
    AND threat.player_id = keys.player_id
    AND threat.group_key IS NOT DISTINCT FROM keys.group_key
LEFT JOIN chains
    ON chains.competition_key = keys.competition_key
    AND chains.match_id = keys.match_id
    AND chains.player_id = keys.player_id
    AND chains.group_key IS NOT DISTINCT FROM keys.group_key
LEFT JOIN progressive
    ON progressive.competition_key = keys.competition_key
    AND progressive.match_id = keys.match_id
    AND progressive.player_id = keys.player_id
    AND progressive.group_key IS NOT DISTINCT FROM keys.group_key
LEFT JOIN entries
    ON entries.competition_key = keys.competition_key
    AND entries.match_id = keys.match_id
    AND entries.player_id = keys.player_id
    AND entries.group_key IS NOT DISTINCT FROM keys.group_key;

CREATE OR REPLACE TABLE marts.player_season AS
WITH totals AS (
    SELECT
        competition_key,
        player_id,
        any_value(player_name) AS player_name,
        sum(minutes) AS minutes,
        sum(chances) AS chances,
        sum(xa) AS xa,
        sum(assists) AS assists,
        sum(dead_ball) AS dead_ball,
        sum(crosses) AS crosses,
        sum(low_quality) AS low_quality,
        sum(open_play) AS open_play,
        sum(sca) AS sca,
        sum(xt_added) AS xt_added,
        sum(xg_chain) AS xg_chain,
        sum(xg_buildup) AS xg_buildup,
        sum(progressive_passes) AS progressive_passes,
        sum(box_entries) AS box_entries
    FROM marts.player_group_match
    GROUP BY 1, 2
),
teams AS (
    SELECT competition_key, player_id, team_id, team_name
    FROM (
        SELECT
            competition_key,
            player_id,
            team_id,
            any_value(team_name) AS team_name,
            sum(minutes) AS minutes
        FROM staging.player_minutes
        WHERE NOT excluded AND group_key IS NOT NULL
        GROUP BY 1, 2, 3
    )
    QUALIFY row_number() OVER (
        PARTITION BY competition_key, player_id
        ORDER BY minutes DESC, team_id
    ) = 1
),
positioned AS (
    SELECT
        played.competition_key,
        played.player_id,
        sum(played.chances) AS chances,
        sum(played.xa) AS xa,
        sum(played.assists) AS assists,
        sum(played.dead_ball) AS dead_ball,
        sum(played.crosses) AS crosses,
        sum(played.low_quality) AS low_quality,
        sum(played.open_play) AS open_play,
        sum(played.sca) AS sca,
        sum(played.xt_added) AS xt_added,
        sum(played.xg_chain) AS xg_chain,
        sum(played.xg_buildup) AS xg_buildup,
        sum(played.progressive_passes) AS progressive_passes,
        sum(played.box_entries) AS box_entries
    FROM marts.player_group_match AS played
    INNER JOIN staging.player_primary AS season
        ON season.competition_key = played.competition_key
        AND season.player_id = played.player_id
        AND season.primary_group = played.group_key
    GROUP BY 1, 2
)
SELECT
    season.competition_key,
    season.player_id,
    season.player_name,
    teams.team_id,
    teams.team_name,
    season.total_minutes AS minutes,
    season.primary_minutes,
    season.primary_group,
    season.in_study,
    coalesce(totals.chances, 0) AS chances,
    coalesce(totals.xa, 0) AS xa,
    coalesce(totals.assists, 0) AS assists,
    coalesce(totals.dead_ball, 0) AS dead_ball,
    coalesce(totals.crosses, 0) AS crosses,
    coalesce(totals.low_quality, 0) AS low_quality,
    coalesce(totals.open_play, 0) AS open_play,
    coalesce(totals.sca, 0) AS sca,
    coalesce(totals.xt_added, 0) AS xt_added,
    coalesce(totals.xg_chain, 0) AS xg_chain,
    coalesce(totals.xg_buildup, 0) AS xg_buildup,
    coalesce(totals.progressive_passes, 0) AS progressive_passes,
    coalesce(totals.box_entries, 0) AS box_entries,
    coalesce(totals.chances, 0) / nullif(season.total_minutes, 0) * 90 AS chances_per_90,
    coalesce(totals.xa, 0) / nullif(season.total_minutes, 0) * 90 AS xa_per_90,
    coalesce(totals.assists, 0) / nullif(season.total_minutes, 0) * 90 AS assists_per_90,
    coalesce(totals.sca, 0) / nullif(season.total_minutes, 0) * 90 AS sca_per_90,
    coalesce(totals.xt_added, 0) / nullif(season.total_minutes, 0) * 90 AS xt_per_90,
    coalesce(totals.xg_chain, 0) / nullif(season.total_minutes, 0) * 90 AS xg_chain_per_90,
    coalesce(totals.xg_buildup, 0) / nullif(season.total_minutes, 0) * 90 AS xg_buildup_per_90,
    coalesce(totals.progressive_passes, 0) / nullif(season.total_minutes, 0) * 90
        AS progressive_per_90,
    coalesce(totals.box_entries, 0) / nullif(season.total_minutes, 0) * 90 AS box_entries_per_90,
    coalesce(positioned.chances, 0) AS primary_chances,
    coalesce(positioned.xa, 0) AS primary_xa,
    coalesce(positioned.assists, 0) AS primary_assists,
    coalesce(positioned.dead_ball, 0) AS primary_dead_ball,
    coalesce(positioned.crosses, 0) AS primary_crosses,
    coalesce(positioned.low_quality, 0) AS primary_low_quality,
    coalesce(positioned.open_play, 0) AS primary_open_play,
    coalesce(positioned.sca, 0) AS primary_sca,
    coalesce(positioned.xt_added, 0) AS primary_xt_added,
    coalesce(positioned.xg_chain, 0) AS primary_xg_chain,
    coalesce(positioned.xg_buildup, 0) AS primary_xg_buildup,
    coalesce(positioned.progressive_passes, 0) AS primary_progressive_passes,
    coalesce(positioned.box_entries, 0) AS primary_box_entries,
    coalesce(positioned.chances, 0) / nullif(season.primary_minutes, 0) * 90
        AS primary_chances_per_90,
    coalesce(positioned.xa, 0) / nullif(season.primary_minutes, 0) * 90 AS primary_xa_per_90,
    coalesce(positioned.assists, 0) / nullif(season.primary_minutes, 0) * 90
        AS primary_assists_per_90,
    coalesce(positioned.sca, 0) / nullif(season.primary_minutes, 0) * 90 AS primary_sca_per_90,
    coalesce(positioned.xt_added, 0) / nullif(season.primary_minutes, 0) * 90 AS primary_xt_per_90,
    coalesce(positioned.xg_chain, 0) / nullif(season.primary_minutes, 0) * 90
        AS primary_xg_chain_per_90,
    coalesce(positioned.xg_buildup, 0) / nullif(season.primary_minutes, 0) * 90
        AS primary_xg_buildup_per_90,
    coalesce(positioned.progressive_passes, 0) / nullif(season.primary_minutes, 0) * 90
        AS primary_progressive_per_90,
    coalesce(positioned.box_entries, 0) / nullif(season.primary_minutes, 0) * 90
        AS primary_box_entries_per_90
FROM staging.player_primary AS season
LEFT JOIN totals
    ON totals.competition_key = season.competition_key
    AND totals.player_id = season.player_id
LEFT JOIN teams
    ON teams.competition_key = season.competition_key
    AND teams.player_id = season.player_id
LEFT JOIN positioned
    ON positioned.competition_key = season.competition_key
    AND positioned.player_id = season.player_id;
