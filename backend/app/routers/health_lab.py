"""Health Lab (base): the 25 questionnaire/rule-based screeners.

Screeners are NOT ML models and make NO accuracy claims. Every result
carries the disclaimer "Preliminary result only — not a diagnosis".
Scoring comes from app.screeners.score_screener.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import HealthScreening, User
from app.schemas import (
    HealthScreeningOut,
    ScreenRequest,
    ScreenResultOut,
    ScreenerOut,
)
from app.screeners import DISCLAIMER, SCREENERS, SCREENERS_BY_ID, score_screener

router = APIRouter(prefix="/health-lab", tags=["health-lab"])


def _screener_out(s: dict) -> ScreenerOut:
    questions = s.get("questions", [])
    return ScreenerOut(
        id=s["id"],
        name=s["name"],
        description=s.get("description", ""),
        questions_count=len(questions),
        questions=questions,
        disclaimer=DISCLAIMER,
    )


@router.get("/screeners", response_model=list[ScreenerOut])
def list_screeners():
    return [_screener_out(s) for s in SCREENERS]


@router.get("/screeners/{screener_id}", response_model=ScreenerOut)
def get_screener(screener_id: str):
    screener = SCREENERS_BY_ID.get(screener_id)
    if screener is None:
        raise HTTPException(status_code=404, detail="Screener not found")
    return _screener_out(screener)


@router.post("/screen/{screener_id}", response_model=ScreenResultOut, status_code=201)
def run_screen(
    screener_id: str,
    payload: ScreenRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if screener_id not in SCREENERS_BY_ID:
        raise HTTPException(status_code=404, detail="Screener not found")
    if not isinstance(payload.answers, dict) or not payload.answers:
        raise HTTPException(status_code=422, detail="answers must be a non-empty object")
    try:
        result = score_screener(screener_id, payload.answers)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    row = HealthScreening(
        user_id=current_user.id,
        screener_id=screener_id,
        answers=payload.answers,
        result_band=result["band"],
        result_text=result["result_text"],
        doctor_review_requested=False,
        doctor_review_status="not_requested",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ScreenResultOut(
        screening_id=row.id,
        screener_id=screener_id,
        band=result["band"],
        result_text=result["result_text"],
        recommendations=result["recommendations"],
        disclaimer=result.get("disclaimer", DISCLAIMER),
        doctor_review_available=True,
        doctor_review_requested=False,
    )


@router.post("/screenings/{screening_id}/request-review", response_model=HealthScreeningOut)
def request_review(
    screening_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(HealthScreening).filter(HealthScreening.id == screening_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Screening not found")
    if row.user_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="This screening is not yours")
    row.doctor_review_requested = True
    row.doctor_review_status = "requested"
    db.commit()
    db.refresh(row)
    return row


@router.get("/my-screenings", response_model=list[HealthScreeningOut])
def my_screenings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(HealthScreening)
        .filter(HealthScreening.user_id == current_user.id)
        .order_by(HealthScreening.created_at.desc())
        .all()
    )
    return rows
