from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, Boolean, func
from sqlalchemy.orm import relationship
from app.database.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(250), nullable=False)
    email_id = Column(String(250), nullable=False, unique=True, index=True)
    password = Column(String(250), nullable=False)

    # Relationships
    resumes = relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    uploaded_resumes = relationship("UploadedResume", back_populates="user", cascade="all, delete-orphan")
    password_resets = relationship("PasswordReset", back_populates="user", cascade="all, delete-orphan")

class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    full_name = Column(String(250), nullable=False)
    email_id = Column(String(250), nullable=False)
    resume_title = Column(String(250), nullable=False)
    mobile_no = Column(String(20), nullable=False)
    dob = Column(String(20), nullable=False)
    gender = Column(String(50), nullable=False)
    religion = Column(String(50), nullable=False)
    nationality = Column(String(50), nullable=False)
    marital_status = Column(String(50), nullable=False)
    hobbies = Column(String(250), nullable=False)
    languages = Column(String(250), nullable=False)
    address = Column(Text, nullable=False)
    objective = Column(Text, nullable=False)
    slug = Column(String(250), nullable=False, unique=True, index=True)
    background = Column(String(250), nullable=False, default="")
    font = Column(String(250), nullable=False, default="")
    profile_image = Column(String(250), nullable=True)
    is_public = Column(Boolean, nullable=False, default=True)
    last_ats_score = Column(Integer, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="resumes")
    educations = relationship("Education", back_populates="resume", cascade="all, delete-orphan")
    experiences = relationship("Experience", back_populates="resume", cascade="all, delete-orphan")
    skills = relationship("Skill", back_populates="resume", cascade="all, delete-orphan")

class Education(Base):
    __tablename__ = "educations"

    id = Column(Integer, primary_key=True, index=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    course = Column(String(250), nullable=False)
    institute = Column(String(250), nullable=False)
    started = Column(String(250), nullable=False)
    ended = Column(String(250), nullable=False)

    # Relationships
    resume = relationship("Resume", back_populates="educations")

class Experience(Base):
    __tablename__ = "experiences"

    id = Column(Integer, primary_key=True, index=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    position = Column(String(250), nullable=False)
    company = Column(String(250), nullable=False)
    job_desc = Column(Text, nullable=False)
    started = Column(String(250), nullable=False)
    ended = Column(String(250), nullable=False)

    # Relationships
    resume = relationship("Resume", back_populates="experiences")

class Skill(Base):
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True, index=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    skill = Column(Text, nullable=False)

    # Relationships
    resume = relationship("Resume", back_populates="skills")

class UploadedResume(Base):
    __tablename__ = "uploaded_resumes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    resume_title = Column(String(250), nullable=False)
    file_path = Column(String(250), nullable=False)
    file_type = Column(String(50), nullable=False)  # pdf, doc, docx
    slug = Column(String(250), nullable=False, unique=True, index=True)
    background = Column(String(250), nullable=False, default="tile1.png")
    font = Column(String(250), nullable=False, default="'Assistant', sans-serif")
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="uploaded_resumes")

class PasswordReset(Base):
    __tablename__ = "password_resets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    otp_hash = Column(String(250), nullable=False)
    expires_at = Column(DateTime, nullable=False)

    # Relationships
    user = relationship("User", back_populates="password_resets")
