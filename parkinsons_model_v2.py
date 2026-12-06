"""Train one-WAV ridge models and compare them with v1 on the same cohort.

The default tracker uses weights fitted to the earlier recording from
each pair. Scoring takes one WAV and estimates the same survey subtotal.
"""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import wave

import numpy as np

from parkinsons_model import FEATURES, MAX_SCORE, audio_features, fit_and_evaluate


def train(cohort, output):
    columns = ", ".join(f"{prefix}_{name}" for prefix in ("before", "delta") for name in FEATURES)
    with closing(sqlite3.connect(cohort.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            f"""SELECT health_code, part_ii_subtotal, {columns}
                FROM training_examples ORDER BY health_code, survey_ms"""
        ).fetchall()
    width = len(FEATURES)
    feature_sets = {"before": [], "after": [], "paired": []}
    for person, score, *values in rows:
        paired = np.array(values)
        before = paired[:width]
        # The cohort stores after-minus-before. Recover the later recording's
        # features for the after-only comparison. Single-WAV scoring skips this.
        after = before + paired[width:]
        for mode, features in (("before", before), ("after", after), ("paired", paired)):
            feature_sets[mode].append((person, features, score))

    metrics = {}
    single_wav_models = {}
    for mode, examples in feature_sets.items():
        model, report = fit_and_evaluate(examples)
        metrics[mode] = report
        if mode != "paired":
            single_wav_models[mode] = {**model, "recording_state": mode, "feature_names": FEATURES}
    output.mkdir(parents=True, exist_ok=True)
    for state, model in single_wav_models.items():
        (output / f"{state}_model.json").write_text(json.dumps(model, indent=2) + "\n")
    result = {"cohort_participants": len({row[0] for row in rows}),
              "cohort_survey_visits": len(rows), "models": metrics}
    (output / "comparison.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def load_single_model(model_path):
    model = json.loads(model_path.read_text())
    state = model.get("recording_state")
    if model.get("version") != 1 or state not in ("before", "after") or model.get("feature_names") != list(FEATURES):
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
        "recording_state": model["recording_state"],
        "estimated_partial_part_ii_subtotal": explanation.pop("estimate"),
        "score_range": [0, MAX_SCORE],
        "features": dict(zip(FEATURES, map(float, features))),
        **explanation,
    }, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    training = commands.add_parser("train")
    training.add_argument("--cohort", type=Path, required=True)
    training.add_argument("--out", type=Path, required=True)
    scoring = commands.add_parser("predict")
    scoring.add_argument("--wav", type=Path, required=True,
                         help="Single PCM WAV in the medication state specified by the model.")
    scoring.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "train":
            train(args.cohort, args.out)
        else:
            estimate(args.wav, args.model)
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error, wave.Error, EOFError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
