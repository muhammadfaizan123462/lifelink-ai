"""Disease prediction (ML) endpoints — Phases 1+2.

Serves the 7 trained ML disease models plus the symptom -> disease
model, all as pure-stdlib math on the exported JSON coefficients
(backend/app/ml_models/, written by ml/train_models.py). No sklearn,
no numpy at runtime.

The 25 Health Lab screeners keep their questionnaire screeners in
/app/screeners.py. The 7 diseases with a trained model are predicted
HERE; the other 18 are listed as rule_based and link to their existing
screener — POSTing a prediction for one returns 400 pointing at it.
Rule-based results are never presented as ML.

Every response carries the disclaimer
"Preliminary result only — not a diagnosis", and every ML result shows
its MEASURED test accuracy (from the model JSON, never invented).

Endpoints are public (no auth): prediction is a stateless computation
and no personal data is stored. The questionnaire screeners under
/api/health-lab still require auth and store a HealthScreening row.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.ml_predict import (
    DISCLAIMER,
    InputError,
    available_model_ids,
    load_model,
    load_symptom_model,
    predict_disease,
    predict_symptoms,
)
from app.schemas import (
    DiseaseModelOut,
    DiseasePredictOut,
    DiseasePredictRequest,
    SymptomPredictOut,
    SymptomPredictRequest,
    TopFeatureOut,
)
from app.screeners import SCREENERS

router = APIRouter(prefix="/disease-predict", tags=["disease-predict"])

_ML_IDS = set(available_model_ids())


def _risk_band(probability: float) -> str:
    if probability < 0.34:
        return "low"
    if probability < 0.67:
        return "moderate"
    return "high"


def _model_entry(disease_id: str) -> dict:
    """One models-list entry for a trained ML disease."""
    model = load_model(disease_id)
    return {
        "disease_id": disease_id,
        "name": model["disease_name"],
        "description": model["description"],
        "type": "ml",
        "test_accuracy": model["metrics"]["test_accuracy"],
        "balanced_accuracy": model["metrics"].get("balanced_accuracy"),
        "dataset_source": model["dataset"]["source_url"],
        "features": model["features"],
        "screener_id": None,
        "notes": model.get("provenance"),
    }


@router.get("/models", response_model=list[DiseaseModelOut])
def list_models():
    """Every disease: the 7 ML models, the 18 rule-based screeners, and
    the symptom checker. ML entries carry their form definition
    (features) and measured test accuracy; rule-based entries carry
    screener_id linking to the existing questionnaire screener."""
    out = []
    for screener in SCREENERS:
        sid = screener["id"]
        if sid in _ML_IDS:
            out.append(_model_entry(sid))
        else:
            out.append({
                "disease_id": sid,
                "name": screener["name"],
                "description": screener["description"],
                "type": "rule_based",
                "test_accuracy": None,
                "balanced_accuracy": None,
                "dataset_source": None,
                "features": None,
                "screener_id": sid,
                "notes": "Questionnaire-based screener, not a machine-learning model.",
            })
    symptom_model = load_symptom_model()
    out.append({
        "disease_id": "symptoms",
        "name": symptom_model["disease_name"],
        "description": symptom_model["description"],
        "type": "symptom_model",
        "test_accuracy": symptom_model["metrics"]["test_accuracy"],
        "balanced_accuracy": symptom_model["metrics"].get("balanced_accuracy"),
        "dataset_source": symptom_model["dataset"]["source_url"],
        "features": None,
        "screener_id": None,
        "symptoms": symptom_model["symptoms"],
        "notes": symptom_model.get("provenance"),
    })
    return out


# NOTE: /symptoms must be defined BEFORE /{disease_id}, or FastAPI
# would match "symptoms" as a disease id.
@router.post("/symptoms", response_model=SymptomPredictOut)
def predict_from_symptoms(payload: SymptomPredictRequest):
    model = load_symptom_model()
    if not isinstance(payload.symptoms, list) or not payload.symptoms:
        raise HTTPException(
            status_code=422, detail="symptoms must be a non-empty list of symptom names"
        )
    given = [s for s in payload.symptoms if isinstance(s, str)]
    known = set(model["symptoms"])
    unknown = sorted({s for s in given if s not in known})
    used = [s for s in given if s in known]
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"unknown symptom(s): {', '.join(unknown)}",
        )
    if not used:
        raise HTTPException(
            status_code=422, detail="at least one known symptom is required"
        )
    ranked = predict_symptoms(model, used)[:5]
    return SymptomPredictOut(
        symptoms_used=used,
        ranked=[
            {"disease": r["disease"], "probability": round(r["probability"], 4)}
            for r in ranked
        ],
        test_accuracy=model["metrics"]["test_accuracy"],
        balanced_accuracy=model["metrics"].get("balanced_accuracy"),
        dataset_source=model["dataset"]["source_url"],
        model_type=model["model_type"],
        disclaimer=DISCLAIMER,
        data_note=(
            "The training data had only 304 unique rows out of 4920 "
            "(heavily duplicated/synthetic templates), so treat this ranking "
            "as a rough guide, not a diagnosis."
        ),
    )


@router.post("/{disease_id}", response_model=DiseasePredictOut)
def predict_disease_endpoint(disease_id: str, payload: DiseasePredictRequest):
    if disease_id == "symptoms":
        raise HTTPException(
            status_code=400,
            detail="Use POST /api/disease-predict/symptoms for the symptom checker",
        )
    screener_ids = {s["id"] for s in SCREENERS}
    if disease_id not in screener_ids and disease_id not in _ML_IDS:
        raise HTTPException(status_code=404, detail="Disease not found")
    if disease_id not in _ML_IDS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"{disease_id} has no ML model — it is a questionnaire-based "
                f"screener. Use POST /api/health-lab/screen/{disease_id} "
                f"instead (see GET /api/health-lab/screeners/{disease_id})."
            ),
        )
    model = load_model(disease_id)
    if not isinstance(payload.inputs, dict) or not payload.inputs:
        raise HTTPException(
            status_code=422, detail="inputs must be a non-empty object keyed by feature name"
        )
    try:
        result = predict_disease(model, payload.inputs)
    except InputError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    features_by_key = {f["key"]: f for f in model["features"]}
    # Derived features (Phase 2, e.g. AST/ALT ratio) also appear in
    # contributions, so their labels must resolve here too.
    for d in model.get("derived_features", []) or []:
        features_by_key[d["key"]] = d
    top = sorted(
        result["contributions"].items(), key=lambda kv: abs(kv[1]), reverse=True
    )[:3]
    return DiseasePredictOut(
        disease_id=disease_id,
        name=model["disease_name"],
        probability=round(result["probability"], 6),
        predicted_class=result["predicted_class"],
        risk_band=_risk_band(result["probability"]),
        top_features=[
            TopFeatureOut(
                key=key,
                label=features_by_key[key]["label"],
                value=round(result["encoded"][key], 4),
                contribution=round(contrib, 4),
            )
            for key, contrib in top
        ],
        test_accuracy=model["metrics"]["test_accuracy"],
        balanced_accuracy=model["metrics"].get("balanced_accuracy"),
        dataset_source=model["dataset"]["source_url"],
        disclaimer=DISCLAIMER,
    )


# Re-exported for tests / introspection.
__all__ = ["router", "BaseModel"]
