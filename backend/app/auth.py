import secrets

import bcrypt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuthToken, User


def hash_password(password: str) -> str:
    """Turn a password into a one-way scrambled string. We never store the real password."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    """Scramble the typed password the same way and compare with the stored hash."""
    if not password_hash:
        return False
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(db: Session, user: User) -> str:
    """Make a long random secret, save it, and return it. It works for both web and MCP."""
    token = secrets.token_urlsafe(32)
    db.add(AuthToken(token=token, user_id=user.id))
    db.commit()
    return token


def user_from_token(db: Session, token: str) -> User | None:
    """Find the user who owns this token, or None if the token is unknown."""
    row = db.get(AuthToken, token)
    return row.user if row else None


# Reads the "Authorization: Bearer <token>" header from the request.
bearer = HTTPBearer(auto_error=False)


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency: add `user: User = Depends(current_user)` to a route to require login."""
    user = user_from_token(db, creds.credentials) if creds else None
    if user is None:
        raise HTTPException(status_code=401, detail="Missing or invalid bearer token")
    return user
