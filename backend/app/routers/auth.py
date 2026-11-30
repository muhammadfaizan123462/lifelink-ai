"""Auth router: register / login / me / public-safe user profile.

Paths follow CONTRACT.md exactly (mounted by app.main under /api).
Passwords are bcrypt-hashed, never returned. Register validates the role
against the six roles in the contract. GET /api/users/{id} exposes
name/role/city/verified ONLY — never phone or email.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    get_current_user,
    get_password_hash,
    verify_password,
)
from app.database import get_db
from app.models import User, UserProfile
from app.schemas import (
    ROLES,
    LoginRequest,
    PublicUserOut,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(tags=["auth"])


def _verified_of(db: Session, user: User) -> bool:
    if user.is_verified:
        return True
    profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    return bool(profile and profile.is_verified)


def _user_out(db: Session, user: User) -> UserOut:
    return UserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        city=user.city,
        phone=user.phone,
        is_admin=bool(user.is_admin),
        is_verified=_verified_of(db, user),
        created_at=user.created_at,
    )


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if payload.role not in ROLES:
        raise HTTPException(status_code=422, detail=f"Invalid role: {payload.role}")
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists")
    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=get_password_hash(payload.password),
        role=payload.role,
        city=payload.city,
        phone=payload.phone,
        is_admin=(payload.role == "admin"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": str(user.id)})
    return TokenResponse(access_token=token, user=_user_out(db, user))


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )
    if user.is_suspended:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account suspended")
    token = create_access_token({"sub": str(user.id)})
    return TokenResponse(access_token=token, user=_user_out(db, user))


@router.get("/auth/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _user_out(db, current_user)


@router.get("/users/{user_id}", response_model=PublicUserOut)
def public_profile(user_id: int, db: Session = Depends(get_db)):
    """Public-safe profile: name, role, city, verified — never phone/email."""
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return PublicUserOut(
        id=user.id,
        name=user.name,
        role=user.role,
        city=user.city,
        verified=_verified_of(db, user),
    )
