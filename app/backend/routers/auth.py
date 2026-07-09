import os
import random
import smtplib
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import time
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import User, PasswordReset
from app.database.schemas import (
    UserRegister, UserOut, Token, UserUpdate,
    RefreshTokenRequest,
    PasswordResetRequest, VerifyOTPRequest, VerifyOTPResponse, PasswordResetSubmit,
)
from app.backend.security import (
    hash_password, verify_password, create_jwt_token, decode_token,
    get_current_user, get_reset_user,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# ── SMTP helpers ─────────────────────────────────────────────────────────────
MAIL_HOST = os.getenv("MAIL_HOST", "smtp.gmail.com")
MAIL_PORT = int(os.getenv("MAIL_PORT", "465"))
MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
MAIL_FROM_ADDRESS = os.getenv("MAIL_FROM_ADDRESS", "")
MAIL_FROM_NAME = os.getenv("MAIL_FROM_NAME", "Resume Builder Support")

def _send_otp_email(email_to: str, otp: str):
    if not MAIL_USERNAME or not MAIL_PASSWORD:
        print(f"[DEV] SMTP not configured. OTP for {email_to}: {otp}")
        return

    msg = MIMEMultipart()
    msg["From"] = f"{MAIL_FROM_NAME} <{MAIL_FROM_ADDRESS}>"
    msg["To"] = email_to
    msg["Subject"] = "Your Resume Builder Password Reset Code"
    msg.attach(MIMEText(
        f"<h2>Password Reset</h2>"
        f"<p>Use this 6-digit code within 10 minutes:</p>"
        f'<h1 style="color:#4A90E2;letter-spacing:2px">{otp}</h1>'
        f"<p>If you didn't request this, ignore this email.</p>",
        "html",
    ))
    try:
        if MAIL_PORT == 465:
            srv = smtplib.SMTP_SSL(MAIL_HOST, MAIL_PORT)
        else:
            srv = smtplib.SMTP(MAIL_HOST, MAIL_PORT)
            srv.starttls()
        srv.login(MAIL_USERNAME, MAIL_PASSWORD)
        srv.sendmail(MAIL_FROM_ADDRESS, email_to, msg.as_string())
        srv.close()
    except Exception as exc:
        print(f"SMTP error → {email_to}: {exc}")

# Simple in-memory rate limiter for auth routes (1 sec cooldown to prevent brute force/spam)
_last_request_times = {}

def rate_limit(request: Request):
    if os.getenv("TESTING") == "true":
        return
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    if ip in _last_request_times:
        elapsed = now - _last_request_times[ip]
        if elapsed < 1.0:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please wait a second before trying again."
            )
    # Prune list if it grows too large
    if len(_last_request_times) > 10000:
        _last_request_times.clear()
    _last_request_times[ip] = now

# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/register", response_model=UserOut, status_code=201)
def register(body: UserRegister, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email_id == body.email_id).first():
        raise HTTPException(400, "A user with this email already exists.")
    user = User(
        full_name=body.full_name,
        email_id=body.email_id,
        password=hash_password(body.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@router.post("/login", response_model=Token, dependencies=[Depends(rate_limit)])
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email_id == form.username).first()
    if not user or not verify_password(form.password, user.password):
        raise HTTPException(401, "Incorrect email or password",
                            headers={"WWW-Authenticate": "Bearer"})
    return {
        "access_token": create_jwt_token(user.email_id, token_type="access"),
        "refresh_token": create_jwt_token(user.email_id, token_type="refresh"),
        "token_type": "bearer",
    }

@router.post("/refresh", response_model=Token, dependencies=[Depends(rate_limit)])
def refresh(body: RefreshTokenRequest, db: Session = Depends(get_db)):
    try:
        email = decode_token(body.refresh_token, "refresh").get("sub")
    except Exception:
        raise HTTPException(401, "Invalid or expired refresh token")
    user = db.query(User).filter(User.email_id == email).first()
    if not user:
        raise HTTPException(401, "User not found")
    return {
        "access_token": create_jwt_token(user.email_id, token_type="access"),
        "refresh_token": create_jwt_token(user.email_id, token_type="refresh"),
        "token_type": "bearer",
    }

@router.put("/profile", response_model=UserOut)
def update_profile(
    body: UserUpdate,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.email_id != me.email_id:
        if db.query(User).filter(User.email_id == body.email_id).first():
            raise HTTPException(400, "Email already in use by another user.")
        me.email_id = body.email_id
    me.full_name = body.full_name
    if body.password:
        me.password = hash_password(body.password)
    db.commit()
    db.refresh(me)
    return me

@router.post("/forgot-password", dependencies=[Depends(rate_limit)])
def forgot_password(body: PasswordResetRequest, bg: BackgroundTasks, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email_id == body.email_id).first()
    if not user:
        return {"message": "If the email exists, a reset code has been sent."}

    otp = f"{random.randint(100000, 999999)}"
    db.query(PasswordReset).filter(PasswordReset.user_id == user.id).delete()
    db.add(PasswordReset(
        user_id=user.id,
        otp_hash=hash_password(otp),
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=10),
    ))
    db.commit()
    bg.add_task(_send_otp_email, user.email_id, otp)
    return {"message": "If the email exists, a reset code has been sent."}

@router.post("/verify-otp", response_model=VerifyOTPResponse)
def verify_otp(body: VerifyOTPRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email_id == body.email_id).first()
    if not user:
        raise HTTPException(400, "Invalid code or email.")
    entry = db.query(PasswordReset).filter(PasswordReset.user_id == user.id).first()
    if not entry:
        raise HTTPException(400, "Invalid code or email.")
    if entry.expires_at < datetime.now(timezone.utc).replace(tzinfo=None):
        db.delete(entry)
        db.commit()
        raise HTTPException(400, "Code expired.")
    if not verify_password(body.otp, entry.otp_hash):
        raise HTTPException(400, "Invalid code or email.")

    db.delete(entry)
    db.commit()
    return {"reset_token": create_jwt_token(user.id, token_type="password_reset")}

@router.post("/reset-password")
def reset_password(
    body: PasswordResetSubmit,
    user: User = Depends(get_reset_user),
    db: Session = Depends(get_db),
):
    user.password = hash_password(body.new_password)
    db.commit()
    return {"message": "Password reset successfully."}
