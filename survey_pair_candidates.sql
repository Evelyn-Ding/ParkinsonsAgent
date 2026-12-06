WITH nearby AS (
    SELECT s.health_code, s.created_ms AS survey_ms,
           b.record_id AS before_id, a.record_id AS after_id,
           MAX(ABS(b.created_ms - s.created_ms), ABS(a.created_ms - s.created_ms)) AS distance_ms,
           a.created_ms - b.created_ms AS gap_ms,
           ROW_NUMBER() OVER (
               PARTITION BY b.record_id, a.record_id
               ORDER BY ABS(s.created_ms - (b.created_ms + a.created_ms) / 2), s.created_ms
           ) AS survey_rank
    FROM voice_metadata AS b
    JOIN voice_metadata AS a
      ON a.health_code = b.health_code AND a.medication_state = 'after'
     AND a.created_ms > b.created_ms AND a.created_ms <= b.created_ms + :pair_ms
    JOIN survey AS s
      ON s.health_code = b.health_code
     AND s.created_ms BETWEEN b.created_ms - :window_ms - :pair_ms
                          AND a.created_ms + :window_ms + :pair_ms
    WHERE b.medication_state = 'before'
)
SELECT health_code, survey_ms, before_id, after_id, distance_ms, gap_ms
FROM nearby
WHERE survey_rank = 1 AND distance_ms <= :window_ms
ORDER BY distance_ms, gap_ms, health_code, survey_ms, before_id, after_id;
