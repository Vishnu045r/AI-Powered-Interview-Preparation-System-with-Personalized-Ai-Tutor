from datetime import datetime
from typing import Literal, List, Optional, Dict, Any
from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    is_verified: bool = False

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class MessageOut(BaseModel):
    message: str
    dev_verification_link: Optional[str] = None  # only populated in dev mode (no SMTP configured)


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class VerifyEmailRequest(BaseModel):
    token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class ProjectName(BaseModel):
    title: str

    class Config:
        from_attributes = True


class ResumeReview(BaseModel):
    candidate_name: str
    skills: List[str]
    projects: List[str]
    coursework: List[str] = []


class ResumeOut(BaseModel):
    id: int
    candidate_name: str
    skills: List[str]
    extracted_projects: List[ProjectName]
    coursework: List[str] = []
    cached: bool = False
    source_type: Optional[str] = None
    extraction_notes: List[str] = []
    uploaded_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Career Path Schemas
# ---------------------------------------------------------------------------

class CareerPathRole(BaseModel):
    key: str
    title: str
    category: str
    description: str


class CareerPathAnalysisRequest(BaseModel):
    target_role: str
    use_existing_resume: Optional[bool] = True


class CareerPathResponse(BaseModel):
    candidate_name: str
    target_role: str
    category: str
    description: str
    match_percentage: int
    readiness: str
    readiness_badge: str
    matched_skills: List[str]
    missing_skills: List[str]
    matched_core: List[str]
    missing_core: List[str]
    recommended_missing: List[str]
    projects_detected: List[Dict[str, Any]]
    roadmap_phases: List[Dict[str, Any]]
    recommended_projects: List[str]
    total_required_skills_count: int
    total_matched_skills_count: int


# ---------------------------------------------------------------------------
# Interview Schemas
# ---------------------------------------------------------------------------

class TechnicalStart(BaseModel):
    # Pydantic ignores obsolete AI fields from old clients before validation.
    mode: Literal["technical"]
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    num_questions: int = 1


class StartInterviewRequest(BaseModel):
    role: str
    resume_id: Optional[int] = None
    review: Optional[ResumeReview] = None
    company: Optional[str] = "General"
    difficulty: Optional[str] = "medium"    # easy | medium | hard
    num_questions: Optional[int] = 5
    use_resume: bool = False
    mode: Literal["hr"] = "hr"              # hr | technical


class QuestionOut(BaseModel):
    id: int
    text: str
    topic: str
    difficulty: str
    order_index: int
    stage: str                              # hr | coding
    problem_details: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class SessionOut(BaseModel):
    id: int
    company: str
    role: str
    role_type: Optional[str] = "Software Engineering"
    candidate_name: Optional[str] = "Candidate"
    difficulty: str
    mode: str                               # hr | technical
    num_questions: int
    status: str
    overall_score: Optional[float] = None
    created_at: datetime
    questions: List[QuestionOut]

    class Config:
        from_attributes = True


class NextQuestionOut(BaseModel):
    message: str
    question: Optional[QuestionOut] = None
    is_complete: bool = False
    asked: int = 0
    total: int = 0
    source: Optional[str] = None            # "ai" (Ollama / online model) | "rules" (offline logic)


class SubmitAnswerRequest(BaseModel):
    question_id: int
    answer_text: Optional[str] = ""
    code_submission: Optional[str] = None
    code_language: Optional[str] = "python"


class SavedAnswer(BaseModel):
    question_id: int
    saved: bool


class AnswerFeedbackOut(BaseModel):
    execution_result: Optional[Dict[str, Any]] = None
    assisted: bool = False
    explanation: Optional[str] = None
    question_id: int
    score: float
    feedback: str
    strengths: str
    improvement_tip: str
    time_complexity: Optional[str] = None
    space_complexity: Optional[str] = None
    test_results: Optional[List[Dict[str, Any]]] = None
    issues: Optional[List[Dict[str, Any]]] = None
    analysis_mode: Optional[str] = None     # python_execution+ai | python_execution | ai_static | rule_based


class CodeAnalysisRequest(BaseModel):
    question_id: int
    code_submission: str
    code_language: Optional[str] = "python"


class CoachMessageIn(BaseModel):
    role: str                                   # "user" | "assistant"
    content: str


class CoachRequest(BaseModel):
    question_id: int
    message: str
    history: Optional[List[CoachMessageIn]] = []
    code_submission: Optional[str] = ""         # what is currently in the editor (used only when you ask about your code)
    code_language: Optional[str] = "python"


class CoachResponse(BaseModel):
    reply: str
    source: str                                  # "ai" (Ollama / online model) | "rules" (built-in hints)
    intent: str
    level: int
    blocked_code: bool = False                   # True if the AI first tried to include code and it was removed


class SessionResultOut(BaseModel):
    session_id: int
    mode: str
    role: str
    company: str
    candidate_name: str
    overall_score: Optional[float] = None
    status: str = "completed"
    asked: Optional[int] = None
    answered: Optional[int] = None
    planned: Optional[int] = None
    dimensions: Optional[dict] = None
    criteria: Optional[str] = None
    topic_breakdown: dict
    weak_topics: List[str]
    roadmap: List[dict]
    answers: List[dict]


class DashboardOut(BaseModel):
    graded_sessions: int = 0
    total_sessions: int
    average_score: float
    topic_progress: dict
    recent_sessions: List[dict]
    strongest_topic: Optional[str]
    weakest_topic: Optional[str]
