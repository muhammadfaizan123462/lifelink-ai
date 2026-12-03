"""Marketplace (base): donated medical items and handover requests.

Flow: donor lists an item (available) -> someone requests it (pending) ->
donor accepts (item reserved) or declines -> donor completes the handover
(item donated, handover_status + handover_at recorded).
"""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import MarketplaceItem, MarketplaceRequest, User
from app.schemas import (
    MarketplaceItemCreate,
    MarketplaceItemOut,
    MarketplaceRequestCreate,
    MarketplaceRequestOut,
)

router = APIRouter(prefix="/marketplace", tags=["marketplace"])


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _item_out(db: Session, item: MarketplaceItem) -> MarketplaceItemOut:
    donor = db.query(User).filter(User.id == item.donor_id).first() if item.donor_id else None
    return MarketplaceItemOut(
        id=item.id,
        donor_id=item.donor_id,
        donor_name=donor.name if donor else None,
        title=item.title,
        category=item.category,
        description=item.description,
        condition=item.condition,
        city=item.city,
        lat=item.lat,
        lng=item.lng,
        status=item.status,
        image_url=item.image_url,
        expires_at=item.expires_at,
        created_at=item.created_at,
    )


def _request_out(db: Session, req: MarketplaceRequest) -> MarketplaceRequestOut:
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == req.item_id).first()
    requester = db.query(User).filter(User.id == req.requester_id).first() if req.requester_id else None
    return MarketplaceRequestOut(
        id=req.id,
        item_id=req.item_id,
        item_title=item.title if item else None,
        requester_id=req.requester_id,
        requester_name=requester.name if requester else None,
        donor_id=item.donor_id if item else None,
        message=req.message,
        status=req.status,
        handover_status=req.handover_status,
        handover_at=req.handover_at,
        created_at=req.created_at,
    )


def _item_or_404(db: Session, item_id: int) -> MarketplaceItem:
    item = db.query(MarketplaceItem).filter(MarketplaceItem.id == item_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


@router.get("/items", response_model=list[MarketplaceItemOut])
def list_items(
    category: str | None = None,
    city: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(MarketplaceItem)
    if category:
        query = query.filter(MarketplaceItem.category.ilike(f"%{category}%"))
    if city:
        query = query.filter(MarketplaceItem.city.ilike(f"%{city}%"))
    if status:
        query = query.filter(MarketplaceItem.status == status)
    # Phase 2 safeguard — listing expiry: an "available" item whose
    # expires_at has passed is expired (lazy sweep, no background worker).
    # Stored datetimes are naive UTC wall-clock — compare naive.
    now = _now().replace(tzinfo=None)
    stale = query.filter(
        MarketplaceItem.status == "available",
        MarketplaceItem.expires_at.is_not(None),
        MarketplaceItem.expires_at < now,
    ).all()
    for item in stale:
        item.status = "expired"
    if stale:
        db.commit()
    return [_item_out(db, i) for i in query.order_by(MarketplaceItem.created_at.desc()).all()]


@router.post("/items", response_model=MarketplaceItemOut, status_code=201)
def create_item(
    payload: MarketplaceItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Phase 2 safeguard — medicines and prescription items are never
    # allowed on the marketplace (free / donation-based equipment only).
    blocked = {"medicine", "medicines", "prescription", "drug", "drugs"}
    if (payload.category or "").strip().lower() in blocked:
        raise HTTPException(
            status_code=400,
            detail="Medicines and prescription items cannot be listed",
        )
    item = MarketplaceItem(
        donor_id=current_user.id,
        title=payload.title,
        category=payload.category,
        description=payload.description,
        condition=payload.condition,
        city=payload.city,
        lat=payload.lat,
        lng=payload.lng,
        status="available",
        image_url=payload.image_url,
        # Listings expire 30 days after creation (see the list sweep).
        expires_at=_now() + timedelta(days=30),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _item_out(db, item)


@router.post("/items/{item_id}/mark-given", response_model=MarketplaceItemOut)
def mark_item_given(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Phase 2 safeguard — the donor marks an item as given away directly
    (handed to someone outside a marketplace request), so it stops showing
    as available instead of lingering forever."""
    item = _item_or_404(db, item_id)
    if item.donor_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Only the item's donor can do this")
    if item.status not in ("available", "reserved"):
        raise HTTPException(status_code=400, detail=f"Item is {item.status}")
    item.status = "donated"
    db.commit()
    db.refresh(item)
    return _item_out(db, item)


@router.get("/items/{item_id}", response_model=MarketplaceItemOut)
def get_item(item_id: int, db: Session = Depends(get_db)):
    return _item_out(db, _item_or_404(db, item_id))


@router.post("/items/{item_id}/request", response_model=MarketplaceRequestOut, status_code=201)
def request_item(
    item_id: int,
    payload: MarketplaceRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _item_or_404(db, item_id)
    if item.donor_id == current_user.id:
        raise HTTPException(status_code=400, detail="You cannot request your own item")
    if item.status != "available":
        raise HTTPException(status_code=400, detail=f"Item is {item.status}, not available")
    existing = (
        db.query(MarketplaceRequest)
        .filter(
            MarketplaceRequest.item_id == item_id,
            MarketplaceRequest.requester_id == current_user.id,
            MarketplaceRequest.status.in_(["pending", "accepted"]),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="You already have an open request for this item")
    req = MarketplaceRequest(
        item_id=item_id,
        requester_id=current_user.id,
        message=payload.message,
        status="pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return _request_out(db, req)


def _request_or_404(db: Session, request_id: int) -> MarketplaceRequest:
    req = db.query(MarketplaceRequest).filter(MarketplaceRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="Request not found")
    return req


def _require_donor(db: Session, req: MarketplaceRequest, user: User) -> MarketplaceItem:
    item = _item_or_404(db, req.item_id)
    if item.donor_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Only the item's donor can do this")
    return item


@router.post("/requests/{request_id}/accept", response_model=MarketplaceRequestOut)
def accept_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _request_or_404(db, request_id)
    item = _require_donor(db, req, current_user)
    if req.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request is {req.status}")
    req.status = "accepted"
    item.status = "reserved"
    db.commit()
    db.refresh(req)
    return _request_out(db, req)


@router.post("/requests/{request_id}/decline", response_model=MarketplaceRequestOut)
def decline_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _request_or_404(db, request_id)
    _require_donor(db, req, current_user)
    if req.status != "pending":
        raise HTTPException(status_code=400, detail=f"Request is {req.status}")
    req.status = "declined"
    db.commit()
    db.refresh(req)
    return _request_out(db, req)


@router.post("/requests/{request_id}/complete", response_model=MarketplaceRequestOut)
def complete_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _request_or_404(db, request_id)
    item = _require_donor(db, req, current_user)
    if req.status != "accepted":
        raise HTTPException(status_code=400, detail="Only an accepted request can be completed")
    req.status = "completed"
    req.handover_status = "completed"
    req.handover_at = _now()
    item.status = "donated"
    db.commit()
    db.refresh(req)
    return _request_out(db, req)


@router.get("/my-requests", response_model=list[MarketplaceRequestOut])
def my_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Requests I made, plus requests on items I donated."""
    mine = (
        db.query(MarketplaceRequest)
        .filter(MarketplaceRequest.requester_id == current_user.id)
        .all()
    )
    my_item_ids = [
        i.id
        for i in db.query(MarketplaceItem)
        .filter(MarketplaceItem.donor_id == current_user.id)
        .all()
    ]
    incoming = []
    if my_item_ids:
        incoming = (
            db.query(MarketplaceRequest)
            .filter(MarketplaceRequest.item_id.in_(my_item_ids))
            .all()
        )
    seen = {r.id for r in mine}
    rows = list(mine) + [r for r in incoming if r.id not in seen]
    rows.sort(key=lambda r: r.created_at or datetime.min, reverse=True)
    return [_request_out(db, r) for r in rows]
