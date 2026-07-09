"""
Resume Builder API — integration test suite.

Runs against an in-memory SQLite database so no external services are required.
Execute with:  uv run pytest
"""
import os
os.environ["TESTING"] = "true"
import sys
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.backend.main import app
from app.database.database import Base, get_db
from app.database.models import User, Resume, PasswordReset, UploadedResume
from app.backend.security import hash_password, create_jwt_token

# ── In-memory test DB ────────────────────────────────────────────────────────
_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
_Session = sessionmaker(autocommit=False, autoflush=False, bind=_engine)


def _override_get_db():
    db = _Session()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def _fresh_tables():
    Base.metadata.create_all(bind=_engine)
    yield
    Base.metadata.drop_all(bind=_engine)


# ── Helpers ──────────────────────────────────────────────────────────────────
def _register_and_login(email="test@example.com", password="securepass123"):
    client.post("/api/auth/register", json={
        "full_name": "Test User",
        "email_id": email,
        "password": password,
    })
    resp = client.post("/api/auth/login", data={
        "username": email, "password": password,
    })
    return resp.json()["access_token"]


# ── Tests ────────────────────────────────────────────────────────────────────

def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


def test_register_and_login():
    r = client.post("/api/auth/register", json={
        "full_name": "Test User",
        "email_id": "test@example.com",
        "password": "securepassword123",
    })
    assert r.status_code == 201
    assert r.json()["email_id"] == "test@example.com"
    assert "password" not in r.json()

    r = client.post("/api/auth/login", data={
        "username": "test@example.com",
        "password": "securepassword123",
    })
    assert r.status_code == 200
    assert "access_token" in r.json()
    assert r.json()["token_type"] == "bearer"


def test_register_duplicate_email():
    payload = {"full_name": "A", "email_id": "dup@example.com", "password": "password123"}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    r = client.post("/api/auth/register", json=payload)
    assert r.status_code == 400
    assert "already exists" in r.json()["detail"]


def test_forgot_password_flow():
    client.post("/api/auth/register", json={
        "full_name": "Reset User",
        "email_id": "reset@example.com",
        "password": "oldpassword123",
    })

    r = client.post("/api/auth/forgot-password", json={"email_id": "reset@example.com"})
    assert r.status_code == 200

    # Inject a known OTP hash into the DB so we can verify it
    db = next(_override_get_db())
    user = db.query(User).filter(User.email_id == "reset@example.com").first()
    entry = db.query(PasswordReset).filter(PasswordReset.user_id == user.id).first()
    entry.otp_hash = hash_password("123456")
    db.commit()

    r = client.post("/api/auth/verify-otp", json={
        "email_id": "reset@example.com", "otp": "123456",
    })
    assert r.status_code == 200
    reset_token = r.json()["reset_token"]

    r = client.post("/api/auth/reset-password",
                     json={"new_password": "newpass123"},
                     headers={"Authorization": f"Bearer {reset_token}"})
    assert r.status_code == 200

    r = client.post("/api/auth/login", data={
        "username": "reset@example.com", "password": "newpass123",
    })
    assert r.status_code == 200


def test_resume_crud_and_nested_sync():
    token = _register_and_login("owner@example.com", "ownerpass123")
    h = {"Authorization": f"Bearer {token}"}

    # Create
    payload = {
        "full_name": "John Doe", "email_id": "j@example.com",
        "resume_title": "CV", "mobile_no": "123", "dob": "1995",
        "gender": "M", "religion": "N", "nationality": "US",
        "marital_status": "S", "hobbies": "Code", "languages": "EN",
        "address": "123 St", "objective": "Build things.",
        "educations": [{"course": "CS", "institute": "MIT", "started": "2013", "ended": "2017"}],
        "experiences": [{"position": "Dev", "company": "Corp", "job_desc": "Built APIs.", "started": "2017", "ended": "2020"}],
        "skills": [{"skill": "Python"}, {"skill": "FastAPI"}],
    }
    r = client.post("/api/resumes", json=payload, headers=h)
    assert r.status_code == 201
    data = r.json()
    slug = data["slug"]
    edu_id = data["educations"][0]["id"]
    sk_id = data["skills"][0]["id"]

    # Read
    assert client.get(f"/api/resumes/{slug}").status_code == 200

    # Update with nested sync
    update = {**payload,
              "objective": "Updated.",
              "background": "", "font": "",
              "educations": [{"id": edu_id, "course": "MS", "institute": "MIT", "started": "2017", "ended": "2019"}],
              "experiences": [{"position": "Sr Dev", "company": "Global", "job_desc": "Led team.", "started": "2020", "ended": "Now"}],
              "skills": [{"id": sk_id, "skill": "Python"}]}
    r = client.put(f"/api/resumes/{slug}", json=update, headers=h)
    assert r.status_code == 200
    assert r.json()["objective"] == "Updated."
    assert len(r.json()["skills"]) == 1

    # Clone
    r = client.post(f"/api/resumes/{slug}/clone", headers=h)
    assert r.status_code == 200
    assert r.json()["slug"] != slug

    # Delete
    assert client.delete(f"/api/resumes/{slug}", headers=h).status_code == 200
    assert client.get(f"/api/resumes/{slug}").status_code == 404


def test_customization_whitelists():
    r = client.get("/api/backgrounds")
    assert r.status_code == 200
    assert "tile1.png" in r.json()

    r = client.get("/api/fonts")
    assert r.status_code == 200
    assert "'Assistant', sans-serif" in r.json()


def test_ats_scoring():
    token = _register_and_login("ats@example.com", "atspass123")
    h = {"Authorization": f"Bearer {token}"}

    r = client.post("/api/resumes", json={
        "full_name": "A", "email_id": "a@a.com", "resume_title": "CV",
        "mobile_no": "1", "dob": "90", "gender": "F", "religion": "N",
        "nationality": "X", "marital_status": "M", "hobbies": "R",
        "languages": "EN", "address": "Rd 1",
        "objective": "Objective completeness testing",
        "educations": [], "experiences": [], "skills": [],
    }, headers=h)
    rid = r.json()["id"]

    r = client.post("/api/ats/score", json={"resume_id": rid}, headers=h)
    assert r.status_code == 200
    assert "score" in r.json()
    assert r.json()["checks"]["personal_info_complete"] is True

def test_resume_customization_patch():
    token = _register_and_login("patch@example.com", "patchpass123")
    h = {"Authorization": f"Bearer {token}"}

    # 1. Create a resume
    r = client.post("/api/resumes", json={
        "full_name": "Patch tester", "email_id": "patch@a.com", "resume_title": "CV",
        "mobile_no": "123", "dob": "90", "gender": "M", "religion": "N",
        "nationality": "X", "marital_status": "M", "hobbies": "R",
        "languages": "EN", "address": "St 1",
        "objective": "Objective completeness testing",
        "educations": [], "experiences": [], "skills": []
    }, headers=h)
    assert r.status_code == 201
    slug = r.json()["slug"]

    # 2. Patch background (valid)
    r = client.patch(f"/api/resumes/{slug}/background", json={"background": "tile5.png"}, headers=h)
    assert r.status_code == 200
    assert r.json()["background"] == "tile5.png"

    # 3. Patch background (invalid)
    r = client.patch(f"/api/resumes/{slug}/background", json={"background": "invalid_tile.png"}, headers=h)
    assert r.status_code == 422  # validation error

    # 4. Patch font (valid)
    r = client.patch(f"/api/resumes/{slug}/font", json={"font": "'Pacifico', serif"}, headers=h)
    assert r.status_code == 200
    assert r.json()["font"] == "'Pacifico', serif"

    # 5. Patch font (invalid)
    r = client.patch(f"/api/resumes/{slug}/font", json={"font": "invalid_font"}, headers=h)
    assert r.status_code == 422  # validation error

def test_ats_suggestions_graceful():
    token = _register_and_login("sugg@example.com", "suggpass123")
    h = {"Authorization": f"Bearer {token}"}

    # Create resume
    r = client.post("/api/resumes", json={
        "full_name": "Sugg Tester", "email_id": "sugg@a.com", "resume_title": "CV",
        "mobile_no": "123", "dob": "90", "gender": "F", "religion": "N",
        "nationality": "X", "marital_status": "M", "hobbies": "R",
        "languages": "EN", "address": "St 1",
        "objective": "To achieve high performance.",
        "educations": [], "experiences": [], "skills": []
    }, headers=h)
    rid = r.json()["id"]

    # Post suggestions (LLM is disabled in test/dev env by default)
    r = client.post("/api/ats/suggestions", json={"resume_id": rid}, headers=h)
    assert r.status_code == 200
    assert r.json()["enabled"] is False
    assert "disabled" in r.json()["message"]

def test_uploaded_resume_endpoints():
    token = _register_and_login("upload@example.com", "uploadpass123")
    h = {"Authorization": f"Bearer {token}"}

    # Mock file upload
    import io
    pdf_content = b"%PDF-1.4 test pdf content"
    file_payload = {"file": ("test.pdf", io.BytesIO(pdf_content), "application/pdf")}
    data_payload = {"resume_title": "My Uploaded PDF"}

    # 1. Upload valid PDF file
    r = client.post("/api/uploaded-resumes", data=data_payload, files=file_payload, headers=h)
    assert r.status_code == 201
    upload_data = r.json()
    assert upload_data["resume_title"] == "My Uploaded PDF"
    assert upload_data["file_type"] == "pdf"
    upload_id = upload_data["id"]

    # 2. Upload invalid extension
    bad_file_payload = {"file": ("test.txt", io.BytesIO(b"some text content"), "text/plain")}
    r = client.post("/api/uploaded-resumes", data=data_payload, files=bad_file_payload, headers=h)
    assert r.status_code == 400
    assert "Invalid file extension" in r.json()["detail"]

    # 3. Upload spoofed PDF (invalid magic bytes)
    spoofed_file_payload = {"file": ("spoof.pdf", io.BytesIO(b"NOT A PDF content"), "application/pdf")}
    r = client.post("/api/uploaded-resumes", data=data_payload, files=spoofed_file_payload, headers=h)
    assert r.status_code == 400
    assert "signature" in r.json()["detail"]

    # 4. Patch uploaded resume background
    r = client.patch(f"/api/uploaded-resumes/{upload_id}/background", json={"background": "tile12.png"}, headers=h)
    assert r.status_code == 200
    assert r.json()["background"] == "tile12.png"

    # 5. Delete uploaded resume
    r = client.delete(f"/api/uploaded-resumes/{upload_id}", headers=h)
    assert r.status_code == 200
    assert r.json()["message"] == "Uploaded resume deleted successfully."

