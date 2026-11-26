-- Minutes from lineup spells.
-- `from` / `to` are broadcast clocks (`91:05` is minute 91). Event `timestamp`
-- resets every period. A null `to` runs to the last event of the spell's end
-- period, so stoppage counts.
-- A half-time tactical shift can be stored with the later period first. The
-- position list is still the order they were played, so the boundary clocks
-- are sorted and that order is kept.

CREATE OR REPLACE TABLE staging.periods AS
WITH timed AS (
    SELECT
        competition_key,
        match_id,
        period,
        timestamp_s,
        minute * 60 + second AS broadcast_s,
        type
    FROM staging.events
    WHERE timestamp_s IS NOT NULL
),
anchors AS (
    SELECT *
    FROM timed
    QUALIFY row_number() OVER (
        PARTITION BY competition_key, match_id, period
        ORDER BY (type = 'Half Start') DESC, timestamp_s
    ) = 1
)
SELECT
    anchors.competition_key,
    anchors.match_id,
    anchors.period,
    anchors.broadcast_s - anchors.timestamp_s AS origin_s,
    max(timed.timestamp_s) AS length_s
FROM anchors
INNER JOIN timed
    ON timed.competition_key = anchors.competition_key
    AND timed.match_id = anchors.match_id
    AND timed.period = anchors.period
GROUP BY 1, 2, 3, 4;

CREATE OR REPLACE TABLE staging.period_clock AS
SELECT
    competition_key,
    match_id,
    period,
    origin_s,
    length_s,
    coalesce(
        sum(length_s) OVER (
            PARTITION BY competition_key, match_id
            ORDER BY period
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ),
        0
    ) AS offset_s
FROM staging.periods;

CREATE OR REPLACE TABLE staging.lineup_spells AS
WITH spells AS (
    SELECT
        lineups.competition_key,
        try_cast(lineups.match_id AS BIGINT) AS match_id,
        try_cast(lineups.team_id AS BIGINT) AS team_id,
        lineups.team_name::VARCHAR AS team_name,
        try_cast(lineups.player_id AS BIGINT) AS player_id,
        lineups.player_name::VARCHAR AS player_name,
        spell_ord::INTEGER AS spell_ord,
        json_extract_string(spell, '$.position') AS position_name,
        json_extract_string(spell, '$.from') AS from_clock,
        json_extract_string(spell, '$.to') AS to_clock,
        try_cast(json_extract_string(spell, '$.from_period') AS INTEGER) AS from_period,
        try_cast(json_extract_string(spell, '$.to_period') AS INTEGER) AS to_period,
        json_extract_string(spell, '$.start_reason') AS start_reason,
        json_extract_string(spell, '$.end_reason') AS end_reason
    FROM raw.lineups AS lineups
    CROSS JOIN LATERAL unnest(from_json(lineups.positions, '["JSON"]'))
        WITH ORDINALITY AS extracted(spell, spell_ord)
    WHERE lineups.positions IS NOT NULL
),
bounds AS (
    SELECT
        spells.*,
        from_clock.origin_s AS from_origin_s,
        from_clock.offset_s AS from_offset_s,
        coalesce(spells.to_period, match_end.period) AS end_period
    FROM spells
    INNER JOIN staging.period_clock AS from_clock
        ON from_clock.competition_key = spells.competition_key
        AND from_clock.match_id = spells.match_id
        AND from_clock.period = spells.from_period
    INNER JOIN staging.period_clock AS match_end
        ON match_end.competition_key = spells.competition_key
        AND match_end.match_id = spells.match_id
    QUALIFY row_number() OVER (
        PARTITION BY spells.competition_key, spells.match_id, spells.player_id, spells.spell_ord
        ORDER BY match_end.period DESC
    ) = 1
)
SELECT
    bounds.competition_key,
    bounds.match_id,
    bounds.team_id,
    bounds.team_name,
    bounds.player_id,
    bounds.player_name,
    bounds.spell_ord,
    bounds.position_name,
    bounds.start_reason,
    bounds.end_reason,
    bounds.from_offset_s + greatest(parse_clock(bounds.from_clock) - bounds.from_origin_s, 0) AS start_s,
    end_clock.offset_s + CASE
        WHEN bounds.to_clock IS NULL THEN end_clock.length_s
        ELSE greatest(parse_clock(bounds.to_clock) - end_clock.origin_s, 0)
    END AS end_s
FROM bounds
INNER JOIN staging.period_clock AS end_clock
    ON end_clock.competition_key = bounds.competition_key
    AND end_clock.match_id = bounds.match_id
    AND end_clock.period = bounds.end_period;

CREATE OR REPLACE TABLE staging.player_spells AS
WITH departures AS (
    -- A substitution or a sending-off ends the spell. The lineup sometimes
    -- keeps a later tactical-shift row, or keeps the player on after he
    -- returns from treatment and is replaced at that moment.
    SELECT
        events.competition_key,
        events.match_id,
        events.player_id,
        min(
            clock.offset_s
            + greatest(events.minute * 60 + events.second - clock.origin_s, 0)
        ) AS left_s
    FROM staging.events AS events
    INNER JOIN staging.period_clock AS clock
        ON clock.competition_key = events.competition_key
        AND clock.match_id = events.match_id
        AND clock.period = events.period
    WHERE events.player_id IS NOT NULL
        AND (
            events.type = 'Substitution'
            OR events.foul_committed_card IN ('Red Card', 'Second Yellow')
            OR events.bad_behaviour_card IN ('Red Card', 'Second Yellow')
        )
    GROUP BY 1, 2, 3
),
active AS (
    SELECT
        spells.competition_key,
        spells.match_id,
        spells.team_id,
        spells.team_name,
        spells.player_id,
        spells.player_name,
        spells.spell_ord,
        spells.position_name,
        spells.start_s,
        least(spells.end_s, coalesce(departures.left_s, spells.end_s)) AS end_s
    FROM staging.lineup_spells AS spells
    LEFT JOIN departures
        ON departures.competition_key = spells.competition_key
        AND departures.match_id = spells.match_id
        AND departures.player_id = spells.player_id
    WHERE departures.left_s IS NULL
        OR spells.start_s <= departures.left_s + 1e-6
),
chains AS (
    SELECT
        competition_key,
        match_id,
        team_id,
        any_value(team_name) AS team_name,
        player_id,
        any_value(player_name) AS player_name,
        list(position_name ORDER BY spell_ord) AS positions,
        list_prepend(
            list(start_s ORDER BY spell_ord)[1],
            list(end_s ORDER BY spell_ord)
        ) AS points
    FROM active
    GROUP BY competition_key, match_id, team_id, player_id
),
fixed AS (
    SELECT
        *,
        list_sort(points) AS sorted_points,
        points <> list_sort(points) AS reordered
    FROM chains
),
intervals AS (
    SELECT
        fixed.competition_key,
        fixed.match_id,
        fixed.team_id,
        fixed.team_name,
        fixed.player_id,
        fixed.player_name,
        spell_ord,
        fixed.positions[spell_ord] AS position_name,
        CASE
            WHEN fixed.reordered THEN fixed.sorted_points[spell_ord]
            ELSE fixed.points[spell_ord]
        END AS from_s,
        CASE
            WHEN fixed.reordered THEN fixed.sorted_points[spell_ord + 1]
            ELSE fixed.points[spell_ord + 1]
        END AS to_s,
        fixed.reordered
    FROM fixed
    CROSS JOIN LATERAL unnest(generate_series(1, len(fixed.positions))) AS span(spell_ord)
)
SELECT
    intervals.competition_key,
    intervals.match_id,
    intervals.team_id,
    intervals.team_name,
    intervals.player_id,
    intervals.player_name,
    intervals.spell_ord,
    intervals.position_name,
    groups.group_key,
    coalesce(groups.excluded, FALSE) AS excluded,
    intervals.from_s,
    intervals.to_s,
    (intervals.to_s - intervals.from_s) / 60.0 AS minutes,
    intervals.reordered
FROM intervals
LEFT JOIN staging.position_groups AS groups
    ON groups.position_name = intervals.position_name;

CREATE OR REPLACE TABLE staging.player_minutes AS
SELECT
    competition_key,
    match_id,
    team_id,
    any_value(team_name) AS team_name,
    player_id,
    any_value(player_name) AS player_name,
    group_key,
    any_value(excluded) AS excluded,
    sum(minutes) AS minutes
FROM staging.player_spells
GROUP BY competition_key, match_id, team_id, player_id, group_key;

CREATE OR REPLACE TABLE staging.player_primary AS
WITH outfield AS (
    SELECT
        competition_key,
        player_id,
        any_value(player_name) AS player_name,
        group_key,
        sum(minutes) AS minutes
    FROM staging.player_minutes
    WHERE NOT excluded AND group_key IS NOT NULL
    GROUP BY competition_key, player_id, group_key
),
ranked AS (
    SELECT
        *,
        sum(minutes) OVER (PARTITION BY competition_key, player_id) AS total_minutes,
        row_number() OVER (
            PARTITION BY competition_key, player_id
            ORDER BY minutes DESC, group_key
        ) AS group_rank
    FROM outfield
)
SELECT
    competition_key,
    player_id,
    player_name,
    total_minutes,
    minutes AS primary_minutes,
    minutes / total_minutes AS primary_share,
    CASE
        WHEN minutes + 1e-6 >= total_minutes * (SELECT primary_share FROM staging.thresholds)
            THEN group_key
        ELSE 'mixed'
    END AS primary_group,
    total_minutes >= (SELECT minutes_floor FROM staging.thresholds) AS in_study
FROM ranked
WHERE group_rank = 1;

CREATE OR REPLACE TABLE staging.team_minutes AS
WITH lengths AS (
    SELECT
        competition_key,
        match_id,
        sum(length_s) / 60.0 AS match_minutes
    FROM staging.periods
    GROUP BY 1, 2
),
sides AS (
    SELECT
        competition_key,
        match_id,
        team_id,
        any_value(team_name) AS team_name,
        sum(minutes) AS minutes
    FROM staging.player_minutes
    GROUP BY 1, 2, 3
),
losses AS (
    SELECT
        events.competition_key,
        events.match_id,
        events.team_id,
        events.player_id,
        min(
            clock.offset_s
            + greatest(events.minute * 60 + events.second - clock.origin_s, 0)
        ) / 60.0 AS left_minute
    FROM staging.events AS events
    INNER JOIN staging.period_clock AS clock
        ON clock.competition_key = events.competition_key
        AND clock.match_id = events.match_id
        AND clock.period = events.period
    WHERE events.foul_committed_card IN ('Red Card', 'Second Yellow')
        OR events.bad_behaviour_card IN ('Red Card', 'Second Yellow')
    GROUP BY 1, 2, 3, 4
    UNION ALL
    SELECT
        competition_key,
        match_id,
        team_id,
        player_id,
        max(end_s) / 60.0 AS left_minute
    FROM staging.lineup_spells
    WHERE end_reason = 'Player Off (Permanent)'
    GROUP BY 1, 2, 3, 4
),
explained AS (
    SELECT
        losses.competition_key,
        losses.match_id,
        losses.team_id,
        sum(lengths.match_minutes - losses.left_minute) AS minutes
    FROM losses
    INNER JOIN lengths
        ON lengths.competition_key = losses.competition_key
        AND lengths.match_id = losses.match_id
    GROUP BY 1, 2, 3
)
SELECT
    sides.competition_key,
    sides.match_id,
    sides.team_id,
    sides.team_name,
    sides.minutes,
    lengths.match_minutes,
    11 * lengths.match_minutes AS expected_minutes,
    abs(sides.minutes - 11 * lengths.match_minutes) AS gap_minutes,
    abs(sides.minutes - 11 * lengths.match_minutes)
        - coalesce(explained.minutes, 0) <= 1
        AND coalesce(explained.minutes, 0) > 0 AS dismissal
FROM sides
INNER JOIN lengths
    ON lengths.competition_key = sides.competition_key
    AND lengths.match_id = sides.match_id
LEFT JOIN explained
    ON explained.competition_key = sides.competition_key
    AND explained.match_id = sides.match_id
    AND explained.team_id = sides.team_id;
