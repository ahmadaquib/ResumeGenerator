from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional
from enum import Enum
from datetime import datetime

# ---------------------------------------------------------------------------
# Whitelists — single source of truth for GET /api/backgrounds & /api/fonts
# ---------------------------------------------------------------------------
class FontWhitelist(str, Enum):
    assistant = "'Assistant', sans-serif"
    ruge_boogie = "'Ruge Boogie', serif"
    playfair_display = "'Playfair Display', serif"
    pacifico = "'Pacifico', serif"
    edu_au = "'Edu AU VIC WA NT Hand', serif"
    dancing_script = "'Dancing Script', serif"
    bodoni_moda = "'Bodoni Moda SC', serif"
    bebas_neue = "'Bebas Neue', serif"
    agdasima = "'Agdasima', serif"
    empty = ""

class BackgroundTile(str, Enum):
    empty = ""
    tile1 = "tile1.png"
    tile2 = "tile2.png"
    tile3 = "tile3.png"
    tile4 = "tile4.png"
    tile5 = "tile5.png"
    tile6 = "tile6.png"
    tile7 = "tile7.png"
    tile8 = "tile8.png"
    tile9 = "tile9.png"
    tile10 = "tile10.png"
    tile11 = "tile11.png"
    tile12 = "tile12.png"
    tile13 = "tile13.png"
    tile14 = "tile14.png"
    tile15 = "tile15.png"
    tile16 = "tile16.png"
    tile17 = "tile17.png"
    tile18 = "tile18.png"
    tile19 = "tile19.png"
    tile20 = "tile20.png"
    tile21 = "tile21.png"
    tile22 = "tile22.png"
    tile23 = "tile23.png"

# ---------------------------------------------------------------------------
# Auth schemas
# ---------------------------------------------------------------------------
class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=250)
    email_id: EmailStr
    password: str = Field(..., min_length=6, max_length=100)

class UserUpdate(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=250)
    email_id: EmailStr
    password: Optional[str] = Field(None, min_length=6, max_length=100)

class UserOut(BaseModel):
    id: int
    full_name: str
    email_id: str
    model_config = {"from_attributes": True}

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class PasswordResetRequest(BaseModel):
    email_id: EmailStr

class VerifyOTPRequest(BaseModel):
    email_id: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)

class VerifyOTPResponse(BaseModel):
    reset_token: str

class PasswordResetSubmit(BaseModel):
    new_password: str = Field(..., min_length=6, max_length=100)

# ---------------------------------------------------------------------------
# Resume nested component schemas
# ---------------------------------------------------------------------------
class EducationBase(BaseModel):
    course: str = Field(..., max_length=250)
    institute: str = Field(..., max_length=250)
    started: str = Field(..., max_length=250)
    ended: str = Field(..., max_length=250)

class EducationCreate(EducationBase):
    id: Optional[int] = None

class EducationOut(EducationBase):
    id: int
    resume_id: int
    model_config = {"from_attributes": True}

class ExperienceBase(BaseModel):
    position: str = Field(..., max_length=250)
    company: str = Field(..., max_length=250)
    job_desc: str
    started: str = Field(..., max_length=250)
    ended: str = Field(..., max_length=250)

class ExperienceCreate(ExperienceBase):
    id: Optional[int] = None

class ExperienceOut(ExperienceBase):
    id: int
    resume_id: int
    model_config = {"from_attributes": True}

class SkillBase(BaseModel):
    skill: str

class SkillCreate(SkillBase):
    id: Optional[int] = None

class SkillOut(SkillBase):
    id: int
    resume_id: int
    model_config = {"from_attributes": True}

# ---------------------------------------------------------------------------
# Resume schemas
# ---------------------------------------------------------------------------
class ResumeBase(BaseModel):
    full_name: str = Field(..., max_length=250)
    email_id: str = Field(..., max_length=250)
    resume_title: str = Field(..., max_length=250)
    mobile_no: str = Field(..., max_length=20)
    dob: str = Field(..., max_length=20)
    gender: str = Field(..., max_length=50)
    religion: str = Field(..., max_length=50)
    nationality: str = Field(..., max_length=50)
    marital_status: str = Field(..., max_length=50)
    hobbies: str = Field(..., max_length=250)
    languages: str = Field(..., max_length=250)
    address: str
    objective: str
    is_public: Optional[bool] = True
    profile_image: Optional[str] = None

class ResumeCreate(ResumeBase):
    educations: List[EducationCreate] = []
    experiences: List[ExperienceCreate] = []
    skills: List[SkillCreate] = []

class ResumeUpdate(ResumeBase):
    background: Optional[BackgroundTile] = BackgroundTile.empty
    font: Optional[FontWhitelist] = FontWhitelist.empty
    profile_image: Optional[str] = None
    is_public: Optional[bool] = True
    educations: List[EducationCreate] = []
    experiences: List[ExperienceCreate] = []
    skills: List[SkillCreate] = []

class ResumeOut(ResumeBase):
    id: int
    user_id: int
    slug: str
    background: str
    font: str
    profile_image: Optional[str] = None
    is_public: bool
    last_ats_score: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    educations: List[EducationOut] = []
    experiences: List[ExperienceOut] = []
    skills: List[SkillOut] = []
    model_config = {"from_attributes": True}

# ---------------------------------------------------------------------------
# Uploaded resume schemas
# ---------------------------------------------------------------------------
class UploadedResumeOut(BaseModel):
    id: int
    user_id: int
    resume_title: str
    file_path: str
    file_type: str
    slug: str
    background: str
    font: str
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}

# ---------------------------------------------------------------------------
# Customization patch schemas
# ---------------------------------------------------------------------------
class BackgroundPatch(BaseModel):
    background: BackgroundTile

class FontPatch(BaseModel):
    font: FontWhitelist

# ---------------------------------------------------------------------------
# ATS schemas
# ---------------------------------------------------------------------------
class ATSScoreResponse(BaseModel):
    score: int
    checks: dict

class ATSSuggestionsResponse(BaseModel):
    enabled: bool
    suggestions: List[str] = []
    message: Optional[str] = None
