from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status
from app.interfaces.api.schemas import account as schemas
from app.infrastructure.db import user as users_model
from app.infrastructure import security


def _ensure_email_present(user: schemas.UserCreate) -> None:
    if not getattr(user, "email", None):
        raise HTTPException(status_code=400, detail="Email is required")

def create_user(db: Session, user: schemas.UserCreate) -> users_model.User:
    """Create a new user in DB. Validates input and raises HTTPException on failure.

    Returns the created `users_model.User` instance.
    """
    _ensure_email_present(user)

    existing = db.query(users_model.User).filter(users_model.User.username == user.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already registered")

    hashed_password = security.get_password_hash(user.password)
    db_user = users_model.User(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password,
    )
    db.add(db_user)
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        # Could be unique constraint on email or username
        raise HTTPException(status_code=400, detail="Integrity error while creating user")
    db.refresh(db_user)
    return db_user

def authenticate_user(db: Session, username: str, password: str) -> Optional[users_model.User]:
    """Authenticate user credentials. Returns User on success, None on failure."""
    user = db.query(users_model.User).filter(users_model.User.username == username).first()
    if not user:
        return None
    if not security.verify_password(password, user.hashed_password):
        return None
    return user
