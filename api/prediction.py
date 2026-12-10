
"""Safe inference wrapper for the v2 single-recording Ridge model."""

import json
import os
from pathlib import Path
from io import BytesIO

import numpy as np

from parkinsons_model import FEATURES, MAX_SCORE, audio_features


DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "models"
    / "before_model.json"
)

FEATURE_LABELS = {
    "duration": "Analyzed recording duration",
    "median_rms": "Median recording level",
    "rms_iqr": "Recording level variation",
    "median_f0": "Median vocal pitch",
    "f0_iqr": "Pitch variation",
    "median_periodicity": "Voice periodicity",
    "voiced_fraction": "Proportion of voiced frames",
}


def load_model():
    """Load and validate the v2 model."""
    model_path = Path(os.getenv("MODEL_PATH", DEFAULT_MODEL_PATH))

    model = json.loads(model_path.read_text(encoding="utf-8"))

    if model.get("version") != 1:
        raise ValueError("Unsupported model version.")

    if model.get("feature_names") != list(FEATURES):
        raise ValueError("Model features do not match the expected v2 features.")

    for name in ("mean", "scale", "coef"):
        values = np.asarray(model[name], dtype=float)
        if values.shape != (len(FEATURES),):
            raise ValueError(f"Invalid model field: {name}.")
        if not np.isfinite(values).all():
            raise ValueError(f"Non-finite values in model field: {name}.")

    if np.any(np.asarray(model["scale"]) <= 0):
        raise ValueError("Model scales must be positive.")

    if not np.isfinite(float(model["intercept"])):
        raise ValueError("Invalid model intercept.")

    return model


def analyze_recording_internal(audio_bytes, model):
    """Return analysis data for backend use, including the private estimate."""
    features = audio_features(BytesIO(audio_bytes))

    mean = np.asarray(model["mean"], dtype=float)
    scale = np.asarray(model["scale"], dtype=float)
    coefficients = np.asarray(model["coef"], dtype=float)

    standardized = (features - mean) / scale
    contributions = standardized * coefficients

    internal_prediction = float(np.clip(
        float(model["intercept"]) + float(contributions.sum()),
        0,
        MAX_SCORE,
    ))

    ranked = sorted(
        enumerate(contributions),
        key=lambda item: abs(float(item[1])),
        reverse=True,
    )

    strengths = ("strongest", "next strongest", "third strongest")
    contributors = []

    for rank, (index, contribution) in enumerate(ranked[:3]):
        contribution = float(contribution)
        if contribution == 0:
            continue

        feature_name = FEATURES[index]
        contributors.append({
            "feature": feature_name,
            "label": FEATURE_LABELS.get(feature_name, feature_name),
            "direction": "raises" if contribution > 0 else "lowers",
            "relative_strength": strengths[rank],
        })

    return {
        "measurements": {
            name: float(value)
            for name, value in zip(FEATURES, features)
        },
        "contributors": contributors,
        # PRIVATE: backend only. Never send this to the frontend.
        "estimated_subtotal": internal_prediction,
    }


def analyze_recording(audio_bytes, model):
    """Return only data approved for the public API."""
    internal_result = analyze_recording_internal(audio_bytes, model)

    return {
        "measurements": internal_result["measurements"],
        "contributors": internal_result["contributors"],
    }
