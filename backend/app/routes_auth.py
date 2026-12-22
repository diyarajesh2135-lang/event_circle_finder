from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import auth, models, schemas, services

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=schemas.AuthOut, status_code=201)
def register(payload: schemas.RegisterIn, request: Request, db: Session = Depends(auth.get_db)):
    user = models.User(
        name=payload.name,
        email=payload.email.lower(),
        interest=payload.interest,
        profession=payload.profession,
        password_hash=auth.hash_password(payload.password),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    services.log_activity(db, "POSTGRES", f"New member onboarded: {user.name}")
    token = auth.create_session(db, user, request.app.state.settings.session_days)
    db.commit()
    return schemas.AuthOut(token=token, user=user)


@router.post("/login", response_model=schemas.AuthOut)
def login(payload: schemas.LoginIn, request: Request, db: Session = Depends(auth.get_db)):
    user = db.scalar(select(models.User).where(models.User.email == payload.email.lower()))
    # Same error for unknown email / wrong password (no account enumeration).
    if not user or not auth.verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    token = auth.create_session(db, user, request.app.state.settings.session_days)
    db.commit()
    return schemas.AuthOut(token=token, user=user)


@router.post("/logout", status_code=204)
def logout(request: Request, db: Session = Depends(auth.get_db)):
    auth.revoke_session(request, db)


@router.get("/me", response_model=schemas.UserOut)
def me(user: models.User = Depends(auth.current_user)):
    return user
