"""Build the v1 cohort and predict one Part II subtotal per voice pair.

Each example uses seven before-recording features and seven changes from
the before to the after recording. One survey subtotal labels the pair.
"""

import argparse
from bisect import bisect_left, bisect_right
from collections import defaultdict
from contextlib import closing
import csv
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import subprocess
from io import BytesIO
from urllib.parse import unquote, urlsplit
import wave

import numpy as np

ITEMS = tuple(f"MDS-UPDRS2.{i}" for i in (1, 4, 5, 6, 7, 8, 9, 10, 12, 13))
MAX_SCORE = 4 * len(ITEMS)
BEFORE = "immediately before parkinson medication"
AFTER = "just after parkinson medication (at your best)"
DAY_MS = 86_400_000
PAIR_MS = 4 * 3_600_000
FEATURES = ("duration", "median_rms", "rms_iqr", "median_f0", "f0_iqr",
            "median_periodicity", "voiced_fraction")


@dataclass(frozen=True)
class Recording:
    when: int
    path: Path
    record_id: str = ""


def read_csv(path, required):
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source, delimiter="\t" if path.suffix.lower() == ".tsv" else ",")
        missing = set(required) - set(rows.fieldnames or ())
        if missing:
            raise ValueError(f"{path.name} is missing columns: {', '.join(sorted(missing))}")
        yield from rows


def voice_timestamp(value):
    if value.isdecimal():
        return int(value)
    try:
        when = datetime.fromisoformat(value)
        if when.tzinfo is not None:
            return round(when.timestamp() * 1000)
    except ValueError:
        pass
    raise ValueError("Use Unix milliseconds or ISO 8601 voice timestamps with an explicit offset.")


def surveys_by_person(path):
    surveys = defaultdict(dict)
    for row in read_csv(path, ("healthCode", "createdOn", *ITEMS)):
        person, when = row["healthCode"], row["createdOn"]
        values = [row[key] for key in ITEMS]
        if person and when and when.isdecimal() and all(v in {"0", "1", "2", "3", "4"} for v in values):
            surveys[person].setdefault(int(when), set()).add(sum(map(int, values)))
    return {
        person: [(when, next(iter(scores))) for when, scores in sorted(visits.items()) if len(scores) == 1]
        for person, visits in surveys.items()
    }


def local_audio_path(row, root):
    if not {"wav_path", "audio_audio.m4a__local_file"} & row.keys():
        raise ValueError("Use a wav_path manifest or the Synapse downloader's indexed TSV.")
    location = row.get("wav_path") or row.get("audio_audio.m4a__local_file")
    if not location:
        return None
    parsed = urlsplit(location)
    if parsed.scheme:
        if parsed.scheme != "file" or parsed.netloc:
            return None
        return Path(unquote(parsed.path)).resolve()
    return (root / location).resolve()


def voice_pairs(path, root, people):
    recordings = defaultdict(lambda: {BEFORE: [], AFTER: []})
    seen = set()
    stats = {"eligible_voice_rows": 0, "missing_wav_rows": 0}
    for row in read_csv(path, ("healthCode", "recordId", "createdOn", "medTimepoint")):
        person, when, record_id = row["healthCode"], row["createdOn"], row["recordId"]
        state = (row["medTimepoint"] or "").strip().casefold()
        if person not in people or state not in {BEFORE, AFTER} or not when:
            continue
        if not record_id or record_id in seen:
            continue
        audio = local_audio_path(row, root)
        stats["eligible_voice_rows"] += 1
        if audio is None or not audio.is_relative_to(root) or not audio.is_file():
            stats["missing_wav_rows"] += 1
            continue
        seen.add(record_id)
        recordings[person][state].append(Recording(voice_timestamp(when), audio, record_id))
    return recordings, stats


def audio_features(source):
    if isinstance(source, (str, Path)):
        source = str(source)
    formats = {".m4a": "mov", ".mp3": "mp3"}
    audio_format = formats.get(Path(source).suffix.casefold()) if isinstance(source, str) else None
    if audio_format:
        try:
            decoded = subprocess.run(
                ["ffmpeg", "-nostdin", "-v", "error", "-f", audio_format, "-i", source, "-t", "12",
                 "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "-f", "wav", "pipe:1"],
                capture_output=True, check=True, timeout=30,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("Install FFmpeg to read M4A and MP3 files, or provide PCM WAV files.") from exc
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise ValueError("Could not decode the compressed audio recording.") from exc
        source = BytesIO(decoded.stdout)
    with wave.open(source, "rb") as wav:
        width, rate, channels = wav.getsampwidth(), wav.getframerate(), wav.getnchannels()
        if width not in (1, 2, 3, 4) or not 8000 <= rate <= 96000 or not 1 <= channels <= 2:
            raise ValueError("Use a mono or stereo PCM WAV sampled at 8–96 kHz.")
        samples = wav.readframes(min(wav.getnframes(), 12 * rate))
    if width == 1:
        signal = np.frombuffer(samples, dtype="u1").astype(float) - 128
    elif width == 3:
        packed = np.frombuffer(samples, dtype="u1").reshape(-1, 3).astype("int32")
        unsigned = packed[:, 0] | (packed[:, 1] << 8) | (packed[:, 2] << 16)
        signal = ((unsigned ^ 0x800000) - 0x800000).astype(float)
    else:
        signal = np.frombuffer(samples, dtype=f"<i{width}").astype(float)
    signal = signal.reshape(-1, channels).mean(axis=1) / (2 ** (8 * width - 1))
    if len(signal) < rate:
        raise ValueError("Use a recording at least one second long.")
    size = round(0.05 * rate)
    frames = np.lib.stride_tricks.sliding_window_view(signal, size)[::size // 2]
    frames = frames - frames.mean(axis=1, keepdims=True)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    active = rms > max(1e-4, np.max(rms) * 0.1)
    if active.sum() < 12:
        raise ValueError("Too little audible phonation.")
    frames = frames[active]
    fft_size = 1 << (2 * size - 1).bit_length()
    spectrum = np.fft.rfft(frames, n=fft_size, axis=1)
    correlation = np.fft.irfft(abs(spectrum) ** 2, n=fft_size, axis=1)
    low, high = rate // 400, rate // 65
    middle = correlation[:, low:high + 1]
    peaks = (middle > correlation[:, low - 1:high]) & (middle >= correlation[:, low + 1:high + 2])
    strengths = np.where(peaks, middle / correlation[:, :1], 0)
    best = strengths.max(axis=1)
    voiced = best >= 0.45
    if voiced.sum() < 8:
        raise ValueError("Too little periodic phonation. Try a steady sustained vowel.")
    lags = low + (strengths >= (0.9 * best[:, None])).argmax(axis=1)
    f0 = rate / lags[voiced]
    rms = rms[active]
    return np.array([len(signal) / rate, np.median(rms), np.diff(np.quantile(rms, [0.25, 0.75]))[0],
                     np.median(f0), np.diff(np.quantile(f0, [0.25, 0.75]))[0],
                     np.median(best[voiced]), voiced.sum() / len(active)])


def pair_features(before, after):
    first, second = audio_features(before), audio_features(after)
    return np.r_[first, second - first]


def survey_candidates(visits, before_recordings, after_recordings, max_days):
    survey_times = [when for when, score in visits]
    after = sorted(after_recordings, key=lambda item: item.when)
    after_times = [item.when for item in after]
    candidates = defaultdict(list)
    for first in before_recordings:
        start = bisect_right(after_times, first.when)
        end = bisect_right(after_times, first.when + PAIR_MS)
        for second in after[start:end]:
            if first.path == second.path:
                continue
            midpoint = (first.when + second.when) // 2
            index = bisect_left(survey_times, midpoint)
            nearby = range(max(0, index - 1), min(len(visits), index + 1))
            closest = min(nearby, key=lambda i: abs(survey_times[i] - midpoint))
            distance = max(abs(survey_times[closest] - item.when) for item in (first, second))
            if distance <= max_days * DAY_MS:
                candidates[closest].append((distance, second.when - first.when, first, second))
    return candidates


def build_dataset(db, surveys, recordings, max_days):
    rejected = 0
    paired_rows = []
    for person, states in recordings.items():
        visits = surveys[person]
        if not visits:
            continue
        candidates = survey_candidates(visits, states[BEFORE], states[AFTER], max_days)
        used = set()
        for index in sorted(candidates):
            for _, _, first, second in sorted(candidates[index], key=lambda item: item[:2]):
                if first.path in used or second.path in used:
                    continue
                try:
                    features = pair_features(str(first.path), str(second.path))
                except (wave.Error, ValueError, OSError, EOFError):
                    rejected += 1
                    continue
                when, _ = visits[index]
                paired_rows.append((person, when, first.record_id, second.record_id, *map(float, features)))
                used.update((first.path, second.path))
                break
    columns = [f"{prefix}_{name}" for prefix in ("before", "delta") for name in FEATURES]
    db.executemany(
        f"INSERT INTO survey_voice_pair (health_code, survey_ms, before_id, after_id, {', '.join(columns)}) "
        f"VALUES ({', '.join(['?'] * (4 + len(columns)))})",
        paired_rows,
    )
    rows = db.execute(
        f"SELECT health_code, part_ii_subtotal, {', '.join(columns)} FROM training_examples "
        "ORDER BY health_code, survey_ms"
    )
    examples = [(person, np.array(feature_values), score) for person, score, *feature_values in rows]
    linked, repeat = db.execute(
        """SELECT COUNT(*), COALESCE(SUM(span >= ?), 0)
           FROM (SELECT MAX(survey_ms) - MIN(survey_ms) AS span
                 FROM training_examples GROUP BY health_code)""",
        (30 * DAY_MS,),
    ).fetchone()
    return examples, {
        "unusable_audio_pairs": rejected,
        "linked_surveys": len(examples),
        "linked_participants": linked,
        "linked_participants_with_visits_at_least_30_days_apart": repeat,
    }


def stage_cohort(db, surveys, recordings):
    db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
    db.executemany("INSERT INTO participant VALUES (?)", ((person,) for person in surveys))
    db.executemany(
        "INSERT INTO survey VALUES (?, ?, ?)",
        ((person, when, score) for person, visits in surveys.items() for when, score in visits),
    )
    db.executemany(
        "INSERT INTO voice_recording VALUES (?, ?, ?, ?, ?)",
        ((record.record_id, person, record.when, state, str(record.path))
         for person, states in recordings.items()
         for label, state in ((BEFORE, "before"), (AFTER, "after"))
         for record in states[label]),
    )


def save_cohort(db, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(path)) as destination:
            db.backup(destination)
    except (OSError, sqlite3.Error):
        path.unlink()
        raise


def fit_and_evaluate(examples):
    groups = np.array([person for person, _, _ in examples])
    people = np.unique(groups)
    if len(people) < 10:
        raise ValueError("At least 10 linked participants are required for this development split.")
    test_people = np.random.default_rng(42).permutation(people)[:max(2, round(0.25 * len(people)))]
    held_out = np.isin(groups, test_people)
    x = np.stack([feature for _, feature, _ in examples])
    y = np.array([score for _, _, score in examples])

    def participant_weights(group):
        _, inverse, counts = np.unique(group, return_inverse=True, return_counts=True)
        return 1.0 / counts[inverse]

    train_x, train_y = x[~held_out], y[~held_out]
    if np.ptp(train_y) == 0:
        raise ValueError("Training survey subtotals have no variation.")
    weights = participant_weights(groups[~held_out])
    mean = np.average(train_x, axis=0, weights=weights)
    scale = np.sqrt(np.average((train_x - mean) ** 2, axis=0, weights=weights))
    scale[scale < 1e-10] = 1
    z = (train_x - mean) / scale
    intercept = np.average(train_y, weights=weights)
    coef = np.linalg.solve(z.T @ (weights[:, None] * z) + 10 * np.eye(z.shape[1]),
                           z.T @ (weights * (train_y - intercept)))
    model = {"version": 1, "mean": mean.tolist(), "scale": scale.tolist(),
             "coef": coef.tolist(), "intercept": float(intercept)}
    sorted_train = np.argsort(train_y)
    cumulative_weights = np.cumsum(weights[sorted_train])
    median = train_y[sorted_train[np.searchsorted(cumulative_weights, cumulative_weights[-1] / 2)]]
    evaluation_weights = participant_weights(groups[held_out])
    predicted = predict(model, x[held_out])
    metrics = {
        "train_participants": int(len(people) - len(test_people)),
        "held_out_participants": int(len(test_people)),
        "held_out_surveys": int(held_out.sum()),
        "participant_weighted_mae": float(np.average(abs(predicted - y[held_out]), weights=evaluation_weights)),
        "participant_weighted_constant_baseline_mae": float(
            np.average(abs(median - y[held_out]), weights=evaluation_weights)
        ),
    }
    return model, metrics


def predict(model, features):
    return np.clip(((features - model["mean"]) / model["scale"]) @ model["coef"]
                   + model["intercept"], 0, MAX_SCORE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--survey", type=Path, required=True)
    parser.add_argument("--voice", type=Path, required=True)
    parser.add_argument("--audio-root", type=Path, required=True)
    parser.add_argument("--survey-window-days", type=int, default=7)
    parser.add_argument("--model-out", type=Path, default=Path("private/model.json"))
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--sqlite-out", type=Path, help="Save the cohort SQL database to a new local file.")
    args = parser.parse_args()
    if args.survey_window_days < 0 or not args.audio_root.is_dir():
        parser.error("Supply a nonnegative survey window and an existing audio root.")
    try:
        surveys = surveys_by_person(args.survey)
        eligible_surveys = [visits for visits in surveys.values() if visits]
        survey_stats = {
            "complete_part_ii_subtotals": sum(map(len, eligible_surveys)),
            "participants_with_complete_subtotals": len(eligible_surveys),
            "survey_participants_with_visits_at_least_30_days_apart": sum(
                visits[-1][0] - visits[0][0] >= 30 * DAY_MS for visits in eligible_surveys
            ),
        }
        recordings, stats = voice_pairs(args.voice, args.audio_root.resolve(), surveys)
        with closing(sqlite3.connect(":memory:")) as db:
            with db:
                stage_cohort(db, surveys, recordings)
                examples, linked_stats = build_dataset(db, surveys, recordings, args.survey_window_days)
            if args.sqlite_out:
                save_cohort(db, args.sqlite_out)
        print(json.dumps(survey_stats | stats | linked_stats, indent=2))
        if not args.audit_only:
            model, metrics = fit_and_evaluate(examples)
            print(json.dumps(metrics, indent=2))
            args.model_out.parent.mkdir(parents=True, exist_ok=True)
            args.model_out.write_text(json.dumps(model, indent=2) + "\n")
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
