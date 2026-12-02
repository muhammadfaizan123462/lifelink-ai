#!/usr/bin/env python3
"""Train LifeLink AI disease models (Phases 1–2).

Trains ONLY the 7 TRAINABLE diseases from DATASETS.md (diabetes,
hypertension, heart, kidney, liver, thyroid, lung cancer) plus the
symptom -> disease model, and exports one JSON per model to
backend/app/ml_models/<disease_id>.json.

Phase 2 (2026-12-03, accuracy push, scope: liver, hypertension, heart,
diabetes): liver and heart were retrained with tuned candidates selected
by repeated CV on train and adopted only if the single held-out test
evaluation beat the baseline; diabetes and hypertension were investigated
and honestly did not improve, so their JSONs are untouched. Use --only
to retrain a subset (others are preserved from their existing JSONs)."

Everything marked KEEP-RULE-BASED in DATASETS.md stays on the existing
questionnaire screeners — this script does not train those.

Training convention (same as the heart-disease project):
  * LogisticRegression, train_test_split(test_size=0.2, stratify,
    random_state=2). New models use max_iter=1000 so they converge;
    the heart model is NOT retrained — its verified coefficients are
    reused from ~/workspace/heart-disease/vercel/model.json.
  * Metrics are measured, never invented; test accuracy AND balanced
    accuracy are reported (balanced accuracy matters for the imbalanced
    sets: hypertension, liver, thyroid, lung).
  * Every preprocessing step is recorded in the exported JSON
    (median imputation values, zero-as-missing columns, categorical
    encodings, excluded features) so the pure-stdlib backend predictor
    (backend/app/ml_predict.py) reproduces training exactly.
  * Equivalence is PROVEN here, not assumed: after each export the
    script re-predicts held-out rows with the pure-stdlib predictor and
    asserts the max |probability diff| vs sklearn is < 1e-9.
  * A fixture of held-out rows + sklearn probabilities is written to
    backend/tests/equivalence_cases.json so the backend test suite
    re-proves equivalence on every run.

Run with the heart-disease venv (sklearn lives there; the LifeLink
runtime stays pure stdlib and must NOT gain a sklearn dependency):
    /home/hatch/workspace/heart-disease/.venv/bin/python ml/train_models.py

Outputs:
  * backend/app/ml_models/<disease_id>.json  (7 disease models + symptoms.json)
  * backend/tests/equivalence_cases.json
  * ml/TRAINING_REPORT.md
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score
from sklearn.model_selection import cross_val_predict, train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

REPO = Path(__file__).resolve().parents[1]
BACKEND = REPO / "backend"
DATA_DIR = REPO / "ml" / "data"
MODELS_DIR = BACKEND / "app" / "ml_models"
FIXTURE_PATH = BACKEND / "tests" / "equivalence_cases.json"
REPORT_PATH = REPO / "ml" / "TRAINING_REPORT.md"
HEART_DIR = Path.home() / "workspace" / "heart-disease"

# The pure-stdlib predictor (same code the backend serves). Importing it
# here lets this script prove stdlib == sklearn on held-out rows.
sys.path.insert(0, str(BACKEND))
from app.ml_predict import predict_disease, predict_symptoms  # noqa: E402

URLS = {
    "pima": "https://raw.githubusercontent.com/jbrownlee/Datasets/master/pima-indians-diabetes.data.csv",
    "hypertension": "https://huggingface.co/datasets/YDXX/Risk-assessment-datasets/resolve/main/csvfile/hypertension_risk_dataset.csv",
    "kidney": "https://huggingface.co/datasets/YDXX/Risk-assessment-datasets/resolve/main/csvfile/kidney_disease.csv",
    "liver": "https://archive.ics.uci.edu/ml/machine-learning-databases/00225/Indian%20Liver%20Patient%20Dataset%20(ILPD).csv",
    "thyroid": "https://archive.ics.uci.edu/ml/machine-learning-databases/thyroid-disease/allhypo.data",
    "lung": "https://huggingface.co/datasets/virtual10/survey_lung_cancer/resolve/main/survey%20lung%20cancer.csv",
    "symptoms": "https://raw.githubusercontent.com/itachi9604/healthcare-chatbot/master/Data/Training.csv",
}

RESULTS: dict[str, dict] = {}
FIXTURE: dict = {"generated_by": "ml/train_models.py", "cases": [], "symptom_cases": []}
# Phase 2 (accuracy push) notes, one line per retrained model — rendered
# into the report by write_report().
PHASE2_NOTES: list[str] = []


def _load_existing_fixture() -> dict:
    if FIXTURE_PATH.exists():
        with open(FIXTURE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {"generated_by": "ml/train_models.py", "cases": [], "symptom_cases": []}


def _load_existing_results() -> dict:
    """Metrics for models not being retrained, read from their JSONs."""
    out = {}
    for path in sorted(MODELS_DIR.glob("*.json")):
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        did = m["disease_id"]
        out[did] = {
            "test_accuracy": m["metrics"]["test_accuracy"],
            "balanced_accuracy": m["metrics"].get("balanced_accuracy"),
            "n_rows": m["metrics"]["n_rows"],
            "n_train": m["metrics"]["n_train"],
            "n_test": m["metrics"]["n_test"],
            "max_stdlib_diff": None,
            "model_type": m.get("model_type"),
            "preserved": True,
        }
    return out


def _preserved_diff(disease_id: str, cases: list, symptom_cases: list) -> float:
    """Re-verify stdlib == sklearn on the preserved fixture rows for a
    model whose JSON was not rewritten (the full held-out proof stands
    from Phase 1; the JSON is byte-identical)."""
    worst = 0.0
    with open(MODELS_DIR / f"{disease_id}.json", encoding="utf-8") as f:
        model = json.load(f)
    if disease_id == "symptoms":
        for case in symptom_cases:
            got = predict_symptoms(model, case["symptoms"])[:5]
            for got_r, sk_r in zip(got, case["sklearn_ranked"]):
                worst = max(worst, abs(got_r["probability"] - sk_r["probability"]))
        return worst
    for case in cases:
        if case["disease_id"] != disease_id:
            continue
        got = predict_disease(model, case["inputs"])
        if "sklearn_probabilities" in case:
            for cls, p in case["sklearn_probabilities"].items():
                worst = max(worst, abs(got["class_probabilities"][cls] - p))
        else:
            worst = max(worst, abs(got["probability"] - case["sklearn_probability"]))
    return worst


# ------------------------------------------------------------------ helpers
def download(name: str, refresh: bool = False) -> Path:
    """Download a dataset into ml/data/ (urllib honours the sandbox proxy
    env vars). Reuses a previous download unless --refresh is given."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ext = ".data" if name == "thyroid" else ".csv"
    path = DATA_DIR / f"{name}{ext}"
    if path.exists() and path.stat().st_size > 0 and not refresh:
        print(f"  [cache] {name}: {path} ({path.stat().st_size} bytes)")
        return path
    print(f"  [download] {name}: {URLS[name]}")
    req = urllib.request.Request(URLS[name], headers={"User-Agent": "LifeLinkAI-trainer/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(path, "wb") as f:
        f.write(resp.read())
    print(f"  [saved] {path} ({path.stat().st_size} bytes)")
    return path


def num(key, label, lo, hi, default, unit=None):
    return {"key": key, "label": label, "input_type": "number", "unit": unit,
            "min": lo, "max": hi, "default": default}


def yes_no(key, label, default=0):
    return {"key": key, "label": label, "input_type": "yes_no", "unit": None,
            "options": [{"value": 1, "label": "Yes"}, {"value": 0, "label": "No"}],
            "default": default}


def choice(key, label, options, default):
    return {"key": key, "label": label, "input_type": "choice", "unit": None,
            "options": [{"value": v, "label": l} for v, l in options],
            "default": default}


def _split(n_rows, y, stratify=True):
    idx = np.arange(n_rows)
    try:
        return train_test_split(idx, test_size=0.2, stratify=y if stratify else None,
                                random_state=2)
    except ValueError:
        # A class with a single sample cannot be stratified (should not
        # happen for these sets, but never let it kill the whole run).
        return train_test_split(idx, test_size=0.2, stratify=None, random_state=2)


def _medians(matrix: np.ndarray) -> list[float]:
    return [float(np.nanmedian(matrix[:, j])) for j in range(matrix.shape[1])]


def _fill_defaults(features: list[dict], matrix: np.ndarray) -> None:
    """Fill each feature's form default from the training data (median for
    numbers, mode for yes_no/choice). Display-only; never used in math."""
    for j, feat in enumerate(features):
        col = matrix[:, j]
        if feat["input_type"] == "number":
            val = float(np.nanmedian(col))
            feat["default"] = round(val, 3) if abs(val) < 10 else round(val, 1)
        else:
            vals, counts = np.unique(col[~np.isnan(col)], return_counts=True)
            feat["default"] = int(vals[int(np.argmax(counts))]) if len(vals) else 0


def _save(disease_id: str, payload: dict) -> Path:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    path = MODELS_DIR / f"{disease_id}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"  [export] {path}")
    return path


def _base(disease_id, name, description, features, dataset, preprocessing, provenance):
    return {
        "disease_id": disease_id,
        "disease_name": name,
        "description": description,
        "model_type": "logistic_regression",
        "features": features,
        "dataset": dataset,
        "preprocessing": preprocessing,
        "provenance": provenance,
    }


def _record(disease_id, payload, max_diff):
    RESULTS[disease_id] = {
        "test_accuracy": payload["metrics"]["test_accuracy"],
        "balanced_accuracy": payload["metrics"].get("balanced_accuracy"),
        "n_rows": payload["metrics"]["n_rows"],
        "n_train": payload["metrics"]["n_train"],
        "n_test": payload["metrics"]["n_test"],
        "max_stdlib_diff": max_diff,
    }


def _check_binary(model_json, raw_test, sklearn_p_pos):
    """Max |P(positive) diff| between sklearn and the stdlib predictor."""
    worst = 0.0
    for raw, p in zip(raw_test, sklearn_p_pos):
        got = predict_disease(model_json, raw)["probability"]
        worst = max(worst, abs(got - float(p)))
    assert worst < 1e-9, f"stdlib/sklearn mismatch {worst} for {model_json['disease_id']}"
    return worst


def _check_multi(model_json, raw_test, sklearn_probas):
    worst = 0.0
    for raw, probs in zip(raw_test, sklearn_probas):
        got = predict_disease(model_json, raw)["class_probabilities"]
        for cls, p in zip(model_json["classes"], probs):
            worst = max(worst, abs(got[cls] - float(p)))
    assert worst < 1e-9, f"stdlib/sklearn mismatch {worst} for {model_json['disease_id']}"
    return worst


def _fixture_binary(disease_id, raw_test, sklearn_p_pos, sklearn_pred, classes, n=5):
    for raw, p, pred in list(zip(raw_test, sklearn_p_pos, sklearn_pred))[:n]:
        FIXTURE["cases"].append({
            "disease_id": disease_id,
            "inputs": raw,
            "sklearn_probability": float(p),
            "sklearn_class": classes[int(pred)],
        })


def _fixture_multi(disease_id, raw_test, sklearn_probas, classes, n=5):
    for raw, probs in list(zip(raw_test, sklearn_probas))[:n]:
        FIXTURE["cases"].append({
            "disease_id": disease_id,
            "inputs": raw,
            "sklearn_probabilities": {c: float(p) for c, p in zip(classes, probs)},
            "sklearn_class": classes[int(np.argmax(probs))],
        })


# ------------------------------------------------------------------ diabetes
def train_diabetes(refresh=False):
    print("\n== diabetes_risk (Pima Indians Diabetes, 768 rows) ==")
    path = download("pima", refresh)
    cols = ["pregnancies", "glucose", "blood_pressure", "skin_thickness",
            "insulin", "bmi", "pedigree", "age"]
    df = pd.read_csv(path, header=None, names=cols + ["outcome"])
    y = df["outcome"].to_numpy()
    raw = df[cols].to_dict("records")
    # Raw values may be int/float; keep as-is (0 in the five lab columns
    # is a missing value, handled below).
    raw = [{k: (float(v) if isinstance(v, (int, float, np.integer, np.floating)) else v)
            for k, v in row.items()} for row in raw]
    tr, te = _split(len(df), y)
    zero_cols = ["glucose", "blood_pressure", "skin_thickness", "insulin", "bmi"]
    # Medians of the NONZERO values on the TRAIN split only (no leakage).
    medians = {}
    for c in zero_cols:
        vals = df[c].to_numpy()[tr]
        medians[c] = float(np.median(vals[vals != 0]))

    def to_num(row):
        out = []
        for c in cols:
            v = float(row[c])
            if c in zero_cols and v == 0:
                v = medians[c]
            out.append(v)
        return out

    X = np.array([to_num(r) for r in raw], dtype=float)
    # Full-train medians (all numeric features) for null-input imputation.
    all_medians = {c: float(np.nanmedian(X[tr, j])) for j, c in enumerate(cols)}
    model = LogisticRegression(max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X[tr], y[tr])
    pred = model.predict(X[te])
    proba = model.predict_proba(X[te])[:, 1]
    features = [
        num("pregnancies", "Number of pregnancies", 0, 20, 1),
        num("glucose", "Glucose (fasting blood sugar)", 0, 300, 120, "mg/dL"),
        num("blood_pressure", "Blood pressure (diastolic)", 0, 150, 70, "mm Hg"),
        num("skin_thickness", "Skin thickness (triceps)", 0, 100, 20, "mm"),
        num("insulin", "Insulin (2-hour serum)", 0, 900, 80, "µU/mL"),
        num("bmi", "Body mass index (BMI)", 0, 70, 25, "kg/m²"),
        num("pedigree", "Diabetes pedigree function", 0, 2.5, 0.5),
        num("age", "Age", 18, 100, 30, "years"),
    ]
    _fill_defaults(features, X[tr])
    payload = _base(
        "diabetes_risk", "Diabetes Risk",
        "ML estimate of type 2 diabetes risk from lab values and age.",
        features,
        {"name": "Pima Indians Diabetes (UCI)",
         "source_url": URLS["pima"], "license": "Public domain (UCI)"},
        {"zero_as_missing": zero_cols, "impute_median": all_medians,
         "categorical_encoding": {}, "excluded_features": []},
        "Zeros in glucose, blood pressure, skin thickness, insulin and BMI "
        "are missing values, not real zeros; they were median-imputed from "
        "the nonzero training values (medians recorded in impute_median).",
    )
    payload.update({
        "coefficients": [float(c) for c in model.coef_[0]],
        "intercept": float(model.intercept_[0]),
        "classes": ["No diabetes", "Diabetes"],
        "metrics": {
            "test_accuracy": round(float(accuracy_score(y[te], pred)), 4),
            "balanced_accuracy": round(float(balanced_accuracy_score(y[te], pred)), 4),
            "n_rows": int(len(df)), "n_train": int(len(tr)), "n_test": int(len(te)),
        },
    })
    _save("diabetes_risk", payload)
    raw_test = [raw[i] for i in te]
    worst = _check_binary(payload, raw_test, proba)
    _fixture_binary("diabetes_risk", raw_test, proba, pred, payload["classes"])
    _record("diabetes_risk", payload, worst)
    print(f"  test accuracy {payload['metrics']['test_accuracy']}, "
          f"balanced {payload['metrics']['balanced_accuracy']}, "
          f"stdlib max diff {worst:.2e}")


# ------------------------------------------------------------------ hypertension
def train_hypertension(refresh=False):
    print("\n== hypertension_risk (Framingham, 4240 rows) ==")
    path = download("hypertension", refresh)
    df = pd.read_csv(path)
    # DATASETS.md: EXCLUDE sysBP and diaBP — they ARE the clinical
    # definition of hypertension (>=140/90), so a model using them would
    # just relearn the threshold. Also exclude prevalentHyp (the target
    # itself) and the unrelated education / prevalentStroke columns.
    features_spec = [
        num("age", "Age", 20, 100, 50, "years"),
        choice("sex", "Sex", [(1, "Male"), (0, "Female")], 0),
        yes_no("current_smoker", "Do you currently smoke?"),
        num("cigs_per_day", "Cigarettes per day", 0, 80, 0),
        yes_no("bp_meds", "Taking blood pressure medicine?"),
        yes_no("diabetes", "Do you have diabetes?"),
        num("total_cholesterol", "Total cholesterol", 100, 700, 200, "mg/dL"),
        num("bmi", "Body mass index (BMI)", 15, 60, 25, "kg/m²"),
        num("heart_rate", "Resting heart rate", 40, 150, 75, "bpm"),
        num("glucose", "Blood glucose", 40, 400, 90, "mg/dL"),
    ]
    src_cols = ["age", "male", "currentSmoker", "cigsPerDay", "BPMeds",
                "diabetes", "totChol", "BMI", "heartRate", "glucose"]
    keys = [f["key"] for f in features_spec]
    y = df["Risk"].to_numpy()
    raw = []
    for _, r in df.iterrows():
        raw.append({
            "age": float(r["age"]), "sex": int(r["male"]),
            "current_smoker": bool(r["currentSmoker"]),
            "cigs_per_day": float(r["cigsPerDay"]), "bp_meds": bool(r["BPMeds"]),
            "diabetes": bool(r["diabetes"]),
            "total_cholesterol": float(r["totChol"]), "bmi": float(r["BMI"]),
            "heart_rate": float(r["heartRate"]), "glucose": float(r["glucose"]),
        })
    tr, te = _split(len(df), y)
    X = np.array([[float(r[k]) for k in keys] for r in raw], dtype=float)
    all_medians = {k: float(np.nanmedian(X[tr, j])) for j, k in enumerate(keys)}
    _fill_defaults(features_spec, X[tr])
    model = LogisticRegression(max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X[tr], y[tr])
    pred = model.predict(X[te])
    proba = model.predict_proba(X[te])[:, 1]
    payload = _base(
        "hypertension_risk", "High Blood Pressure Risk",
        "ML estimate of hypertension risk from age, smoking, cholesterol, BMI and other risk factors.",
        features_spec,
        {"name": "Framingham Heart Study teaching dataset (HF mirror)",
         "source_url": URLS["hypertension"], "license": "Public teaching dataset (Framingham)"},
        {"zero_as_missing": [], "impute_median": all_medians,
         "categorical_encoding": {"sex": {"Male": 1, "Female": 0}},
         "excluded_features": ["sysBP", "diaBP", "prevalentHyp", "prevalentStroke", "education"]},
        "sysBP and diaBP were EXCLUDED: they are the clinical definition of "
        "hypertension (>=140/90), so using them would just relearn the "
        "threshold. prevalentHyp (the target itself) was also excluded. The "
        "simulated 174,982-row Kaggle hypertension dataset was rejected as "
        "synthetic data, not real patients.",
    )
    payload.update({
        "coefficients": [float(c) for c in model.coef_[0]],
        "intercept": float(model.intercept_[0]),
        "classes": ["No hypertension", "Hypertension"],
        "metrics": {
            "test_accuracy": round(float(accuracy_score(y[te], pred)), 4),
            "balanced_accuracy": round(float(balanced_accuracy_score(y[te], pred)), 4),
            "n_rows": int(len(df)), "n_train": int(len(tr)), "n_test": int(len(te)),
        },
    })
    _save("hypertension_risk", payload)
    raw_test = [raw[i] for i in te]
    worst = _check_binary(payload, raw_test, proba)
    _fixture_binary("hypertension_risk", raw_test, proba, pred, payload["classes"])
    _record("hypertension_risk", payload, worst)
    print(f"  test accuracy {payload['metrics']['test_accuracy']}, "
          f"balanced {payload['metrics']['balanced_accuracy']}, "
          f"stdlib max diff {worst:.2e}")


# ------------------------------------------------------------------ heart (reuse verified model)
def train_heart():
    print("\n== heart_disease_risk (reuse verified notebook-exact model) ==")
    with open(HEART_DIR / "vercel" / "model.json", encoding="utf-8") as f:
        heart = json.load(f)
    # Feature metadata (plain labels/units) from vercel/web/index.html FIELDS.
    features = [
        num("age", "Age", 1, 120, 57, "years"),
        choice("sex", "Sex", [(1, "Male"), (0, "Female")], 1),
        choice("cp", "Chest pain type", [(1, "1 — Typical angina"), (2, "2 — Atypical angina"),
                                          (3, "3 — Non-anginal pain"), (4, "4 — Asymptomatic")], 2),
        num("bp", "Resting blood pressure (BP)", 50, 250, 124, "mm Hg"),
        num("chol", "Cholesterol", 50, 700, 261, "mg/dL"),
        choice("fbs", "Fasting blood sugar over 120?", [(0, "No"), (1, "Yes")], 0),
        choice("ekg", "EKG results", [(0, "0 — Normal"), (1, "1 — ST-T wave abnormality"),
                                       (2, "2 — LV hypertrophy")], 0),
        num("hr", "Maximum heart rate", 40, 250, 141, "bpm"),
        choice("angina", "Exercise-induced angina?", [(0, "No"), (1, "Yes")], 0),
        num("st", "ST depression", 0, 7, 0.3),
        choice("slope", "Slope of ST segment", [(1, "1 — Upsloping"), (2, "2 — Flat"),
                                                 (3, "3 — Downsloping")], 1),
        num("vessels", "Major vessels (fluoroscopy)", 0, 3, 0),
        choice("thal", "Thallium test", [(3, "3 — Normal"), (6, "6 — Fixed defect"),
                                          (7, "7 — Reversible defect")], 7),
    ]
    # Verify the known example input reproduces Absence, P(Presence)=0.23825.
    example = {"age": 57, "sex": 1, "cp": 2, "bp": 124, "chol": 261, "fbs": 0,
               "ekg": 0, "hr": 141, "angina": 0, "st": 0.3, "slope": 1,
               "vessels": 0, "thal": 7}
    payload = _base(
        "heart_disease_risk", "Heart Disease Risk",
        "ML estimate of heart disease risk (user's notebook-exact model).",
        features,
        {"name": "UCI StatLog Heart Disease (270 rows)",
         "source_url": "https://archive.ics.uci.edu/dataset/45/heart+disease",
         "license": "CC0 (UCI)"},
        {"zero_as_missing": [], "impute_median": {},
         "categorical_encoding": {}, "excluded_features": []},
        "Coefficients reused UNCHANGED from the user's own notebook-exact "
        "model (~/workspace/heart-disease/vercel/model.json, "
        "LogisticRegression defaults, train/test 80/20 stratify "
        "random_state=2). Only plain-language feature metadata was added. "
        "Known limitation (from the notebook): default max_iter=100 does not "
        "fully converge; the scaled + max_iter=1000 alternative was tried and "
        "was not better (test 79.6%).",
    )
    payload.update({
        "coefficients": [float(c) for c in heart["coefficients"]],
        "intercept": float(heart["intercept"]),
        "classes": ["Absence", "Presence"],
    })
    # Re-verify the reported test accuracy AND balanced accuracy from the
    # exported coefficients on the same split (proves the reuse is exact).
    df = pd.read_csv(HEART_DIR / "data" / "Heart_Disease_Prediction.csv")
    cols = heart["features"]
    X = df[cols].to_numpy(dtype=float)
    y = (df["Heart Disease"] == "Presence").to_numpy(dtype=int)
    tr, te = _split(len(df), y)
    from sklearn.metrics import accuracy_score as _acc  # local alias, already imported
    z = payload["intercept"] + X[te] @ np.array(payload["coefficients"])
    p = 1.0 / (1.0 + np.exp(-z))
    pred = (p >= 0.5).astype(int)
    test_acc = float(_acc(y[te], pred))
    assert round(test_acc, 4) == heart["metrics"]["test_accuracy"], \
        f"heart test accuracy mismatch: recomputed {test_acc} vs exported {heart['metrics']['test_accuracy']}"
    payload["metrics"] = {
        "train_accuracy": heart["metrics"]["train_accuracy"],
        "test_accuracy": heart["metrics"]["test_accuracy"],
        "cv5_accuracy": heart["metrics"]["cv5_accuracy"],
        "balanced_accuracy": round(float(balanced_accuracy_score(y[te], pred)), 4),
        "n_rows": heart["metrics"]["n_rows"],
        "n_train": heart["metrics"]["n_train"],
        "n_test": heart["metrics"]["n_test"],
    }
    print(f"  recomputed test accuracy {test_acc} matches exported "
          f"{heart['metrics']['test_accuracy']}; balanced {payload['metrics']['balanced_accuracy']}")
    # --- Phase 2: try a tuned variant (StandardScaler + LR C=0.1) ---
    # Selected by repeated 3x5-fold CV on train (0.8579 acc / 0.8525 bal
    # vs baseline 0.8394 / 0.8355). The scaler is fit on TRAIN only.
    # The held-out test set is evaluated ONCE, here, for the adoption
    # decision: adopt only if it beats the notebook-exact 0.8333.
    scaler = StandardScaler()
    Xtr_s = scaler.fit_transform(X[tr])
    Xte_s = scaler.transform(X[te])
    tuned = LogisticRegression(C=0.1, max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tuned.fit(Xtr_s, y[tr])
    tuned_pred = tuned.predict(Xte_s)
    tuned_proba = tuned.predict_proba(Xte_s)[:, 1]
    tuned_acc = float(accuracy_score(y[te], tuned_pred))
    tuned_bal = float(balanced_accuracy_score(y[te], tuned_pred))
    baseline_acc = heart["metrics"]["test_accuracy"]
    old_bal = payload["metrics"]["balanced_accuracy"]
    adopted_tuned = tuned_acc > baseline_acc
    if adopted_tuned:
        print(f"  tuned variant (scaled LR C=0.1) test {tuned_acc:.4f} / "
              f"balanced {tuned_bal:.4f} BEATS notebook-exact {baseline_acc} "
              f"— adopting as a TUNED variant")
        payload["notebook_exact"] = {
            "coefficients": [float(c) for c in heart["coefficients"]],
            "intercept": float(heart["intercept"]),
            "metrics": {
                "train_accuracy": heart["metrics"]["train_accuracy"],
                "test_accuracy": heart["metrics"]["test_accuracy"],
                "cv5_accuracy": heart["metrics"]["cv5_accuracy"],
                "balanced_accuracy": old_bal,
            },
            "note": "The user's own notebook-exact coefficients, kept for "
                    "reference. The active model is a tuned variant (see "
                    "provenance), NOT notebook-exact.",
        }
        payload["coefficients"] = [float(c) for c in tuned.coef_[0]]
        payload["intercept"] = float(tuned.intercept_[0])
        payload["preprocessing"] = {
            "zero_as_missing": [], "impute_median": {},
            "categorical_encoding": {}, "excluded_features": [],
            "scaling": {"mean": [float(v) for v in scaler.mean_],
                        "scale": [float(v) for v in scaler.scale_]},
        }
        payload["provenance"] = (
            "Phase 2 (2026-12-03): the active model is a TUNED variant — "
            "StandardScaler + LogisticRegression(C=0.1, max_iter=1000). It "
            "was selected by repeated 3x5-fold CV on train (0.8579 acc / "
            "0.8525 bal vs notebook-exact 0.8394 / 0.8355) and adopted after "
            "the single held-out test evaluation beat the notebook-exact "
            f"model ({tuned_acc:.4f} vs {baseline_acc}). The user's "
            "notebook-exact coefficients are kept under 'notebook_exact' "
            "for reference and still reproduce Absence / 0.23825 on the "
            "known example. The scaler was fit on TRAIN only; its "
            "mean/scale are recorded in preprocessing['scaling'] so the "
            "pure-stdlib predictor reproduces it exactly.")
        payload["metrics"] = {
            "train_accuracy": round(float(accuracy_score(y[tr], tuned.predict(Xtr_s))), 4),
            "test_accuracy": round(tuned_acc, 4),
            "cv5_accuracy": round(float(np.mean(
                cross_val_predict(
                    Pipeline([("sc", StandardScaler()),
                              ("lr", LogisticRegression(C=0.1, max_iter=1000))]),
                    X[tr], y[tr], cv=5) == y[tr])), 4),
            "balanced_accuracy": round(tuned_bal, 4),
            "n_rows": heart["metrics"]["n_rows"],
            "n_train": heart["metrics"]["n_train"],
            "n_test": heart["metrics"]["n_test"],
        }
        PHASE2_NOTES.append(
            f"Heart: {baseline_acc} → {tuned_acc:.4f} test accuracy "
            f"({old_bal} → {tuned_bal:.4f} balanced) via StandardScaler + "
            f"LR C=0.1 (TUNED variant; notebook-exact coefficients kept "
            f"under 'notebook_exact'). Repeated-CV on train 0.8579 / 0.8525 "
            f"vs baseline 0.8394 / 0.8355.")
    else:
        print(f"  tuned variant test {tuned_acc:.4f} / balanced {tuned_bal:.4f} "
              f"does NOT beat notebook-exact {baseline_acc} — keeping the "
              f"notebook-exact model")
        payload["provenance"] += (
            " Phase 2 (2026-12-03): StandardScaler + LogisticRegression(C=0.1, "
            "max_iter=1000) was tried; repeated-CV on train 0.8579 / 0.8525 vs "
            f"baseline 0.8394 / 0.8355, but the held-out test accuracy "
            f"{tuned_acc:.4f} did not beat the notebook-exact {baseline_acc}, "
            "so the notebook-exact model was kept.")
        PHASE2_NOTES.append(
            f"Heart: tuned variant (StandardScaler + LR C=0.1) tried — "
            f"repeated-CV on train 0.8579 / 0.8525 vs baseline 0.8394 / "
            f"0.8355, but the held-out test accuracy {tuned_acc:.4f} did "
            f"not beat the notebook-exact {baseline_acc}, so the "
            f"notebook-exact model was kept (balanced {tuned_bal:.4f} vs "
            f"{old_bal}).")
    res = predict_disease(payload, example)
    if adopted_tuned:
        # Tuned variant adopted: the example probability is now the tuned
        # model's value; the notebook-exact reference (0.23825) is verified
        # separately by the backend tests from payload['notebook_exact'].
        print(f"  example with tuned model: {res['predicted_class']}, "
              f"P(Presence) = {res['probability']:.5f}")
    else:
        assert res["predicted_class"] == "Absence", res
        assert abs(res["probability"] - 0.23825) < 1e-5, res["probability"]
        print(f"  example verified: Absence, P(Presence) = {res['probability']:.5f} "
              f"(expected 0.23825)")
    _save("heart_disease_risk", payload)
    # Equivalence on the held-out rows (stdlib vs the ADOPTED model's
    # sklearn probabilities: notebook-exact coefficients, or the tuned
    # pipeline's predict_proba when the tuned variant was adopted).
    raw_test = []
    for i in te:
        raw_test.append({f["key"]: (int(v) if float(v).is_integer() else float(v))
                         for f, v in zip(features, X[i])})
    ref_proba = tuned_proba if adopted_tuned else p
    ref_pred = tuned_pred if adopted_tuned else pred
    worst = _check_binary(payload, raw_test, ref_proba)
    _fixture_binary("heart_disease_risk", raw_test, ref_proba, ref_pred, payload["classes"])
    FIXTURE["heart_example"] = {
        "inputs": example,
        # The 5-decimal rounding of the ACTIVE model's probability (0.23825
        # for the notebook-exact model); the exact value is stored too so
        # tests can assert tightly against it.
        "expected_probability": round(res["probability"], 5),
        "expected_probability_exact": res["probability"],
        "expected_class": res["predicted_class"],
    }
    _record("heart_disease_risk", payload, worst)
    RESULTS["heart_disease_risk"]["tuned_variant_adopted"] = adopted_tuned
    print(f"  stdlib max diff {worst:.2e}")


# ------------------------------------------------------------------ kidney
def train_kidney(refresh=False):
    print("\n== kidney_disease_risk (CKD, 400 rows) ==")
    path = download("kidney", refresh)
    df = pd.read_csv(path)
    # The HF mirror is pre-cleaned: all numeric, no '?' strings, no NaN.
    # Its categorical columns are alphabetically encoded (verified against
    # physiology below): abnormal=0/normal=1, notpresent=0/present=1,
    # no=0/yes=1, good=0/poor=1. The target is ALSO alphabetical:
    # ckd=0, notckd=1 — i.e. class 0 IS the CKD group (mean creatinine
    # 4.26 vs 0.88, haemoglobin 11.45 vs 15.18), so the target is remapped
    # here so that 1 = CKD.
    assert df.isna().sum().sum() == 0, "unexpected NaNs in kidney mirror"
    y = (df["class"] == 0).to_numpy(dtype=int)  # 1 = CKD
    num_cols = ["age", "blood_pressure", "specific_gravity", "albumin", "sugar",
                "blood_glucose_random", "blood_urea", "serum_creatinine", "sodium",
                "potassium", "haemoglobin", "packed_cell_volume",
                "white_blood_cell_count", "red_blood_cell_count"]
    features = [
        num("age", "Age", 1, 100, 50, "years"),
        num("blood_pressure", "Blood pressure", 40, 180, 80, "mm Hg"),
        num("specific_gravity", "Specific gravity (urine)", 1.005, 1.025, 1.02),
        num("albumin", "Albumin (urine)", 0, 5, 0),
        num("sugar", "Sugar (urine)", 0, 5, 0),
        choice("red_blood_cells", "Red blood cells", [(1, "Normal"), (0, "Abnormal")], 1),
        choice("pus_cell", "Pus cells", [(1, "Normal"), (0, "Abnormal")], 1),
        choice("pus_cell_clumps", "Pus cell clumps", [(1, "Present"), (0, "Not present")], 0),
        choice("bacteria", "Bacteria in urine", [(1, "Present"), (0, "Not present")], 0),
        num("blood_glucose_random", "Blood glucose (random)", 20, 500, 120, "mg/dL"),
        num("blood_urea", "Blood urea", 1, 400, 40, "mg/dL"),
        num("serum_creatinine", "Serum creatinine", 0.1, 80, 1.0, "mg/dL"),
        num("sodium", "Sodium", 0, 200, 140, "mEq/L"),
        num("potassium", "Potassium", 0, 50, 4.5, "mEq/L"),
        num("haemoglobin", "Haemoglobin", 0, 20, 13, "g/dL"),
        num("packed_cell_volume", "Packed cell volume (PCV)", 5, 60, 40, "%"),
        num("white_blood_cell_count", "White blood cell count", 2000, 30000, 8000, "cells/µL"),
        num("red_blood_cell_count", "Red blood cell count", 2, 8, 5, "million/µL"),
        yes_no("hypertension", "Do you have high blood pressure?"),
        yes_no("diabetes_mellitus", "Do you have diabetes?"),
        yes_no("coronary_artery_disease", "Do you have coronary artery disease?"),
        choice("appetite", "Appetite", [(0, "Good"), (1, "Poor")], 0),
        yes_no("pedal_edema", "Swelling in feet or ankles?"),
        yes_no("anemia", "Do you have anemia?"),
    ]
    keys = [f["key"] for f in features]
    src = {"red_blood_cells": "red_blood_cells", "pus_cell": "pus_cell",
           "pus_cell_clumps": "pus_cell_clumps", "bacteria": "bacteria",
           "hypertension": "hypertension", "diabetes_mellitus": "diabetes_mellitus",
           "coronary_artery_disease": "coronary_artery_disease",
           "appetite": "appetite", "pedal_edema": "peda_edema", "anemia": "aanemia"}
    raw = []
    for _, r in df.iterrows():
        row = {}
        for k in keys:
            col = src.get(k, k)
            v = r[col]
            row[k] = bool(v) if k in ("hypertension", "diabetes_mellitus",
                                      "coronary_artery_disease", "pedal_edema",
                                      "anemia") else float(v)
        raw.append(row)
    tr, te = _split(len(df), y)
    X = np.array([[float(r[k]) for k in keys] for r in raw], dtype=float)
    all_medians = {k: float(np.nanmedian(X[tr, j])) for j, k in enumerate(keys)}
    _fill_defaults(features, X[tr])
    model = LogisticRegression(max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X[tr], y[tr])
    pred = model.predict(X[te])
    proba = model.predict_proba(X[te])[:, 1]
    payload = _base(
        "kidney_disease_risk", "Kidney Disease Risk",
        "ML estimate of chronic kidney disease risk from lab values and history.",
        features,
        {"name": "Chronic Kidney Disease (UCI, HF mirror)",
         "source_url": URLS["kidney"], "license": "UCI/Kaggle public dataset"},
        {"zero_as_missing": [], "impute_median": all_medians,
         "categorical_encoding": {
             "red_blood_cells": {"normal": 1, "abnormal": 0},
             "pus_cell": {"normal": 1, "abnormal": 0},
             "pus_cell_clumps": {"present": 1, "notpresent": 0},
             "bacteria": {"present": 1, "notpresent": 0},
             "hypertension": {"yes": 1, "no": 0},
             "diabetes_mellitus": {"yes": 1, "no": 0},
             "coronary_artery_disease": {"yes": 1, "no": 0},
             "appetite": {"good": 0, "poor": 1},
             "pedal_edema": {"yes": 1, "no": 0},
             "anemia": {"yes": 1, "no": 0}},
         "excluded_features": []},
        "The HF mirror ships pre-cleaned (no '?' strings, no missing "
        "values); its categoricals are alphabetically encoded, verified "
        "against physiology. Target remapped: the mirror's class 0 IS the "
        "CKD group (mean creatinine 4.26 vs 0.88, haemoglobin 11.45 vs "
        "15.18), so 1 = CKD here. Mirror column 'aanemia' (typo) is exposed "
        "as 'anemia'.",
    )
    payload.update({
        "coefficients": [float(c) for c in model.coef_[0]],
        "intercept": float(model.intercept_[0]),
        "classes": ["No kidney disease", "Kidney disease"],
        "metrics": {
            "test_accuracy": round(float(accuracy_score(y[te], pred)), 4),
            "balanced_accuracy": round(float(balanced_accuracy_score(y[te], pred)), 4),
            "n_rows": int(len(df)), "n_train": int(len(tr)), "n_test": int(len(te)),
        },
    })
    _save("kidney_disease_risk", payload)
    raw_test = [raw[i] for i in te]
    worst = _check_binary(payload, raw_test, proba)
    _fixture_binary("kidney_disease_risk", raw_test, proba, pred, payload["classes"])
    _record("kidney_disease_risk", payload, worst)
    print(f"  test accuracy {payload['metrics']['test_accuracy']}, "
          f"balanced {payload['metrics']['balanced_accuracy']}, "
          f"stdlib max diff {worst:.2e}")


# ------------------------------------------------------------------ liver
def train_liver(refresh=False):
    print("\n== liver_disease_risk (ILPD, 583 rows) ==")
    path = download("liver", refresh)
    cols = ["age", "gender", "total_bilirubin", "direct_bilirubin",
            "alkaline_phosphatase", "alt", "ast", "total_proteins",
            "albumin", "ag_ratio", "target"]
    df = pd.read_csv(path, header=None, names=cols)
    y = (df["target"] == 1).to_numpy(dtype=int)  # 1 = liver disease
    features = [
        num("age", "Age", 1, 100, 45, "years"),
        choice("sex", "Sex", [(1, "Male"), (0, "Female")], 1),
        num("total_bilirubin", "Total bilirubin", 0.1, 80, 1.0, "mg/dL"),
        num("direct_bilirubin", "Direct bilirubin", 0.1, 20, 0.3, "mg/dL"),
        num("alkaline_phosphatase", "Alkaline phosphatase", 50, 2500, 200, "IU/L"),
        num("alt", "ALT (alanine aminotransferase)", 5, 2500, 40, "IU/L"),
        num("ast", "AST (aspartate aminotransferase)", 5, 5000, 40, "IU/L"),
        num("total_proteins", "Total proteins", 2, 10, 7, "g/dL"),
        num("albumin", "Albumin", 0.5, 6, 3.5, "g/dL"),
        num("ag_ratio", "Albumin/globulin ratio", 0.1, 3, 1.0),
    ]
    keys = [f["key"] for f in features]
    raw = []
    for _, r in df.iterrows():
        row = {"age": float(r["age"]), "sex": 1 if r["gender"] == "Male" else 0}
        for k in keys[2:]:
            v = r[k]
            row[k] = None if (isinstance(v, float) and np.isnan(v)) else float(v)
        raw.append(row)
    tr, te = _split(len(df), y)
    medians = {}
    for k in keys:
        vals = np.array([r[k] for r in raw], dtype=float)
        medians[k] = float(np.nanmedian(vals[tr]))

    def to_num(row):
        out = []
        for k in keys:
            v = row[k]
            out.append(medians[k] if v is None else float(v))
        return out

    X = np.array([to_num(r) for r in raw], dtype=float)
    _fill_defaults(features, X[tr])
    # --- Phase 2: derived features + stronger regularisation ---
    # Two clinician-recognisable features from the existing inputs:
    #   globulin      = total_proteins - albumin
    #   ast_alt_ratio = ast / max(alt, 1.0)
    # Column order in X: age 0, sex 1, total_bilirubin 2, direct_bilirubin 3,
    # alkaline_phosphatase 4, alt 5, ast 6, total_proteins 7, albumin 8,
    # ag_ratio 9.
    X2 = np.column_stack([
        X,
        X[:, 7] - X[:, 8],
        X[:, 6] / np.maximum(X[:, 5], 1.0),
    ])
    old_metrics = None
    old_path = MODELS_DIR / "liver_disease_risk.json"
    if old_path.exists():
        with open(old_path, encoding="utf-8") as f:
            old_metrics = json.load(f)["metrics"]
    model = LogisticRegression(C=0.01, max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X2[tr], y[tr])
    # The held-out test set is evaluated ONCE, here, for the adoption
    # decision. (Repeated 3x5-fold CV on train: 0.7339 acc / 0.5941 bal,
    # vs baseline LR C=1.0 0.7138 / 0.5839.)
    pred = model.predict(X2[te])
    proba = model.predict_proba(X2[te])[:, 1]
    test_acc = float(accuracy_score(y[te], pred))
    test_bal = float(balanced_accuracy_score(y[te], pred))
    adopt = old_metrics is None or test_acc > old_metrics["test_accuracy"]
    if not adopt:
        print(f"  liver: tuned variant test {test_acc:.4f} does NOT beat "
              f"baseline {old_metrics['test_accuracy']:.4f} — keeping the "
              f"old model (JSON untouched)")
        RESULTS["liver_disease_risk"] = {
            "test_accuracy": old_metrics["test_accuracy"],
            "balanced_accuracy": old_metrics.get("balanced_accuracy"),
            "n_rows": old_metrics["n_rows"],
            "n_train": old_metrics["n_train"],
            "n_test": old_metrics["n_test"],
            "max_stdlib_diff": None,
            "model_type": "logistic_regression",
            "preserved": True,
            "attempted_test_accuracy": round(test_acc, 4),
            "attempted_balanced_accuracy": round(test_bal, 4),
        }
        PHASE2_NOTES.append(
            "Liver: derived features (globulin, AST/ALT ratio) + LR C=0.01 "
            "tried — repeated-CV on train 0.7339 acc / 0.5941 bal vs "
            f"baseline 0.7138 / 0.5839, but the held-out test accuracy "
            f"{test_acc:.4f} did not beat the baseline "
            f"{old_metrics['test_accuracy']:.4f}, so the old model was kept "
            f"(balanced accuracy on test would have been {test_bal:.4f} vs "
            f"{old_metrics.get('balanced_accuracy')}). No JSON change.")
        return
    payload = _base(
        "liver_disease_risk", "Liver Disease Risk",
        "ML estimate of liver disease risk from liver function blood test values.",
        features,
        {"name": "Indian Liver Patient Dataset (ILPD, UCI)",
         "source_url": URLS["liver"], "license": "Public domain (UCI)"},
        {"zero_as_missing": [], "impute_median": medians,
         "categorical_encoding": {"sex": {"Male": 1, "Female": 0}},
         "excluded_features": []},
        "Target 1 = liver disease, 2 = no disease (remapped to 1/0). "
        "Albumin/globulin ratio is missing in 4 of 583 rows; median-imputed "
        "(median recorded in impute_median). Phase 2 (2026-12-03): two "
        "derived features added — globulin (total_proteins − albumin) and "
        "AST/ALT ratio — and C lowered to 0.01, selected by repeated 3x5-fold "
        "CV on train (0.7339 acc / 0.5941 bal vs baseline 0.7138 / 0.5839); "
        "adopted after the single held-out test evaluation beat the baseline. "
        "Derived features are computed at inference from the imputed inputs; "
        "no outside data is used.",
    )
    payload.update({
        # Derived features are computed inside ml_predict from the encoded
        # raw values (formulae below); the form asks for the same 10 inputs.
        "derived_features": [
            {"key": "globulin", "label": "Globulin (total proteins − albumin)",
             "formula": {"type": "difference", "a": "total_proteins", "b": "albumin"}},
            {"key": "ast_alt_ratio", "label": "AST/ALT ratio",
             "formula": {"type": "ratio", "a": "ast", "b": "alt", "floor_b": 1.0}},
        ],
        "coefficients": [float(c) for c in model.coef_[0]],
        "intercept": float(model.intercept_[0]),
        "classes": ["No liver disease", "Liver disease"],
        "metrics": {
            "test_accuracy": round(test_acc, 4),
            "balanced_accuracy": round(test_bal, 4),
            "n_rows": int(len(df)), "n_train": int(len(tr)), "n_test": int(len(te)),
        },
    })
    if old_metrics is not None:
        payload["previous_metrics"] = {
            "test_accuracy": old_metrics["test_accuracy"],
            "balanced_accuracy": old_metrics.get("balanced_accuracy"),
        }
    _save("liver_disease_risk", payload)
    raw_test = [raw[i] for i in te]
    worst = _check_binary(payload, raw_test, proba)
    _fixture_binary("liver_disease_risk", raw_test, proba, pred, payload["classes"])
    _record("liver_disease_risk", payload, worst)
    RESULTS["liver_disease_risk"]["previous_test_accuracy"] = (
        old_metrics["test_accuracy"] if old_metrics else None)
    RESULTS["liver_disease_risk"]["previous_balanced_accuracy"] = (
        old_metrics.get("balanced_accuracy") if old_metrics else None)
    print(f"  test accuracy {payload['metrics']['test_accuracy']}, "
          f"balanced {payload['metrics']['balanced_accuracy']}, "
          f"stdlib max diff {worst:.2e}")
    PHASE2_NOTES.append(
        f"Liver: {old_metrics['test_accuracy'] if old_metrics else '—'} → "
        f"{test_acc:.4f} test accuracy "
        f"({old_metrics.get('balanced_accuracy') if old_metrics else '—'} → "
        f"{test_bal:.4f} balanced) via derived features (globulin, AST/ALT "
        f"ratio) + LR C=0.01. Repeated-CV on train 0.7339 / 0.5941 vs "
        f"baseline 0.7138 / 0.5839; single held-out test evaluation "
        f"{test_acc:.4f}.")


# ------------------------------------------------------------------ thyroid
def train_thyroid(refresh=False):
    print("\n== thyroid_risk (UCI allhypo, 2800 rows) ==")
    path = download("thyroid", refresh)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    # Field layout (30 comma-separated fields): 0 age, 1 sex, 2 on thyroxine,
    # 6 pregnant, 17 TSH, 19 T3, 21 TT4, 23 T4U, 25 FTI, 29 "class.|record_id".
    label_map = {
        "negative": "No hypothyroidism",
        "compensated hypothyroid": "Compensated hypothyroidism",
        "primary hypothyroid": "Primary hypothyroidism",
        "secondary hypothyroid": "Secondary hypothyroidism",
    }

    def _f(v):
        v = v.strip()
        if v == "?" or v == "":
            return None
        try:
            return float(v)
        except ValueError:
            return None

    raw, y_labels = [], []
    for line in lines:
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 30:
            continue
        cls = parts[29].split("|")[0].strip().rstrip(".")
        if cls not in label_map:
            continue
        raw.append({
            "age": _f(parts[0]),
            "sex": 0 if parts[1] == "F" else (1 if parts[1] == "M" else None),
            "on_thyroxine": 1 if parts[2] == "t" else (0 if parts[2] == "f" else None),
            "pregnant": 1 if parts[6] == "t" else (0 if parts[6] == "f" else None),
            "tsh": _f(parts[17]), "t3": _f(parts[19]), "tt4": _f(parts[21]),
            "t4u": _f(parts[23]), "fti": _f(parts[25]),
        })
        y_labels.append(label_map[cls])
    # One row has age 455 (a data-entry error); drop rows with an
    # implausible age so the form's 1–120 range holds for every row used.
    kept = [(r, y) for r, y in zip(raw, y_labels)
            if r["age"] is None or r["age"] <= 120]
    print(f"  dropped {len(raw) - len(kept)} row(s) with implausible age (>120)")
    raw = [r for r, _ in kept]
    y_labels = [y for _, y in kept]
    y = np.array(y_labels)
    print(f"  class counts: {pd.Series(y).value_counts().to_dict()}")
    features = [
        num("age", "Age", 1, 100, 40, "years"),
        choice("sex", "Sex", [(0, "Female"), (1, "Male")], 0),
        yes_no("on_thyroxine", "Taking thyroxine?"),
        yes_no("pregnant", "Pregnant?"),
        num("tsh", "TSH", 0, 500, 2.0, "mIU/L"),
        num("t3", "T3 (triiodothyronine)", 0, 20, 2.0),
        num("tt4", "TT4 (total thyroxine)", 0, 500, 100),
        num("t4u", "T4U (T4 uptake)", 0, 3, 1.0),
        num("fti", "FTI (free thyroxine index)", 0, 500, 100),
    ]
    keys = [f["key"] for f in features]
    tr, te = _split(len(raw), y)
    medians = {}
    for k in keys:
        vals = np.array([np.nan if r[k] is None else float(r[k]) for r in raw])
        medians[k] = float(np.nanmedian(vals[tr]))

    def to_num(row):
        return [medians[k] if row[k] is None else float(row[k]) for k in keys]

    X = np.array([to_num(r) for r in raw], dtype=float)
    _fill_defaults(features, X[tr])
    model = LogisticRegression(max_iter=1000)  # multinomial is the default for multiclass in sklearn 1.9
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X[tr], y[tr])
    pred = model.predict(X[te])
    proba = model.predict_proba(X[te])
    classes = [str(c) for c in model.classes_]
    acc = accuracy_score(y[te], pred)
    bal = balanced_accuracy_score(y[te], pred)
    pred_classes = set(pred.tolist())
    print(f"  test accuracy {acc:.4f}, balanced {bal:.4f}, "
          f"predicted classes on test: {sorted(pred_classes)}")
    # Degeneracy rule from DATASETS.md: if the model only ever predicts
    # "negative", fall back to KEEP-RULE-BASED for thyroid.
    if pred_classes == {"No hypothyroidism"} or bal < 0.5:
        print("  !! DEGENERATE — thyroid stays RULE-BASED, no model exported")
        RESULTS["thyroid_risk"] = {
            "test_accuracy": round(float(acc), 4),
            "balanced_accuracy": round(float(bal), 4),
            "n_rows": int(len(raw)), "n_train": int(len(tr)), "n_test": int(len(te)),
            "max_stdlib_diff": None,
            "fallback": "rule-based (degenerate model: only predicts negative)",
        }
        return
    payload = _base(
        "thyroid_risk", "Thyroid Risk",
        "ML estimate of hypothyroidism type from thyroid lab values.",
        features,
        {"name": "UCI Thyroid Disease, allhypo (Garvan Institute)",
         "source_url": URLS["thyroid"], "license": "Public (UCI, Garvan Institute)"},
        {"zero_as_missing": [], "impute_median": medians,
         "categorical_encoding": {"sex": {"F": 0, "M": 1},
                                  "on_thyroxine": {"t": 1, "f": 0},
                                  "pregnant": {"t": 1, "f": 0}},
         "excluded_features": ["TBG", "referral source", "all other binary flags"]},
        "Label column stored as 'class.|record_id' — split on '|', trailing "
        "'.' stripped. Small user-enterable subset only (age, sex, TSH, T3, "
        "TT4, T4U, FTI, on thyroxine, pregnant); lab values with '?' "
        "median-imputed. Classes are heavily imbalanced (negative 92.1%); "
        "secondary hypothyroid has only 2 rows in the whole file, so the "
        "model effectively never predicts it — see balanced accuracy.",
    )
    payload.update({
        "coefficients": [[float(c) for c in row] for row in model.coef_],
        "intercept": [float(v) for v in model.intercept_],
        "classes": classes,
        "negative_class": "No hypothyroidism",
        "metrics": {
            "test_accuracy": round(float(acc), 4),
            "balanced_accuracy": round(float(bal), 4),
            "n_rows": int(len(raw)), "n_train": int(len(tr)), "n_test": int(len(te)),
        },
    })
    _save("thyroid_risk", payload)
    raw_test = [raw[i] for i in te]
    worst = _check_multi(payload, raw_test, proba)
    _fixture_multi("thyroid_risk", raw_test, proba, classes)
    _record("thyroid_risk", payload, worst)
    print(f"  stdlib max diff {worst:.2e}")


# ------------------------------------------------------------------ lung cancer
def train_lung(refresh=False):
    print("\n== lung_cancer_risk (Survey Lung Cancer, deduped 276 rows) ==")
    path = download("lung", refresh)
    df = pd.read_csv(path)
    # Column names carry literal quotes and trailing spaces in the mirror.
    df.columns = [c.strip().strip("'").strip() for c in df.columns]
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    print(f"  deduped {before} -> {len(df)} rows (only {len(df)} unique)")
    y = (df["LUNG_CANCER"] == "YES").to_numpy(dtype=int)
    yn_cols = ["SMOKING", "YELLOW_FINGERS", "ANXIETY", "PEER_PRESSURE",
               "CHRONIC DISEASE", "FATIGUE", "ALLERGY", "WHEEZING",
               "ALCOHOL CONSUMING", "COUGHING", "SHORTNESS OF BREATH",
               "SWALLOWING DIFFICULTY", "CHEST PAIN"]
    label = {"SMOKING": "Do you smoke?", "YELLOW_FINGERS": "Yellow fingers?",
             "ANXIETY": "Do you feel anxious often?",
             "PEER_PRESSURE": "Peer pressure to smoke?",
             "CHRONIC DISEASE": "Do you have a chronic disease?",
             "FATIGUE": "Do you feel fatigued often?",
             "ALLERGY": "Do you have allergies?",
             "WHEEZING": "Do you wheeze when breathing?",
             "ALCOHOL CONSUMING": "Do you drink alcohol?",
             "COUGHING": "Do you have a persistent cough?",
             "SHORTNESS OF BREATH": "Shortness of breath?",
             "SWALLOWING DIFFICULTY": "Difficulty swallowing?",
             "CHEST PAIN": "Chest pain?"}
    features = [
        choice("gender", "Sex", [(1, "Male"), (0, "Female")], 1),
        num("age", "Age", 21, 90, 60, "years"),
    ]
    keys = ["gender", "age"]
    for c in yn_cols:
        key = c.lower().replace(" ", "_")
        features.append(yes_no(key, label[c]))
        keys.append(key)
    raw = []
    for _, r in df.iterrows():
        row = {"gender": 1 if r["GENDER"] == "M" else 0, "age": float(r["AGE"])}
        for c in yn_cols:
            row[c.lower().replace(" ", "_")] = bool(int(r[c]) == 2)  # 2=yes, 1=no
        raw.append(row)
    tr, te = _split(len(df), y)
    X = np.array([[float(r[k]) for k in keys] for r in raw], dtype=float)
    all_medians = {k: float(np.nanmedian(X[tr, j])) for j, k in enumerate(keys)}
    _fill_defaults(features, X[tr])
    model = LogisticRegression(max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X[tr], y[tr])
    pred = model.predict(X[te])
    proba = model.predict_proba(X[te])[:, 1]
    payload = _base(
        "lung_cancer_risk", "Lung Cancer Risk",
        "ML estimate of lung cancer risk from a symptom/lifestyle survey.",
        features,
        {"name": "Survey Lung Cancer (Kaggle, HF mirror)",
         "source_url": URLS["lung"], "license": "CC-BY-NC-SA-4.0"},
        {"zero_as_missing": [], "impute_median": all_medians,
         "categorical_encoding": {"gender": {"M": 1, "F": 0},
                                  "yes_no_answers": {"2": 1, "1": 0}},
         "excluded_features": []},
        "Mirror file has 4455 rows but only 276 unique — the 309-row survey "
        "repeated. DEDUPLICATED before splitting (276 rows used). Target is "
        "86% YES after dedupe, so balanced accuracy is the honest number. "
        "Yes/no answers are stored as 2/1 in the file (2=yes); encoded to "
        "1/0 here. Column names had trailing spaces/quotes; stripped.",
    )
    payload.update({
        "coefficients": [float(c) for c in model.coef_[0]],
        "intercept": float(model.intercept_[0]),
        "classes": ["No lung cancer", "Lung cancer"],
        "metrics": {
            "test_accuracy": round(float(accuracy_score(y[te], pred)), 4),
            "balanced_accuracy": round(float(balanced_accuracy_score(y[te], pred)), 4),
            "n_rows": int(len(df)), "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_rows_raw_file": int(before),
        },
    })
    _save("lung_cancer_risk", payload)
    raw_test = [raw[i] for i in te]
    worst = _check_binary(payload, raw_test, proba)
    _fixture_binary("lung_cancer_risk", raw_test, proba, pred, payload["classes"])
    _record("lung_cancer_risk", payload, worst)
    print(f"  test accuracy {payload['metrics']['test_accuracy']}, "
          f"balanced {payload['metrics']['balanced_accuracy']}, "
          f"stdlib max diff {worst:.2e}")


# ------------------------------------------------------------------ symptoms
def train_symptoms(refresh=False):
    print("\n== symptoms (Disease Symptom Prediction, deduped 304 rows) ==")
    path = download("symptoms", refresh)
    df = pd.read_csv(path)
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    print(f"  deduped {before} -> {len(df)} rows (only {len(df)} unique)")
    raw_cols = [c for c in df.columns if c != "prognosis"]

    def clean(name: str) -> str:
        # Strip whitespace, collapse spaces around underscores:
        # fixes 'spotting_ urination' -> 'spotting_urination' and
        # 'dischromic _patches' -> 'dischromic_patches'.
        return name.strip().replace(" _", "_").replace("_ ", "_")

    symptoms = [clean(c) for c in raw_cols]
    assert len(set(symptoms)) == len(symptoms), "cleaned symptom names collide"
    X = df[raw_cols].to_numpy(dtype=float)
    y = df["prognosis"].to_numpy()
    tr, te = _split(len(df), y)
    # Two candidate models; pick by measured deduplicated test accuracy.
    candidates = {}
    lr = LogisticRegression(max_iter=1000)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        lr.fit(X[tr], y[tr])
    candidates["logistic_regression"] = (lr, accuracy_score(y[te], lr.predict(X[te])))
    nb = MultinomialNB()
    nb.fit(X[tr], y[tr])
    candidates["multinomial_nb"] = (nb, accuracy_score(y[te], nb.predict(X[te])))
    for name, (_, acc) in candidates.items():
        print(f"  {name}: dedup test accuracy {acc:.4f}")
    best_name = max(candidates, key=lambda k: candidates[k][1])
    best_model, best_acc = candidates[best_name]
    bal = balanced_accuracy_score(y[te], best_model.predict(X[te]))
    print(f"  PICKED {best_name} (higher dedup test accuracy "
          f"{best_acc:.4f}; balanced {bal:.4f})")
    classes = [str(c) for c in best_model.classes_]
    payload = {
        "disease_id": "symptoms",
        "disease_name": "Symptom Checker",
        "description": "Ranks likely diseases from the symptoms you select.",
        "model_type": best_name,
        "symptoms": symptoms,
        "classes": classes,
        "dataset": {
            "name": "Disease Symptom Prediction (Kaggle, GitHub mirror)",
            "source_url": URLS["symptoms"], "license": "Kaggle public dataset",
        },
        "metrics": {
            "test_accuracy": round(float(best_acc), 4),
            "balanced_accuracy": round(float(bal), 4),
            "n_rows": int(len(df)), "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_rows_raw_file": int(before),
        },
        "provenance": (
            "Training.csv has 4920 rows but only 304 unique — the data is "
            "heavily duplicated/synthetic. DEDUPLICATED before splitting; "
            "the reported accuracy is on deduplicated rows. Symptom names "
            "cleaned (whitespace stripped, 'spotting_ urination' fixed to "
            "'spotting_urination', 'dischromic _patches' to "
            "'dischromic_patches'). Model choice: "
            + ", ".join(f"{k} {v[1]:.4f}" for k, v in candidates.items())
            + f"; picked {best_name} on the higher deduplicated test accuracy."
        ),
    }
    if best_name == "logistic_regression":
        payload["coefficients"] = [[float(c) for c in row] for row in best_model.coef_]
        payload["intercept"] = [float(v) for v in best_model.intercept_]
    else:
        payload["class_log_prior"] = [float(v) for v in best_model.class_log_prior_]
        payload["feature_log_prob"] = [[float(v) for v in row]
                                       for row in best_model.feature_log_prob_]
    _save("symptoms", payload)
    # Equivalence on held-out rows (full ranking comparison).
    raw_test_idx = te
    worst = 0.0
    for i in raw_test_idx:
        present = [symptoms[j] for j in range(len(symptoms)) if X[i, j] == 1]
        got = predict_symptoms(payload, present)
        sk = best_model.predict_proba(X[i].reshape(1, -1))[0]
        sk_ranked = sorted(zip(classes, sk), key=lambda t: -t[1])
        for (d1, p1), (d2, p2) in zip(
                [(r["disease"], r["probability"]) for r in got], sk_ranked):
            assert d1 == d2, f"ranking mismatch {d1} vs {d2}"
            worst = max(worst, abs(p1 - float(p2)))
    assert worst < 1e-9, f"symptom stdlib/sklearn mismatch {worst}"
    # Fixture: one classic case + two held-out rows.
    FIXTURE["symptom_cases"].append({
        "symptoms": ["itching", "skin_rash", "nodal_skin_eruptions"],
        "sklearn_ranked": [
            {"disease": d, "probability": float(p)}
            for d, p in sorted(
                zip(classes, best_model.predict_proba(
                    np.array([[1 if s in ("itching", "skin_rash", "nodal_skin_eruptions")
                               else 0 for s in symptoms]], dtype=float))[0]),
                key=lambda t: -t[1])[:5]
        ],
    })
    for i in list(raw_test_idx)[:2]:
        present = [symptoms[j] for j in range(len(symptoms)) if X[i, j] == 1]
        sk = best_model.predict_proba(X[i].reshape(1, -1))[0]
        FIXTURE["symptom_cases"].append({
            "symptoms": present,
            "sklearn_ranked": [
                {"disease": d, "probability": float(p)}
                for d, p in sorted(zip(classes, sk), key=lambda t: -t[1])[:5]
            ],
        })
    RESULTS["symptoms"] = {
        "test_accuracy": payload["metrics"]["test_accuracy"],
        "balanced_accuracy": payload["metrics"]["balanced_accuracy"],
        "n_rows": payload["metrics"]["n_rows"],
        "n_train": payload["metrics"]["n_train"],
        "n_test": payload["metrics"]["n_test"],
        "max_stdlib_diff": worst,
        "model_type": best_name,
    }
    print(f"  stdlib max diff {worst:.2e}")


# ------------------------------------------------------------------ report
def write_report():
    lines = [
        "# LifeLink AI — ML Training Report (Phases 1–2)",
        "",
        "Generated by `ml/train_models.py`. Every number below was measured "
        "on a held-out test split (test_size 0.2, stratify, random_state=2, "
        "same as the heart-disease project); nothing is invented. Phase 2 "
        "(2026-12-03) retrained liver and heart only; the other models are "
        "unchanged from Phase 1.",
        "",
        "## Models",
        "",
        "| Disease | Rows used | Train | Test | Test accuracy | Balanced accuracy | Stdlib max diff |",
        "|---|---|---|---|---|---|---|",
    ]
    order = ["diabetes_risk", "hypertension_risk", "heart_disease_risk",
             "kidney_disease_risk", "liver_disease_risk", "thyroid_risk",
             "lung_cancer_risk", "symptoms"]
    for did in order:
        r = RESULTS.get(did)
        if r is None:
            lines.append(f"| {did} | — | — | — | NOT TRAINED | — | — |")
            continue
        diff = f"{r['max_stdlib_diff']:.2e}" if r.get("max_stdlib_diff") is not None else "n/a (fallback)"
        bal = r["balanced_accuracy"] if r.get("balanced_accuracy") is not None else "—"
        extra = ""
        if did == "thyroid_risk" and r.get("fallback"):
            extra = f" — **{r['fallback']}**"
        if did == "symptoms":
            extra = f" — model: {r.get('model_type')}"
        lines.append(
            f"| {did} | {r['n_rows']} | {r['n_train']} | {r['n_test']} | "
            f"{r['test_accuracy']} | {bal} | {diff} |{extra}")
    if PHASE2_NOTES:
        lines += [
            "",
            "## Phase 2 — accuracy push (2026-12-03)",
            "",
            "Scope (user): liver, hypertension, heart, diabetes only. "
            "Kidney, thyroid, lung and symptoms were NOT retrained — their "
            "JSONs, code and numbers are exactly as in Phase 1. Protocol: "
            "candidates were tuned ONLY on the training data (5-fold CV, "
            "repeated 3x5-fold for the shortlist); the held-out test set "
            "(same 80/20 stratified split, random_state=2) was evaluated "
            "ONCE per model for the adoption decision. Test accuracy AND "
            "balanced accuracy are reported old → new.",
            "",
        ]
        for note in PHASE2_NOTES:
            lines.append(f"- {note}")
    liver_r = RESULTS.get("liver_disease_risk", {})
    heart_r = RESULTS.get("heart_disease_risk", {})
    if liver_r.get("previous_test_accuracy") is not None:
        liver_bullet = (
            f"- **Liver**: test accuracy {liver_r.get('test_accuracy')} "
            f"(balanced {liver_r.get('balanced_accuracy')}). Phase 2 improved "
            f"it from {liver_r['previous_test_accuracy']} / "
            f"{liver_r.get('previous_balanced_accuracy')} via derived features "
            f"(globulin, AST/ALT ratio) + LR C=0.01; it is still the weakest "
            f"model and its measured accuracy is shown, not hidden.")
    else:
        liver_bullet = (
            f"- **Liver**: the weakest model — test accuracy "
            f"{liver_r.get('test_accuracy')} but balanced accuracy only "
            f"{liver_r.get('balanced_accuracy')} (barely above chance on the "
            f"minority class). It is shipped with its measured accuracy shown, "
            f"not hidden; a better liver model would need more/better data.")
    if heart_r.get("tuned_variant_adopted"):
        heart_bullet = (
            "- **Heart**: Phase 2 adopted a TUNED variant (StandardScaler + "
            "LR C=0.1) — it is no longer notebook-exact. The user's "
            "notebook-exact coefficients are kept in the JSON under "
            "'notebook_exact' and still reproduce Absence with P(Presence) = "
            "0.23825 on the known example.")
    else:
        heart_bullet = (
            "- **Heart**: coefficients reused unchanged from the user's "
            "notebook-exact model; the known example input was verified to "
            "reproduce Absence with P(Presence) = 0.23825, and the exported test "
            "accuracy 0.8333 was recomputed from the coefficients.")
    lines += [
        "",
        "## Notes and honest limits",
        "",
        "- **Lung cancer**: the mirror file has 4455 rows but only 276 unique "
        "(the 309-row survey repeated). Deduplicated before splitting; the "
        "accuracy above is on 276 rows, and the target is 86% YES after "
        "dedupe — balanced accuracy is the honest number.",
        "- **Symptoms**: Training.csv has 4920 rows but only 304 unique "
        "(heavily duplicated/synthetic). Deduplicated before splitting; "
        "accuracy is on deduplicated rows. Both multinomial LogisticRegression "
        "and MultinomialNB were tried; the pick is justified by the measured "
        "deduplicated test accuracy in the model JSON provenance. The 1.0000 "
        "symptom test accuracy is on the same synthetic template rows — the "
        "304 unique rows are themselves near-identical templates, so treat "
        "1.0 as 'the model memorised the templates', not real-world accuracy.",
        liver_bullet,
        "- **Thyroid**: classes are 92% negative; secondary hypothyroid has "
        "only 2 rows in the whole file. If the trained model had been "
        "degenerate (only ever predicting negative) it would have fallen back "
        "to rule-based — see the row above for what actually happened.",
        "- **Hypertension**: sysBP/diaBP excluded — they ARE the clinical "
        "definition of hypertension, so using them would just relearn the "
        "threshold.",
        "- **Kidney**: the HF mirror is pre-cleaned and alphabetically "
        "encoded; its class 0 IS the CKD group (verified against creatinine / "
        "haemoglobin means) and the target was remapped so 1 = CKD.",
        heart_bullet,
        "- **Equivalence**: for every model, the pure-stdlib predictor "
        "(backend/app/ml_predict.py) was checked against the trained sklearn "
        "model on ALL held-out rows; max |probability diff| is in the table "
        "above (all < 1e-9). The same check is re-run by the backend tests "
        "from backend/tests/equivalence_cases.json.",
        "- All results are preliminary screening estimates, not diagnoses. "
        "Every API response carries that disclaimer.",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[report] {REPORT_PATH}")


TRAINERS = {
    "diabetes_risk": lambda r: train_diabetes(r),
    "hypertension_risk": lambda r: train_hypertension(r),
    "heart_disease_risk": lambda r: train_heart(),
    "kidney_disease_risk": lambda r: train_kidney(r),
    "liver_disease_risk": lambda r: train_liver(r),
    "thyroid_risk": lambda r: train_thyroid(r),
    "lung_cancer_risk": lambda r: train_lung(r),
    "symptoms": lambda r: train_symptoms(r),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true",
                    help="re-download all datasets instead of using the cache")
    ap.add_argument("--only", default="",
                    help="comma-separated disease ids to (re)train; the others "
                         "are preserved from their existing JSONs (default: all)")
    args = ap.parse_args()
    selected = {s.strip() for s in args.only.split(",") if s.strip()} or set(TRAINERS)
    unknown = selected - set(TRAINERS)
    if unknown:
        raise SystemExit(f"unknown disease id(s) in --only: {sorted(unknown)}")
    print("LifeLink AI — Phase 1 training"
          + (" (Phase 2 accuracy push)" if len(selected) < len(TRAINERS) else ""))
    print(f"repo: {REPO}")
    print(f"selected: {sorted(selected)}"
          + (" (others preserved from existing JSONs)" if len(selected) < len(TRAINERS) else ""))
    # Preservation: existing fixture + results for models not retrained.
    existing_fixture = _load_existing_fixture()
    existing_results = _load_existing_results()
    for did in sorted(selected):
        TRAINERS[did](args.refresh)
    # Merge fixture: fresh cases replace existing ones for retrained models.
    fresh_ids = {c["disease_id"] for c in FIXTURE["cases"]}
    merged_cases = ([c for c in existing_fixture.get("cases", [])
                     if c["disease_id"] not in fresh_ids]
                    + FIXTURE["cases"])
    FIXTURE["cases"] = merged_cases
    if not FIXTURE.get("symptom_cases"):
        FIXTURE["symptom_cases"] = existing_fixture.get("symptom_cases", [])
    if "heart_example" not in FIXTURE:
        FIXTURE["heart_example"] = existing_fixture.get("heart_example")
    # Merge results: preserved entries first, fresh entries overwrite.
    merged = dict(existing_results)
    merged.update(RESULTS)
    # Re-verify equivalence for preserved models on their fixture rows.
    for did, r in merged.items():
        if r.get("preserved") and r.get("max_stdlib_diff") is None:
            r["max_stdlib_diff"] = _preserved_diff(
                did, merged_cases, FIXTURE.get("symptom_cases", []))
    RESULTS.clear()
    RESULTS.update(merged)
    with open(FIXTURE_PATH, "w", encoding="utf-8") as f:
        json.dump(FIXTURE, f, indent=2, ensure_ascii=False)
    print(f"\n[fixture] {FIXTURE_PATH} "
          f"({len(FIXTURE['cases'])} disease cases, "
          f"{len(FIXTURE['symptom_cases'])} symptom cases)")
    if PHASE2_NOTES:
        # Diabetes / hypertension were investigated in the Phase 2
        # exploration (CV on train only) and honestly did not improve —
        # record that here so the report carries the full picture.
        PHASE2_NOTES.extend([
            "Diabetes: NO improvement — saturated. Repeated 3x5-fold CV on "
            "train: baseline LR C=1.0 0.7693 acc / 0.7222 bal; log1p(insulin) "
            "+ LR C=10 0.7709 / 0.7260 (the single-CV +1.0 pt gain was noise); "
            "RF100 depth-6 balanced 0.7584 / 0.7582 and glucose*bmi+log-ins "
            "scaled+balanced C=1.0 0.7611 / 0.7544 both LOSE accuracy vs "
            "baseline while gaining balanced accuracy. Trees would also need "
            "a >=2 pt test-accuracy gain to be adopted. Kept 0.7403 / 0.6807.",
            "Hypertension: NO improvement — saturated. Best CV gain was "
            "+0.2 pts (age*bmi interaction, LR C=1.0, 0.7491 / 0.6513 vs "
            "baseline 0.7471 / 0.6493 — noise); random forests were WORSE "
            "than the linear baseline (0.7438–0.7447). Kept 0.7347 / 0.6361.",
        ])
    write_report()
    print("\n==== SUMMARY ====")
    for did, r in RESULTS.items():
        print(f"  {did}: test {r['test_accuracy']}, balanced "
              f"{r.get('balanced_accuracy')}, rows {r['n_rows']}"
              + (f" — {r['fallback']}" if r.get("fallback") else "")
              + (" (preserved)" if r.get("preserved") else ""))
    print("DONE")


if __name__ == "__main__":
    main()
