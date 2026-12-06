"""Select a small set of mPower voice-table rows for the Synapse downloader."""

import argparse
from collections import defaultdict
from contextlib import closing
import csv
import sqlite3
from pathlib import Path

import numpy as np

from parkinsons_model import (
    AFTER, BEFORE, DAY_MS, PAIR_MS, read_csv, stage_cohort, surveys_by_person, voice_timestamp,
)

AUDIO = "audio_audio.m4a"


def select_rows(survey_path, voice_path, max_people, window_days):
    surveys = surveys_by_person(survey_path)
    rows_by_id = {}
    staged = []
    handles = set()
    required = ("healthCode", "recordId", "createdOn", "medTimepoint", AUDIO)
    for row in read_csv(voice_path, required):
        person, record_id = row["healthCode"], row["recordId"]
        timestamp, handle = row["createdOn"], row[AUDIO]
        state = (row["medTimepoint"] or "").strip().casefold()
        if not surveys.get(person) or state not in (BEFORE, AFTER):
            continue
        if not timestamp or not record_id or not handle or not handle.isdecimal():
            continue
        if record_id in rows_by_id or handle in handles:
            continue
        rows_by_id[record_id] = row
        handles.add(handle)
        staged.append((record_id, person, voice_timestamp(timestamp),
                       "before" if state == BEFORE else "after", handle))

    with closing(sqlite3.connect(":memory:")) as db:
        stage_cohort(db, surveys, {})
        db.executescript(Path(__file__).with_name("select_voice.sql").read_text(encoding="utf-8"))
        db.executemany("INSERT INTO voice_metadata VALUES (?, ?, ?, ?, ?)", staged)
        query = Path(__file__).with_name("survey_pair_candidates.sql").read_text(encoding="utf-8")
        candidates = db.execute(query, {"pair_ms": PAIR_MS, "window_ms": window_days * DAY_MS}).fetchall()

    visits_by_person = defaultdict(list)
    for candidate in candidates:
        visits_by_person[candidate[0]].append(candidate)

    people = set(np.random.default_rng(42).permutation(sorted(visits_by_person))[:max_people])
    used_recordings = set()
    used_surveys = set()
    for person, survey_ms, before_id, after_id, _, _ in candidates:
        visit = (person, survey_ms)
        if person not in people or visit in used_surveys:
            continue
        if before_id in used_recordings or after_id in used_recordings:
            continue
        yield rows_by_id[before_id]
        yield rows_by_id[after_id]
        used_recordings.update((before_id, after_id))
        used_surveys.add(visit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--survey", type=Path, required=True)
    parser.add_argument("--voice", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-people", type=int, default=150)
    parser.add_argument("--survey-window-days", type=int, default=7)
    args = parser.parse_args()
    if args.max_people < 1 or args.survey_window_days < 0:
        parser.error("Use a positive participant cap and a nonnegative survey window.")
    try:
        rows = list(select_rows(args.survey, args.voice, args.max_people, args.survey_window_days))
        if not rows:
            raise ValueError("No survey-linked recording pairs were found within the requested window.")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", encoding="utf-8", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=rows[0].keys(), delimiter="\t")
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Selected {len(rows)} recordings across {len({row['healthCode'] for row in rows})} participants.")


if __name__ == "__main__":
    main()
