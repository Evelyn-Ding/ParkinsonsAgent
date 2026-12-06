"""Compare a selected voice cohort with mPower tapping metadata in SQLite."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from parkinsons_model import (
    AFTER, BEFORE, DAY_MS, PAIR_MS, read_csv, stage_cohort, surveys_by_person, voice_timestamp,
)

SAMPLES = "tapping_results.json.TappingSamples"

AUDIT_SCHEMA = """
CREATE TABLE tapping_recording (
    record_id TEXT PRIMARY KEY NOT NULL,
    health_code TEXT NOT NULL,
    created_ms INTEGER NOT NULL CHECK (created_ms > 0),
    medication_state TEXT NOT NULL CHECK (medication_state IN ('before', 'after', 'other')),
    samples_handle TEXT NOT NULL
);
CREATE INDEX tapping_lookup ON tapping_recording (health_code, medication_state, created_ms);

CREATE TABLE pilot_voice_visit (
    health_code TEXT NOT NULL,
    survey_ms INTEGER NOT NULL,
    before_ms INTEGER NOT NULL,
    after_ms INTEGER NOT NULL CHECK (after_ms > before_ms),
    PRIMARY KEY (health_code, survey_ms),
    FOREIGN KEY (health_code, survey_ms) REFERENCES survey(health_code, created_ms)
);
"""

OVERLAP_QUERY = """
WITH visit_overlap AS (
    SELECT v.health_code, v.survey_ms,
        EXISTS (
            SELECT 1 FROM tapping_recording AS t
            WHERE t.health_code = v.health_code AND t.samples_handle <> ''
              AND t.created_ms BETWEEN v.survey_ms - :window AND v.survey_ms + :window
        ) AS has_tap,
        EXISTS (
            SELECT 1 FROM tapping_recording AS b
            JOIN tapping_recording AS a
              ON a.health_code = b.health_code AND a.medication_state = 'after'
             AND a.created_ms > b.created_ms AND a.created_ms <= b.created_ms + :gap
             AND a.samples_handle <> ''
            WHERE b.health_code = v.health_code AND b.medication_state = 'before'
              AND b.samples_handle <> ''
              AND b.created_ms >= v.survey_ms - :window
              AND a.created_ms <= v.survey_ms + :window
        ) AS has_tap_pair
    FROM pilot_voice_visit AS v
)
SELECT COUNT(*) AS visits_with_tap,
       COUNT(DISTINCT health_code) AS participants_with_tap,
       COALESCE(SUM(has_tap_pair), 0) AS visits_with_tap_pair,
       COUNT(DISTINCT CASE WHEN has_tap_pair THEN health_code END) AS participants_with_tap_pair,
       (SELECT COUNT(*) FROM (
           SELECT health_code FROM visit_overlap WHERE has_tap_pair
           GROUP BY health_code HAVING MAX(survey_ms) - MIN(survey_ms) >= :thirty_days
       )) AS participants_with_tap_pairs_at_two_visits_at_least_30_days_apart
FROM visit_overlap
WHERE has_tap
"""


def medication_state(value):
    return {BEFORE: "before", AFTER: "after"}.get((value or "").strip().casefold(), "other")


def load_pilot_visits(db, manifest_path, window_ms):
    fields = ("healthCode", "recordId", "createdOn", "medTimepoint", "audio_audio.m4a")
    rows = list(read_csv(manifest_path, fields))
    if len(rows) % 2:
        raise ValueError("The selected voice manifest must have two rows per pair.")
    times = {row["recordId"]: voice_timestamp(row["createdOn"]) for row in rows}
    db.executescript(Path(__file__).with_name("select_voice.sql").read_text(encoding="utf-8"))
    db.executemany(
        "INSERT INTO voice_metadata VALUES (?, ?, ?, ?, ?)",
        ((row["recordId"], row["healthCode"], times[row["recordId"]],
          medication_state(row["medTimepoint"]), row["audio_audio.m4a"]) for row in rows),
    )
    query = Path(__file__).with_name("survey_pair_candidates.sql").read_text(encoding="utf-8")
    candidates = {(before, after): (person, when) for person, when, before, after, _, _ in
                  db.execute(query, {"pair_ms": PAIR_MS, "window_ms": window_ms})}
    visits = []
    for first, second in zip(rows[::2], rows[1::2]):
        before, after = first["recordId"], second["recordId"]
        if (before, after) not in candidates:
            raise ValueError("A selected voice pair did not match a survey within the supplied window.")
        person, when = candidates[before, after]
        visits.append((person, when, times[before], times[after]))
    db.executemany("INSERT INTO pilot_voice_visit VALUES (?, ?, ?, ?)", visits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("survey", "voice", "tapping"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    parser.add_argument("--survey-window-days", type=int, default=14)
    args = parser.parse_args()
    if args.survey_window_days < 1:
        parser.error("The survey window must be at least one day.")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        stage_cohort(db, surveys_by_person(args.survey), {})
        db.executescript(AUDIT_SCHEMA)
        load_pilot_visits(db, args.voice, args.survey_window_days * DAY_MS)
        fields = ("recordId", "healthCode", "createdOn", "medTimepoint", SAMPLES)
        db.executemany(
            "INSERT INTO tapping_recording VALUES (?, ?, ?, ?, ?)",
            ((r["recordId"], r["healthCode"], voice_timestamp(r["createdOn"]),
              medication_state(r["medTimepoint"]), r[SAMPLES] or "")
             for r in read_csv(args.tapping, fields)),
        )
        result = dict(db.execute("""
            SELECT COUNT(*) AS voice_visits, COUNT(DISTINCT v.health_code) AS voice_participants,
                   COUNT(DISTINCT CASE WHEN EXISTS (
                       SELECT 1 FROM tapping_recording AS t WHERE t.health_code = v.health_code
                   ) THEN v.health_code END) AS voice_participants_with_any_tapping
            FROM pilot_voice_visit AS v
        """).fetchone())
        result["survey_windows_days"] = {
            days: dict(db.execute(OVERLAP_QUERY, {"window": days * DAY_MS, "gap": PAIR_MS,
                                               "thirty_days": 30 * DAY_MS}).fetchone())
            for days in sorted({1, 3, 7, args.survey_window_days})
        }
        result["visits_with_same_state_taps_within_one_hour_of_both_voice_recordings"] = db.execute("""
            SELECT COUNT(*) FROM pilot_voice_visit AS v
            WHERE EXISTS (
                SELECT 1 FROM tapping_recording AS t
                WHERE t.health_code = v.health_code AND t.medication_state = 'before'
                  AND t.samples_handle <> '' AND ABS(t.created_ms - v.before_ms) <= 3600000
            ) AND EXISTS (
                SELECT 1 FROM tapping_recording AS t
                WHERE t.health_code = v.health_code AND t.medication_state = 'after'
                  AND t.samples_handle <> '' AND ABS(t.created_ms - v.after_ms) <= 3600000
            )
        """).fetchone()[0]
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
