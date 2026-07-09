from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.database.models import Resume, User
from app.database.schemas import ATSScoreResponse, ATSSuggestionsResponse
from app.backend.security import get_current_user
from app.backend.llm_service import get_llm_suggestions

router = APIRouter(prefix="/api/ats", tags=["ATS Analytics"])

@router.post("/score", response_model=ATSScoreResponse)
def calculate_ats_score(
    resume_id: int = Body(..., embed=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Performs a rule-based completeness and quality check on structural resume fields
    (educations, experiences, skills) and persists the score to `last_ats_score`.
    Requires no LLM / API keys.
    """
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id
    ).first()

    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found or access denied."
        )

    checks = {
        "personal_info_complete": False,
        "objective_provided": False,
        "education_listed": False,
        "experience_listed": False,
        "skills_listed": False,
        "content_depth_sufficient": False
    }

    score = 0

    has_contact = bool(resume.email_id and resume.mobile_no and resume.address)
    has_profile = bool(resume.dob and resume.gender and resume.languages)
    if has_contact:
        score += 10
    if has_profile:
        score += 10
    checks["personal_info_complete"] = has_contact and has_profile

    if resume.objective and len(resume.objective.strip()) > 10:
        score += 10
        checks["objective_provided"] = True

    edu_count = len(resume.educations)
    if edu_count > 0:
        score += 15
        checks["education_listed"] = True
        if edu_count > 1:
            score += 5

    exp_count = len(resume.experiences)
    if exp_count > 0:
        score += 20
        checks["experience_listed"] = True
        if exp_count > 1:
            score += 10

    skill_count = len(resume.skills)
    if skill_count >= 3:
        score += 15
        checks["skills_listed"] = True
    elif skill_count > 0:
        score += 10
        checks["skills_listed"] = True

    detailed_desc = False
    for exp in resume.experiences:
        if exp.job_desc and len(exp.job_desc.strip()) > 80:
            detailed_desc = True
            break
            
    if detailed_desc:
        score += 5
        checks["content_depth_sufficient"] = True

    resume.last_ats_score = score
    db.commit()
    db.refresh(resume)

    return {"score": score, "checks": checks}

@router.post("/suggestions", response_model=ATSSuggestionsResponse)
def get_resume_suggestions(
    resume_id: int = Body(..., embed=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Invokes the LLM wrapper to fetch specific bullet point phrasing improvements.
    """
    resume = db.query(Resume).filter(
        Resume.id == resume_id,
        Resume.user_id == current_user.id
    ).first()

    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found or access denied."
        )

    text_content_list = []
    if resume.objective:
        text_content_list.append(f"Objective: {resume.objective}")
    
    for exp in resume.experiences:
        text_content_list.append(f"Experience ({exp.position} at {exp.company}): {exp.job_desc}")

    full_text = "\n\n".join(text_content_list)
    if not full_text.strip():
        return {
            "enabled": True,
            "suggestions": ["Please add some work experience or a career objective to receive LLM suggestions."],
            "message": "Resume is currently empty."
        }

    suggestions = get_llm_suggestions(full_text)

    if suggestions is None:
        return {
            "enabled": False,
            "suggestions": [],
            "message": "AI Suggestions feature is currently disabled. Configure LLM_ENABLED and LLM_API_KEY in settings."
        }

    return {
        "enabled": True,
        "suggestions": suggestions,
        "message": "AI Suggestions generated successfully."
    }
