import os
import secrets
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status, Response, Header, UploadFile, File
from sqlalchemy.orm import Session
from jinja2 import Template
from typing import List, Optional

from app.database.database import get_db
from app.database.models import Resume, Education, Experience, Skill, User
from app.database.schemas import ResumeCreate, ResumeUpdate, ResumeOut
from app.backend.security import get_current_user

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])

@router.get("", response_model=List[ResumeOut])
def list_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns a list of all resumes created by the authenticated user.
    """
    return db.query(Resume).filter(Resume.user_id == current_user.id).order_by(Resume.id.desc()).all()

@router.post("", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
def create_resume(
    resume_in: ResumeCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Creates a new resume along with its nested education, experience, and skill lists.
    """
    slug = secrets.token_hex(8)
    while db.query(Resume).filter(Resume.slug == slug).first() is not None:
        slug = secrets.token_hex(8)

    db_resume = Resume(
        user_id=current_user.id,
        full_name=resume_in.full_name,
        email_id=resume_in.email_id,
        resume_title=resume_in.resume_title,
        mobile_no=resume_in.mobile_no,
        dob=resume_in.dob,
        gender=resume_in.gender,
        religion=resume_in.religion,
        nationality=resume_in.nationality,
        marital_status=resume_in.marital_status,
        hobbies=resume_in.hobbies,
        languages=resume_in.languages,
        address=resume_in.address,
        objective=resume_in.objective,
        slug=slug,
        background="",
        font=""
    )
    db.add(db_resume)
    db.commit()
    db.refresh(db_resume)

    # Add educations
    for edu in resume_in.educations:
        db_edu = Education(
            resume_id=db_resume.id,
            course=edu.course,
            institute=edu.institute,
            started=edu.started,
            ended=edu.ended
        )
        db.add(db_edu)

    # Add experiences
    for exp in resume_in.experiences:
        db_exp = Experience(
            resume_id=db_resume.id,
            position=exp.position,
            company=exp.company,
            job_desc=exp.job_desc,
            started=exp.started,
            ended=exp.ended
        )
        db.add(db_exp)

    # Add skills
    for sk in resume_in.skills:
        db_sk = Skill(
            resume_id=db_resume.id,
            skill=sk.skill
        )
        db.add(db_sk)

    db.commit()
    db.refresh(db_resume)
    return db_resume

@router.get("/{slug}", response_model=ResumeOut)
def get_resume(
    slug: str,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
):
    """
    Fetches details of a resume by its slug. Publicly accessible if is_public=True,
    otherwise requires the resume owner's access token.
    """
    resume = db.query(Resume).filter(Resume.slug == slug).first()
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found."
        )

    if not resume.is_public:
        # Require authentication and ownership check
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This resume is private. Authentication is required."
            )
        token = authorization.split(" ")[1]
        try:
            from app.backend.security import decode_token
            email = decode_token(token, "access").get("sub")
            user = db.query(User).filter(User.email_id == email).first()
            if not user or user.id != resume.user_id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this private resume."
                )
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this private resume."
            )

    return resume

@router.put("/{slug}", response_model=ResumeOut)
def update_resume(
    slug: str,
    resume_in: ResumeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Updates resume metadata and synchronizes nested models (educations, experiences, skills)
    using the ID-based replacement/sync strategy.
    """
    db_resume = db.query(Resume).filter(
        Resume.slug == slug,
        Resume.user_id == current_user.id
    ).first()
    
    if not db_resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found or access denied."
        )

    # Update main resume fields
    for field, value in resume_in.model_dump(exclude={"educations", "experiences", "skills"}).items():
        setattr(db_resume, field, value)

    # Synchronize educations
    existing_edus = {edu.id: edu for edu in db_resume.educations}
    incoming_edu_ids = {edu.id for edu in resume_in.educations if edu.id is not None}
    
    for edu_id in list(existing_edus.keys()):
        if edu_id not in incoming_edu_ids:
            db.delete(existing_edus[edu_id])
            
    for edu in resume_in.educations:
        if edu.id and edu.id in existing_edus:
            db_edu = existing_edus[edu.id]
            db_edu.course = edu.course
            db_edu.institute = edu.institute
            db_edu.started = edu.started
            db_edu.ended = edu.ended
        else:
            db_edu = Education(
                resume_id=db_resume.id,
                course=edu.course,
                institute=edu.institute,
                started=edu.started,
                ended=edu.ended
            )
            db.add(db_edu)

    # Synchronize experiences
    existing_exps = {exp.id: exp for exp in db_resume.experiences}
    incoming_exp_ids = {exp.id for exp in resume_in.experiences if exp.id is not None}
    
    for exp_id in list(existing_exps.keys()):
        if exp_id not in incoming_exp_ids:
            db.delete(existing_exps[exp_id])
            
    for exp in resume_in.experiences:
        if exp.id and exp.id in existing_exps:
            db_exp = existing_exps[exp.id]
            db_exp.position = exp.position
            db_exp.company = exp.company
            db_exp.job_desc = exp.job_desc
            db_exp.started = exp.started
            db_exp.ended = exp.ended
        else:
            db_exp = Experience(
                resume_id=db_resume.id,
                position=exp.position,
                company=exp.company,
                job_desc=exp.job_desc,
                started=exp.started,
                ended=exp.ended
            )
            db.add(db_exp)

    # Synchronize skills
    existing_skills = {sk.id: sk for sk in db_resume.skills}
    incoming_skill_ids = {sk.id for sk in resume_in.skills if sk.id is not None}
    
    for sk_id in list(existing_skills.keys()):
        if sk_id not in incoming_skill_ids:
            db.delete(existing_skills[sk_id])
            
    for sk in resume_in.skills:
        if sk.id and sk.id in existing_skills:
            db_sk = existing_skills[sk.id]
            db_sk.skill = sk.skill
        else:
            db_sk = Skill(
                resume_id=db_resume.id,
                skill=sk.skill
            )
            db.add(db_sk)

    db.commit()
    db.refresh(db_resume)
    return db_resume

@router.delete("/{slug}")
def delete_resume(
    slug: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Deletes the resume by its slug.
    """
    db_resume = db.query(Resume).filter(
        Resume.slug == slug,
        Resume.user_id == current_user.id
    ).first()
    
    if not db_resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found or access denied."
        )
        
    db.delete(db_resume)
    db.commit()
    return {"message": "Resume deleted successfully."}

@router.post("/{slug}/clone", response_model=ResumeOut)
def clone_resume(
    slug: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Deep-clones a resume.
    """
    source_resume = db.query(Resume).filter(
        Resume.slug == slug,
        Resume.user_id == current_user.id
    ).first()
    
    if not source_resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found or access denied."
        )

    new_slug = secrets.token_hex(8)
    while db.query(Resume).filter(Resume.slug == new_slug).first() is not None:
        new_slug = secrets.token_hex(8)

    timestamp = int(datetime.now(timezone.utc).timestamp())
    cloned_title = f"Clone_{timestamp}_{source_resume.resume_title}"
    
    cloned_resume = Resume(
        user_id=current_user.id,
        full_name=source_resume.full_name,
        email_id=source_resume.email_id,
        resume_title=cloned_title,
        mobile_no=source_resume.mobile_no,
        dob=source_resume.dob,
        gender=source_resume.gender,
        religion=source_resume.religion,
        nationality=source_resume.nationality,
        marital_status=source_resume.marital_status,
        hobbies=source_resume.hobbies,
        languages=source_resume.languages,
        address=source_resume.address,
        objective=source_resume.objective,
        slug=new_slug,
        background=source_resume.background,
        font=source_resume.font,
        last_ats_score=source_resume.last_ats_score
    )
    db.add(cloned_resume)
    db.commit()
    db.refresh(cloned_resume)

    for edu in source_resume.educations:
        db.add(Education(
            resume_id=cloned_resume.id,
            course=edu.course,
            institute=edu.institute,
            started=edu.started,
            ended=edu.ended
        ))

    for exp in source_resume.experiences:
        db.add(Experience(
            resume_id=cloned_resume.id,
            position=exp.position,
            company=exp.company,
            job_desc=exp.job_desc,
            started=exp.started,
            ended=exp.ended
        ))

    for sk in source_resume.skills:
        db.add(Skill(
            resume_id=cloned_resume.id,
            skill=sk.skill
        ))

    db.commit()
    db.refresh(cloned_resume)
    return cloned_resume

@router.get("/{slug}/pdf")
def get_resume_pdf(slug: str, db: Session = Depends(get_db)):
    """
    Renders the resume using Jinja2 and WeasyPrint, returning a clean A4 PDF file.
    """
    db_resume = db.query(Resume).filter(Resume.slug == slug).first()
    if not db_resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found."
        )

    try:
        # Load Jinja template relative to this file
        template_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "..", "templates", "resume_pdf.html"
        )
        with open(template_path, "r", encoding="utf-8") as f:
            template_content = f.read()

        from app.backend.main import UPLOAD_DIR
        profile_image_url = None
        if db_resume.profile_image:
            profile_image_path = UPLOAD_DIR / db_resume.profile_image
            if profile_image_path.exists():
                profile_image_url = profile_image_path.as_uri()

        template = Template(template_content)
        html_content = template.render(resume=db_resume, profile_image_url=profile_image_url)

        try:
            import weasyprint
        except (ImportError, OSError) as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=(
                    "WeasyPrint PDF generation is currently unavailable on this system because "
                    "GTK+ / GObject libraries are missing. Please follow installation guidelines: "
                    "https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#windows"
                )
            )

        pdf_bytes = weasyprint.HTML(string=html_content).write_pdf()

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{db_resume.slug}.pdf"',
                "Content-Length": str(len(pdf_bytes))
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate PDF: {str(e)}"
        )

@router.post("/{slug}/photo")
def upload_profile_photo(
    slug: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Uploads a profile photo for a resume. Restricts to JPEG/PNG under 2MB.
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

    # 1. Size Check
    content = file.file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds the 2MB limit."
        )
    
    # 2. Extension Check
    _, ext = os.path.splitext(file.filename.lower())
    if ext not in {".jpg", ".jpeg", ".png"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image extension. Only JPG, JPEG, and PNG are allowed."
        )

    # 3. Magic signature validation
    if ext in {".jpg", ".jpeg"}:
        if not content.startswith(b'\xff\xd8\xff'):
            raise HTTPException(status_code=400, detail="Invalid JPEG image content.")
    elif ext == ".png":
        if not content.startswith(b'\x89PNG\r\n\x1a\n'):
            raise HTTPException(status_code=400, detail="Invalid PNG image content.")

    # 4. Save file to UPLOAD_DIR
    from app.backend.main import UPLOAD_DIR
    filename = f"photo_{slug}{ext}"
    filepath = UPLOAD_DIR / filename
    
    with open(filepath, "wb") as f:
        f.write(content)

    # 5. Update DB
    resume.profile_image = filename
    db.commit()
    db.refresh(resume)

    return {"message": "Profile photo uploaded successfully.", "profile_image": filename}
