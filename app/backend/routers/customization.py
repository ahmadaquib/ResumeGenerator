from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import Resume, UploadedResume, User
from app.database.schemas import BackgroundTile, FontWhitelist, BackgroundPatch, FontPatch
from app.backend.security import get_current_user

router = APIRouter(tags=["Customization"])

@router.get("/api/backgrounds")
def list_backgrounds():
    """
    Returns the list of valid background tile choices directly from the schema enum definition.
    """
    return [bg.value for bg in BackgroundTile if bg.value]

@router.get("/api/fonts")
def list_fonts():
    """
    Returns the list of valid Google Font choices directly from the schema enum definition.
    """
    return [font.value for font in FontWhitelist if font.value]

@router.patch("/api/resumes/{slug}/background")
def patch_resume_background(
    slug: str,
    patch: BackgroundPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Updates the background tile for a regular resume. Whitelist checked via Pydantic.
    """
    resume = db.query(Resume).filter(
        Resume.slug == slug,
        Resume.user_id == current_user.id
    ).first()

    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found or access denied."
        )

    resume.background = patch.background.value
    db.commit()
    return {"message": "Background updated successfully.", "background": resume.background}

@router.patch("/api/resumes/{slug}/font")
def patch_resume_font(
    slug: str,
    patch: FontPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Updates the font family for a regular resume. Whitelist checked via Pydantic.
    """
    resume = db.query(Resume).filter(
        Resume.slug == slug,
        Resume.user_id == current_user.id
    ).first()

    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found or access denied."
        )

    resume.font = patch.font.value
    db.commit()
    return {"message": "Font updated successfully.", "font": resume.font}

@router.patch("/api/uploaded-resumes/{id}/background")
def patch_uploaded_background(
    id: int,
    patch: BackgroundPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Updates the background tile for an uploaded resume. Whitelist checked via Pydantic.
    """
    upload = db.query(UploadedResume).filter(
        UploadedResume.id == id,
        UploadedResume.user_id == current_user.id
    ).first()

    if not upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded resume not found or access denied."
        )

    upload.background = patch.background.value
    db.commit()
    return {"message": "Background updated successfully.", "background": upload.background}

@router.patch("/api/uploaded-resumes/{id}/font")
def patch_uploaded_font(
    id: int,
    patch: FontPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Updates the font family for an uploaded resume. Whitelist checked via Pydantic.
    """
    upload = db.query(UploadedResume).filter(
        UploadedResume.id == id,
        UploadedResume.user_id == current_user.id
    ).first()

    if not upload:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uploaded resume not found or access denied."
        )

    upload.font = patch.font.value
    db.commit()
    return {"message": "Font updated successfully.", "font": upload.font}
