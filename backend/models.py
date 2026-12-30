from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Text, JSON
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    verification_token = Column(String, nullable=True)
    verification_token_expires = Column(DateTime, nullable=True)
    reset_token = Column(String, nullable=True)
    reset_token_expires = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    resumes = relationship("Resume", back_populates="user", cascade="all, delete-orphan")
    sessions = relationship("InterviewSession", back_populates="user", cascade="all, delete-orphan")


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    candidate_name = Column(String, default="Candidate")
    profile_version = Column(Integer, nullable=True)
    coursework = Column(JSON, default=list)
    content_hash = Column(String(64), nullable=True)
    filename = Column(String)
    extracted_text = Column(Text)
    skills = Column(JSON, default=list)              # display names, e.g. ["Python", "React"]
    skill_data = Column(JSON, default=list)          # full detail: [{key, display, topic}, ...]
    extracted_projects = Column(JSON, default=list)  # [{title, tech, description}, ...]
    education = Column(JSON, default=list)           # [{degree, institution, year}, ...]
    experience = Column(JSON, default=list)          # [{role, company, duration, summary}, ...]
    source_type = Column(String, nullable=True)      # pdf-text | pdf-ocr | docx | text | image-ocr | audio/video-speech-to-text (...)
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="resumes")


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    company = Column(String, default="General")
    role = Column(String, nullable=False)
    role_type = Column(String, default="Software Engineering")
    candidate_name = Column(String, default="Candidate")
    difficulty = Column(String, default="medium")
    mode = Column(String, default="hr")              # hr | technical
    num_questions = Column(Integer, default=5)
    overall_score = Column(Float, default=0.0)
    status = Column(String, default="in_progress")   # in_progress | completed
    hr_plan = Column(JSON, nullable=True)
    final_report = Column(JSON, nullable=True)
    resume_skills_snapshot = Column(JSON, default=list)
    projects_snapshot = Column(JSON, default=list)
    education_snapshot = Column(JSON, default=list)
    coursework_snapshot = Column(JSON, nullable=True)
    experience_snapshot = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="sessions")
    questions = relationship("Question", back_populates="session", cascade="all, delete-orphan")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=False)
    text = Column(Text, nullable=False)
    topic = Column(String, default="general")
    difficulty = Column(String, default="medium")
    order_index = Column(Integer, default=0)
    stage = Column(String, default="hr")             # hr | coding
    skill_key = Column(String, nullable=True)
    coach_used = Column(Integer, nullable=True)
    problem_details = Column(JSON, nullable=True)    # For coding problems: examples, constraints, templates, hints

    session = relationship("InterviewSession", back_populates="questions")
    answer = relationship("Answer", back_populates="question", uselist=False, cascade="all, delete-orphan")


class Answer(Base):
    __tablename__ = "answers"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(Integer, ForeignKey("questions.id"), nullable=False)
    answer_text = Column(Text)
    code_submission = Column(Text, nullable=True)
    coding_result = Column(JSON, nullable=True)
    code_language = Column(String, nullable=True)
    time_complexity = Column(String, nullable=True)
    space_complexity = Column(String, nullable=True)
    score = Column(Float, default=0.0)               # 0-10
    feedback = Column(Text)
    strengths = Column(Text)
    improvement_tip = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)

    question = relationship("Question", back_populates="answer")
