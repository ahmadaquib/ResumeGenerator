import os
from datetime import datetime, timedelta, timezone
from typing import Optional, Union, Any

from jose import jwt, JWTError
from fastapi import Depends, HTTPException, status, Header
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import User

import bcrypt

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False

# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change-me-access")
JWT_REFRESH_SECRET_KEY = os.getenv("JWT_REFRESH_SECRET_KEY", "change-me-refresh")
JWT_RESET_SECRET_KEY = os.getenv("JWT_RESET_SECRET_KEY", "change-me-reset")
ALGORITHM = "HS256"

ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_MINUTES = int(os.getenv("REFRESH_TOKEN_EXPIRE_MINUTES", "1440"))
RESET_TOKEN_EXPIRE_MINUTES = int(os.getenv("RESET_TOKEN_EXPIRE_MINUTES", "10"))

_SECRETS = {
    "access": JWT_SECRET_KEY,
    "refresh": JWT_REFRESH_SECRET_KEY,
    "password_reset": JWT_RESET_SECRET_KEY,
}
_EXPIRIES = {
    "access": ACCESS_TOKEN_EXPIRE_MINUTES,
    "refresh": REFRESH_TOKEN_EXPIRE_MINUTES,
    "password_reset": RESET_TOKEN_EXPIRE_MINUTES,
}

def create_jwt_token(
    subject: Union[str, Any],
    expires_delta: Optional[timedelta] = None,
    token_type: str = "access",
) -> str:
    expire = datetime.now(timezone.utc).replace(tzinfo=None) + (expires_delta or timedelta(minutes=_EXPIRIES[token_type]))
    payload = {"exp": expire, "sub": str(subject), "type": token_type}
    return jwt.encode(payload, _SECRETS[token_type], algorithm=ALGORITHM)

def decode_token(token: str, token_type: str = "access") -> dict:
    payload = jwt.decode(token, _SECRETS[token_type], algorithms=[ALGORITHM])
    if payload.get("type") != token_type:
        raise JWTError("Token type mismatch")
    return payload

# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Dependency: extracts user from an access-token Bearer header."""
    bad_creds = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        email: str = decode_token(token, "access").get("sub")
        if email is None:
            raise bad_creds
    except JWTError:
        raise bad_creds

    user = db.query(User).filter(User.email_id == email).first()
    if user is None:
        raise bad_creds
    return user

def get_reset_user(
    authorization: str = Header(..., description="Bearer <reset_token>"),
    db: Session = Depends(get_db),
) -> User:
    """
    Dependency for the reset-password endpoint.
    Reads the short-lived password_reset JWT from the Authorization header.
    """
    bad = HTTPException(status_code=400, detail="Invalid or expired password reset token")
    token = authorization
    if token.lower().startswith("bearer "):
        token = token[7:]
    try:
        user_id = int(decode_token(token, "password_reset").get("sub"))
    except (JWTError, ValueError, TypeError):
        raise bad

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise bad
    return user
