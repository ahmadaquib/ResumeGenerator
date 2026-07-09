import os
import secrets
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import UploadedResume, User
from app.database.schemas import UploadedResumeOut
from app.backend.security import get_current_user

router = APIRouter(prefix="/api/uploaded-resumes", tags=["Uploaded Resumes"])

UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "uploads"
)
os.makedirs(UPLOAD_DIR, exist_ok=True)

MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
}

def validate_file_security(file: UploadFile) -> str:
    filename = file.filename
    _, ext = os.path.splitext(filename.lower())
    
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file extension {ext}. Allowed: PDF, DOC, DOCX."
        )

    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file MIME type."
        )

    header = file.file.read(8)
    file.file.seek(0)
    
    if ext == ".pdf":
        if not header.startswith(b'%PDF'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match PDF signature (spoofed extension)."
            )
            
    elif ext == ".docx":
        if not header.startswith(b'PK\x03\x04'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match DOCX/ZIP signature (spoofed extension)."
            )
            
    elif ext == ".doc":
        if not header.startswith(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1') and not header.startswith(b'PK\x03\x04'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match DOC signature (spoofed extension)."
            )

    return ext

@router.post("", response_model=UploadedResumeOut, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    resume_title: str = Form(..., min_length=1, max_length=250),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    file.file.seek(0, os.SEEK_END)
    size = file.file.tell()
    file.file.seek(0)
    
    if size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is too large. Max size is 5MB."
        )

    ext = validate_file_security(file)
    unique_name = f"{secrets.token_hex(16)}{ext}"
    file_path = os.path.join(UPLOAD_DIR, unique_name)

    try:
        with open(file_path, "wb") as f:
            f.write(file.file.read())
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )

    slug = secrets.token_hex(8)
    while db.query(UploadedResume).filter(UploadedResume.slug == slug).first() is not None:
        slug = secrets.token_hex(8)

    db_upload = UploadedResume(
        user_id=current_user.id,
        resume_title=resume_title,
        file_path=unique_name,
        file_type=ext.replace(".", ""),
        slug=slug,
        background="tile1.png",
        font="'Assistant', sans-serif"
    )
    db.add(db_upload)
    db.commit()
    db.refresh(db_upload)
    
    return db_upload

@router.get("/{slug}", response_model=UploadedResumeOut)
def get_uploaded_resume(slug: str, db: Session = Depends(get_db)):
    upload = db.query(UploadedResume).filter(UploadedResume.slug == slug).first()
    if not upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded resume not found."
        )
    return upload

@router.delete("/{id}")
def delete_uploaded_resume(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    upload = db.query(UploadedResume).filter(
        UploadedResume.id == id,
        UploadedResume.user_id == current_user.id
    ).first()

    if not upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded resume not found or access denied."
        )

    file_path = os.path.join(UPLOAD_DIR, upload.file_path)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception as e:
            print(f"Error removing file {file_path}: {e}")

    db.delete(upload)
    db.commit()
    return {"message": "Uploaded resume deleted successfully."}
