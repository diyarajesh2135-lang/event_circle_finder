import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from . import models

_N, _R, _P = 2**14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return f"scrypt${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        _, n, r, p, salt, digest = stored.split("$")
        got = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p))
        return hmac.compare_digest(got, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: DbSession, user: models.User, days: int) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        models.Session(
            user_id=user.id,
            token_hash=_hash_token(token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=days),
        )
    )
    return token


def _bearer(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    return token.strip() if scheme.lower() == "bearer" and token.strip() else None


def _user_for(request: Request, db: DbSession) -> models.User | None:
    token = _bearer(request)
    if not token:
        return None
    sess = db.scalar(select(models.Session).where(models.Session.token_hash == _hash_token(token)))
    if not sess:
        return None
    expires = sess.expires_at if sess.expires_at.tzinfo else sess.expires_at.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        db.delete(sess)
        db.commit()
        return None
    return db.get(models.User, sess.user_id)


def get_db(request: Request):
    db = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def optional_user(request: Request, db: DbSession = Depends(get_db)) -> models.User | None:
    return _user_for(request, db)


def current_user(request: Request, db: DbSession = Depends(get_db)) -> models.User:
    user = _user_for(request, db)
    if not user:
        raise HTTPException(401, "Please sign in", headers={"WWW-Authenticate": "Bearer"})
    return user


def revoke_session(request: Request, db: DbSession) -> None:
    token = _bearer(request)
    if token:
        sess = db.scalar(select(models.Session).where(models.Session.token_hash == _hash_token(token)))
        if sess:
            db.delete(sess)
            db.commit()
