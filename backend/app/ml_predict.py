"""Pure-stdlib prediction for the LifeLink AI ML disease models.

No scikit-learn, no numpy, no pandas here — the backend runtime stays
pure stdlib (see CONTRACT.md stack rules). All model parameters come from
the exported JSON files in backend/app/ml_models/ (written by
ml/train_models.py); the JSONs also record the exact preprocessing
(median imputation, zero-as-missing, categorical encodings) that training
used, and this module reproduces it identically.

Prediction math:
  * binary logistic regression:  P(positive) = sigmoid(intercept + coef.x)
  * multinomial logistic regression: softmax over per-class linear scores
  * multinomial naive Bayes (symptom model, if chosen): class scores are
    log-prior + sum of log-probs of the PRESENT symptoms, then softmax.

This module is also imported by ml/train_models.py to prove equivalence
against the trained sklearn models on held-out rows (max |probability
diff| must be < 1e-9).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parent / "ml_models"
DISCLAIMER = "Preliminary result only — not a diagnosis"

_CACHE: dict[str, dict] = {}


# ------------------------------------------------------------------ loading
def model_path(disease_id: str) -> Path:
    return MODELS_DIR / f"{disease_id}.json"


def load_model(disease_id: str) -> dict:
    """Load (and cache) one exported model JSON. Raises FileNotFoundError
    if no model was trained for this disease id."""
    if disease_id not in _CACHE:
        path = model_path(disease_id)
        with open(path, encoding="utf-8") as f:
            _CACHE[disease_id] = json.load(f)
    return _CACHE[disease_id]


def load_symptom_model() -> dict:
    return load_model("symptoms")


def available_model_ids() -> list[str]:
    """Disease ids with a trained ML model (excludes the symptom model)."""
    if not MODELS_DIR.exists():
        return []
    return sorted(
        p.stem for p in MODELS_DIR.glob("*.json") if p.stem != "symptoms"
    )


# ------------------------------------------------------------------ math
def sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def softmax(scores: list[float]) -> list[float]:
    top = max(scores)
    exps = [math.exp(s - top) for s in scores]
    total = sum(exps)
    return [e / total for e in exps]


# ------------------------------------------------------------------ input handling
class InputError(ValueError):
    """A user input failed validation (missing / non-numeric / out of range)."""


def _yes_no_to_float(raw) -> float:
    if isinstance(raw, bool):
        return 1.0 if raw else 0.0
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        if raw in (0, 1):
            return float(raw)
        raise InputError(f"value {raw!r} is not a yes/no value (use 1/0 or true/false)")
    if isinstance(raw, str):
        low = raw.strip().lower()
        if low in ("yes", "y", "true", "1"):
            return 1.0
        if low in ("no", "n", "false", "0"):
            return 0.0
    raise InputError(f"value {raw!r} is not a yes/no value (use yes/no, true/false or 1/0)")


def _choice_to_float(feature: dict, raw) -> float:
    """Match a choice input against the feature's options, by option value
    (number) or option label (string, case-insensitive)."""
    options = feature.get("options") or []
    if isinstance(raw, str):
        low = raw.strip().lower()
        for opt in options:
            if str(opt.get("label", "")).strip().lower() == low:
                return float(opt["value"])
            if str(opt.get("value")) == low:
                return float(opt["value"])
        raise InputError(
            f"value {raw!r} is not one of the allowed options for "
            f"'{feature['key']}'"
        )
    if isinstance(raw, bool):
        raise InputError(
            f"value {raw!r} is not one of the allowed options for "
            f"'{feature['key']}'"
        )
    try:
        num = float(raw)
    except (TypeError, ValueError):
        raise InputError(
            f"value {raw!r} is not one of the allowed options for "
            f"'{feature['key']}'"
        )
    for opt in options:
        if float(opt["value"]) == num:
            return float(opt["value"])
    raise InputError(
        f"value {raw!r} is not one of the allowed options for "
        f"'{feature['key']}'"
    )


def encode_inputs(model: dict, inputs: dict) -> tuple[list[float], dict[str, float]]:
    """Validate + encode the raw user inputs for one model into the numeric
    feature vector training used, applying the recorded preprocessing.

    Returns (vector, encoded_by_key). Raises InputError listing every
    problem found (missing keys, non-numeric, out-of-range)."""
    if not isinstance(inputs, dict):
        raise InputError("inputs must be an object keyed by feature name")
    prep = model.get("preprocessing", {}) or {}
    medians = prep.get("impute_median", {}) or {}
    zero_as_missing = set(prep.get("zero_as_missing", []) or [])
    errors: list[str] = []
    vector: list[float] = []
    by_key: dict[str, float] = {}
    for feature in model["features"]:
        key = feature["key"]
        if key not in inputs:
            errors.append(f"missing input: '{key}' ({feature['label']})")
            continue
        raw = inputs[key]
        # Explicit null / empty = missing: impute if a median is recorded.
        if raw is None or (isinstance(raw, str) and raw.strip() == ""):
            if key in medians:
                value = float(medians[key])
                vector.append(value)
                by_key[key] = value
                continue
            errors.append(f"missing input: '{key}' ({feature['label']})")
            continue
        try:
            itype = feature["input_type"]
            if itype == "number":
                value = float(raw)
            elif itype == "yes_no":
                value = _yes_no_to_float(raw)
            elif itype == "choice":
                value = _choice_to_float(feature, raw)
            else:
                raise InputError(f"unknown input_type {itype!r} for '{key}'")
        except (TypeError, ValueError) as exc:
            errors.append(f"'{key}': {exc}" if isinstance(exc, InputError) else f"'{key}': not a number ({raw!r})")
            continue
        # Zero-as-missing (e.g. a glucose reading of 0 is impossible):
        # replace with the training median, exactly as training did.
        if key in zero_as_missing and value == 0 and key in medians:
            value = float(medians[key])
        lo = feature.get("min")
        hi = feature.get("max")
        if lo is not None and value < lo:
            errors.append(f"'{key}': {value} is below the minimum {lo}")
            continue
        if hi is not None and value > hi:
            errors.append(f"'{key}': {value} is above the maximum {hi}")
            continue
        vector.append(value)
        by_key[key] = value
    if errors:
        raise InputError("; ".join(errors))
    return vector, by_key


# ------------------------------------------------------------------ disease prediction
def predict_disease(model: dict, inputs: dict) -> dict:
    """Run one disease model. Returns:
      probability      — P(disease) for binary models; for multinomial
                          models 1 - P(negative class) (see below)
      predicted_class  — argmax class label
      class_probabilities — {class label: probability} for every class
      contributions    — {feature key: coef * value} for the predicted
                          class (binary: the positive class's coefficients)
    For multinomial models the JSON names a negative_class; probability is
    the chance of ANY disease class, which is what the risk band is about.

    Two optional preprocessing stages, both recorded in the model JSON
    (Phase 2): derived features (computed from the encoded raw values,
    e.g. AST/ALT ratio) and per-feature scaling (StandardScaler mean/scale
    recorded in preprocessing["scaling"]). They are applied to the working
    vector in that order; the returned "encoded" dict keeps the raw
    (pre-transform) values for display, while "contributions" use the
    transformed values that actually enter the linear score.
    """
    vector, by_key = encode_inputs(model, inputs)
    derived_defs = model.get("derived_features") or []
    for d in derived_defs:
        formula = d["formula"]
        if formula["type"] == "ratio":
            denom = by_key[formula["b"]]
            if formula.get("floor_b") is not None:
                denom = max(denom, float(formula["floor_b"]))
            value = by_key[formula["a"]] / denom
        elif formula["type"] == "difference":
            value = by_key[formula["a"]] - by_key[formula["b"]]
        else:
            raise ValueError(f"unknown derived formula {formula['type']!r}")
        by_key[d["key"]] = value
        vector.append(value)
    scaling = (model.get("preprocessing") or {}).get("scaling")
    if scaling:
        mean = scaling["mean"]
        scale = scaling["scale"]
        if len(mean) != len(vector) or len(scale) != len(vector):
            raise ValueError("scaling length does not match feature vector")
        vector = [(x - m) / s for x, m, s in zip(vector, mean, scale)]
    model_type = model["model_type"]
    classes: list[str] = model["classes"]
    if model_type == "logistic_regression":
        coefs = model["coefficients"]
        intercepts = model["intercept"]
        if isinstance(coefs[0], (int, float)):
            # Binary: one coefficient row, classes [negative, positive].
            if len(coefs) != len(vector):
                raise ValueError("coefficients length does not match feature vector")
            z = float(intercepts) + sum(c * x for c, x in zip(coefs, vector))
            p_pos = sigmoid(z)
            probs = [1.0 - p_pos, p_pos]
            coef_row = coefs
        else:
            # Multinomial: one coefficient row per class.
            if any(len(row) != len(vector) for row in coefs):
                raise ValueError("coefficients length does not match feature vector")
            scores = [
                float(inter) + sum(c * x for c, x in zip(row, vector))
                for row, inter in zip(coefs, intercepts)
            ]
            probs = softmax(scores)
            coef_row = coefs[probs.index(max(probs))]
    else:
        raise ValueError(f"unsupported model_type for disease model: {model_type!r}")
    predicted = classes[probs.index(max(probs))]
    negative_class = model.get("negative_class")
    if negative_class is not None and negative_class in classes:
        probability = 1.0 - probs[classes.index(negative_class)]
    elif len(classes) == 2:
        probability = probs[1]
    else:
        probability = max(probs)
    all_keys = [f["key"] for f in model["features"]] + [d["key"] for d in derived_defs]
    contributions = {
        key: float(c) * v for key, c, v in zip(all_keys, coef_row, vector)
    }
    return {
        "probability": probability,
        "predicted_class": predicted,
        "class_probabilities": {c: p for c, p in zip(classes, probs)},
        "contributions": contributions,
        "encoded": by_key,
    }


# ------------------------------------------------------------------ symptom prediction
def predict_symptoms(model: dict, symptoms: list[str]) -> list[dict]:
    """Rank diseases by the symptom model. `symptoms` must already be
    validated against model['symptoms'] (unknown names rejected by the
    caller). Returns the full ranking as [{disease, probability}]."""
    known = model["symptoms"]
    index = {name: i for i, name in enumerate(known)}
    present = {index[s] for s in symptoms if s in index}
    classes: list[str] = model["classes"]
    model_type = model["model_type"]
    if model_type == "logistic_regression":
        coefs = model["coefficients"]  # per class
        intercepts = model["intercept"]
        scores = []
        for row, inter in zip(coefs, intercepts):
            scores.append(float(inter) + sum(row[i] for i in present))
        probs = softmax(scores)
    elif model_type == "multinomial_nb":
        priors = model["class_log_prior"]
        log_prob = model["feature_log_prob"]  # per class, per symptom
        scores = []
        for c in range(len(classes)):
            scores.append(priors[c] + sum(log_prob[c][i] for i in present))
        probs = softmax(scores)
    else:
        raise ValueError(f"unsupported model_type for symptom model: {model_type!r}")
    ranked = sorted(
        ({"disease": c, "probability": p} for c, p in zip(classes, probs)),
        key=lambda r: r["probability"],
        reverse=True,
    )
    return ranked
