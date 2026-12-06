"""Train and score a ridge model using one recording per survey subtotal."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import wave

import numpy as np

from parkinsons_model import (
    DAY_MS, FEATURES, MAX_SCORE, audio_features, fit_and_evaluate, local_audio_path,
    read_csv, save_cohort, surveys_by_person, voice_timestamp,
)

NEAREST_SURVEY = """
WITH candidates AS (
    SELECT r.health_code, s.created_ms AS survey_ms, r.record_id, r.audio_path,
           ABS(r.created_ms - s.created_ms) AS gap_ms,
           ROW_NUMBER() OVER (
               PARTITION BY r.record_id
               ORDER BY ABS(r.created_ms - s.created_ms), s.created_ms
           ) AS survey_rank
    FROM recording AS r
    JOIN survey AS s ON s.health_code = r.health_code
      AND s.created_ms BETWEEN r.created_ms - :window AND r.created_ms + :window
)
SELECT health_code, survey_ms, record_id, audio_path
FROM candidates
WHERE survey_rank = 1
ORDER BY health_code, survey_ms, gap_ms, record_id
"""


def build_examples(db, survey_path, voice_path, audio_root, window_days):
    surveys = surveys_by_person(survey_path)
    db.executescript(Path(__file__).with_name("single_voice_training.sql").read_text(encoding="utf-8"))
    db.executemany(
        "INSERT INTO survey VALUES (?, ?, ?)",
        ((person, when, score) for person, visits in surveys.items() for when, score in visits),
    )
    counts = {"eligible_recordings": 0, "missing_audio": 0, "unusable_audio": 0}
    for row in read_csv(voice_path, ("healthCode", "recordId", "createdOn")):
        person, record_id, timestamp = row["healthCode"], row["recordId"], row["createdOn"]
        if not surveys.get(person) or not record_id or not timestamp:
            continue
        counts["eligible_recordings"] += 1
        audio = local_audio_path(row, audio_root)
        if audio is None or not audio.is_relative_to(audio_root) or not audio.is_file():
            counts["missing_audio"] += 1
            continue
        db.execute("INSERT INTO recording VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING",
                   (record_id, person, voice_timestamp(timestamp), str(audio)))

    features_sql = ", ".join(FEATURES)
    placeholders = ", ".join("?" for _ in range(3 + len(FEATURES)))
    selected = set()
    for person, survey_ms, record_id, audio in db.execute(NEAREST_SURVEY, {"window": window_days * DAY_MS}):
        visit = (person, survey_ms)
        if visit in selected:
            continue
        try:
            features = audio_features(audio)
        except (OSError, ValueError, wave.Error, EOFError):
            counts["unusable_audio"] += 1
            continue
        db.execute(
            f"INSERT INTO survey_recording (health_code, survey_ms, record_id, {features_sql}) VALUES ({placeholders})",
            (person, survey_ms, record_id, *map(float, features)),
        )
        selected.add(visit)

    rows = db.execute(
        f"SELECT health_code, part_ii_subtotal, {features_sql} FROM training_examples ORDER BY health_code, survey_ms"
    )
    return [(person, np.array(values), score) for person, score, *values in rows], counts


def train(args):
    with closing(sqlite3.connect(":memory:")) as db:
        with db:
            examples, counts = build_examples(
                db, args.survey, args.voice, args.audio_root.resolve(), args.survey_window_days
            )
        if args.sqlite_out:
            save_cohort(db, args.sqlite_out)
    model, evaluation = fit_and_evaluate(examples)
    model["feature_names"] = FEATURES
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "before_model.json").write_text(json.dumps(model, indent=2) + "\n")
    result = {"cohort_participants": len({person for person, _, _ in examples}),
              "cohort_survey_visits": len(examples), **counts, "held_out": evaluation}
    (args.out / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def load_single_model(model_path):
    model = json.loads(model_path.read_text())
    if model.get("version") != 1 or model.get("feature_names") != list(FEATURES):
        raise ValueError("Use a single-WAV model saved by the v2 training command.")
    for name in ("mean", "scale", "coef"):
        values = np.asarray(model[name], dtype=float)
        if values.shape != (len(FEATURES),) or not np.isfinite(values).all():
            raise ValueError(f"Invalid model field {name}.")
    if min(model["scale"]) <= 0 or not np.isfinite(model["intercept"]):
        raise ValueError("Invalid model scale or intercept.")
    return model


def explain_single_model(model, features):
    standardized = (features - np.asarray(model["mean"])) / model["scale"]
    contributions = standardized * model["coef"]
    base = float(model["intercept"])
    raw_estimate = base + float(contributions.sum())
    top = sorted(zip(FEATURES, contributions), key=lambda item: abs(item[1]), reverse=True)
    return {
        "estimate": float(np.clip(raw_estimate, 0, MAX_SCORE)),
        "base": base,
        "raw_estimate": raw_estimate,
        "top_contributors": [
            {"feature": feature, "points": float(points)}
            for feature, points in top[:3] if points != 0
        ],
    }


def estimate(audio_path, model_path):
    model = load_single_model(model_path)
    with audio_path.open("rb") as audio:
        features = audio_features(audio)
    explanation = explain_single_model(model, features)
    print(json.dumps({
        "estimated_partial_part_ii_subtotal": explanation.pop("estimate"),
        "score_range": [0, MAX_SCORE],
        "features": dict(zip(FEATURES, map(float, features))),
        **explanation,
    }, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    training = commands.add_parser("train")
    training.add_argument("--survey", type=Path, required=True)
    training.add_argument("--voice", type=Path, required=True, help="Manifest of eligible single recordings.")
    training.add_argument("--audio-root", type=Path, required=True)
    training.add_argument("--survey-window-days", type=int, default=7)
    training.add_argument("--sqlite-out", type=Path)
    training.add_argument("--out", type=Path, required=True)
    scoring = commands.add_parser("predict")
    scoring.add_argument("--wav", type=Path, required=True,
                         help="One sustained vowel in a PCM WAV file.")
    scoring.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "train":
            if args.survey_window_days < 0 or not args.audio_root.is_dir():
                parser.error("Supply a nonnegative survey window and an existing audio root.")
            train(args)
        else:
            estimate(args.wav, args.model)
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error, wave.Error, EOFError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
