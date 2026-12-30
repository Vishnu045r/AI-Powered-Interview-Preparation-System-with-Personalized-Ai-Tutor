from collections import defaultdict
from typing import Optional, Dict, Any
import secrets
import asyncio
import hashlib
from sqlalchemy.orm import selectinload
import os
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

import models
import practice
import topic_practice
import hr_flow
import schemas
import ai_engine
import resume_parser
import code_executor
import coding_analysis
import threading
import pdf_report
import email_utils
import document_reader
from database import engine, get_db, ensure_schema
from auth import hash_password, verify_password, create_access_token, get_current_user

# Create tables and add any columns introduced by newer versions (no need to delete the .db file)
ensure_schema()

app = FastAPI(title="InterviewIQ - AI Interview & Career Intelligence")

@app.on_event("startup")
def _warm_up_local_model():
    """If Ollama is running, load the model into memory now so the first question isn't slow."""
    ai_engine.warmup_ollama()


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

VERIFICATION_TOKEN_EXPIRY_HOURS = 24
RESET_TOKEN_EXPIRY_HOURS = 1


@app.post("/api/register", response_model=schemas.MessageOut)
def register(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    existing = db.query(models.User).filter(models.User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    token = secrets.token_urlsafe(32)
    user = models.User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        is_verified=False,
        verification_token=token,
        verification_token_expires=datetime.utcnow() + timedelta(hours=VERIFICATION_TOKEN_EXPIRY_HOURS),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    sent = email_utils.send_verification_email(user.email, user.name, token)
    result = {"message": "Account created! Check your email for a verification link before logging in."}
    if not sent:
        # Dev mode (no SMTP configured yet) -- hand back the link directly so it's still testable.
        result["dev_verification_link"] = f"{email_utils.APP_BASE_URL}/?verify={token}"
        result["message"] += " (Dev mode: no email server configured -- use the link below instead.)"
    return result


@app.get("/api/verify-email", response_model=schemas.MessageOut)
def verify_email(token: str, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.verification_token == token).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or already-used verification link.")
    if user.verification_token_expires and user.verification_token_expires < datetime.utcnow():
        raise HTTPException(status_code=400, detail="This verification link has expired. Please request a new one.")

    user.is_verified = True
    user.verification_token = None
    user.verification_token_expires = None
    db.commit()
    return {"message": "Email verified! You can now log in."}


@app.post("/api/resend-verification", response_model=schemas.MessageOut)
def resend_verification(payload: schemas.ResendVerificationRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if not user:
        # Don't reveal whether the email exists
        return {"message": "If that email is registered and unverified, a new link has been sent."}
    if user.is_verified:
        return {"message": "This account is already verified -- you can log in."}

    token = secrets.token_urlsafe(32)
    user.verification_token = token
    user.verification_token_expires = datetime.utcnow() + timedelta(hours=VERIFICATION_TOKEN_EXPIRY_HOURS)
    db.commit()

    sent = email_utils.send_verification_email(user.email, user.name, token)
    result = {"message": "Verification email resent -- check your inbox."}
    if not sent:
        result["dev_verification_link"] = f"{email_utils.APP_BASE_URL}/?verify={token}"
        result["message"] = "Dev mode: no email server configured -- use the link below instead."
    return result


@app.post("/api/login", response_model=schemas.Token)
def login(payload: schemas.UserLogin, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Please verify your email before logging in. Check your inbox, or resend the verification email.")

    token = create_access_token({"sub": str(user.id)})
    return {"access_token": token, "user": user}


@app.post("/api/forgot-password", response_model=schemas.MessageOut)
def forgot_password(payload: schemas.ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    generic_message = {"message": "If that email is registered, a password reset link has been sent."}
    if not user:
        return generic_message  # don't reveal whether the email exists

    token = secrets.token_urlsafe(32)
    user.reset_token = token
    user.reset_token_expires = datetime.utcnow() + timedelta(hours=RESET_TOKEN_EXPIRY_HOURS)
    db.commit()

    sent = email_utils.send_reset_email(user.email, user.name, token)
    if not sent and os.getenv("LOCAL_RESET_LINKS") == "1":
        generic_message["dev_verification_link"] = f"{email_utils.APP_BASE_URL}/?reset={token}"
        generic_message["message"] = "Dev mode: no email server configured -- use the link below instead."
    return generic_message


@app.post("/api/reset-password", response_model=schemas.MessageOut)
def reset_password(payload: schemas.ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.reset_token == payload.token).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or already-used reset link.")
    if user.reset_token_expires and user.reset_token_expires < datetime.utcnow():
        raise HTTPException(status_code=400, detail="This reset link has expired. Please request a new one.")
    if len(payload.new_password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")

    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires = None
    db.commit()
    return {"message": "Password reset successful! You can now log in with your new password."}


@app.get("/api/me", response_model=schemas.UserOut)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user


# ---------------------------------------------------------------------------
# Roles & AI Status
# ---------------------------------------------------------------------------

def coding_limits():
    return {level: min(10, sum(p["difficulty"] == level for p in ai_engine.CODING_PROBLEM_BANK))
            for level in ("easy", "medium", "hard")}


@app.get("/api/roles")
def get_roles_list():
    roles_data = resume_parser.get_supported_roles()
    return {
        "roles": [r["title"] for r in roles_data],
        "roles_detailed": roles_data,
        "coding_limits": coding_limits(),
        "ai_powered": ai_engine.ai_available(),
        "ai_provider": ai_engine.ai_provider_name()
    }


@app.get("/api/ai/status")
def ai_status():
    """Shows which AI engine is active (Ollama / online provider / built-in rules) -- useful for troubleshooting."""
    return ai_engine.ai_status()


@app.get("/api/career-path/roles")
def career_path_roles():
    return resume_parser.get_supported_roles()


# ---------------------------------------------------------------------------
# Resume Upload & Parsing
# ---------------------------------------------------------------------------

PROFILE_VERSION = 3


def _get_latest_resume(db: Session, user_id: int) -> Optional[models.Resume]:
    return (
        db.query(models.Resume)
        .filter(models.Resume.user_id == user_id, models.Resume.profile_version == PROFILE_VERSION)
        .order_by(models.Resume.uploaded_at.desc())
        .first()
    )


def _parse_upload(file_bytes: bytes, filename: str, content_type: str):
    """Reads a resume in any supported format. Turns reader problems into clean HTTP errors."""
    try:
        return resume_parser.parse_resume_complete(file_bytes, filename=filename or "", content_type=content_type or "")
    except document_reader.FileTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    except document_reader.UnsupportedFileError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except document_reader.ExtractionError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.get("/api/resume/formats")
def resume_formats():
    """Which resume formats are accepted, and whether the optional OCR / speech add-ons are installed."""
    import importlib.util as iu
    return {
        "always": ["PDF", "DOC", "DOCX", "TXT"],
        "ocr_installed": document_reader.ocr_installed(),
        "speech_installed": iu.find_spec("faster_whisper") is not None,
        "limits_mb": document_reader.MAX_MB,
        "max_media_minutes": document_reader.MAX_MEDIA_SECONDS // 60,
    }


@app.post("/api/resume/upload", response_model=schemas.ResumeOut)
async def upload_resume(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    try:
        head=await file.read(1024)
        kind=document_reader.sniff(head,file.filename,file.content_type)
    except document_reader.UnsupportedFileError as exc:
        raise HTTPException(400,str(exc))
    data = head + await file.read((document_reader.MAX_MB[kind] << 20) + 1 - len(head))
    if not data or len(data) > document_reader.MAX_MB[kind] << 20:
        raise HTTPException(413 if data else 422, "Upload a non-empty file within the format size limit.")
    digest = hashlib.sha256(f"allowed-{PROFILE_VERSION}:".encode() + kind.encode() + data).hexdigest()
    latest_id = db.query(models.Resume.id).filter_by(user_id=current_user.id).order_by(
        models.Resume.uploaded_at.desc(),models.Resume.id.desc()).limit(1).correlate(None).scalar_subquery()
    # Project only preview fields. Raw/legacy columns never need to enter this response.
    R=models.Resume
    hit = db.query(R.id,R.candidate_name,R.skills,R.extracted_projects,R.coursework,
                   R.source_type,R.uploaded_at,latest_id.label("newest")).filter(
        R.user_id==current_user.id,R.content_hash==digest,R.profile_version==PROFILE_VERSION).first()
    if hit:
        preview=schemas.ResumeOut.model_validate(hit._mapping)
        preview.cached=True
        if hit.source_type=="pdf-ocr":preview.extraction_notes=["Local OCR used. Check spelling before continuing."]
        if hit.id != hit.newest:
            preview.uploaded_at=datetime.utcnow()
            db.query(R).filter_by(id=hit.id,user_id=current_user.id).update(
                {R.uploaded_at:preview.uploaded_at},synchronize_session=False)
            db.commit()
        return preview
    try:
        parsed = await asyncio.wait_for(run_in_threadpool(_parse_upload, data, file.filename, file.content_type), 180)
    except asyncio.TimeoutError:
        raise HTTPException(504, "Extraction timed out. Try a text PDF or TXT file.")
    if not any(parsed[k] for k in ("candidate_name","skill_names","projects","coursework")):
        raise HTTPException(422, "No readable professional details found.")
    resume = models.Resume(
        content_hash=digest,
        user_id=current_user.id,
        candidate_name=parsed["candidate_name"],
        profile_version=PROFILE_VERSION,
        coursework=parsed["coursework"],
        filename="",
        extracted_text="",
        skills=parsed["skill_names"],
        skill_data=parsed["skills"],
        extracted_projects=parsed["projects"],
        source_type=parsed.get("source_type"),
    )
    db.add(resume)
    db.flush()
    resume.extraction_notes = parsed.get("notes", [])
    # Snapshot before commit to avoid reloading all resume fields.
    result=schemas.ResumeOut.model_validate(resume)
    db.commit()
    return result


@app.get("/api/resume/latest", response_model=Optional[schemas.ResumeOut])
def get_latest_resume_data(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    latest = _get_latest_resume(db, current_user.id)
    return latest


# ---------------------------------------------------------------------------
# Career Path Recommendation & Skill Gap Analysis
# ---------------------------------------------------------------------------

def _roadmap_history(db, user_id, role):
    """Read scores only. Never mix accounts, unfinished sessions or other HR roles."""
    from sqlalchemy import func
    S, Q, A = models.InterviewSession, models.Question, models.Answer
    titles = {k: b["title"] for k, b in resume_parser.ROLE_BENCHMARKS.items()}
    title = titles.get(role.strip().lower(), role.strip())
    roles = {title.lower(), *(k for k,v in titles.items() if v == title)}
    history = []
    for mode in ("hr", "technical"):
        recent = db.query(S.id).filter_by(user_id=user_id, status="completed", mode=mode)
        if mode == "hr":
            recent = recent.filter(func.lower(S.role).in_(roles))
        recent = recent.order_by(S.created_at.desc(), S.id.desc()).limit(3)
        pairs = db.query(Q.topic, A.score).join(A, A.question_id == Q.id).filter(
            Q.session_id.in_(recent), Q.topic.isnot(None))
        history.extend((_roadmap_topic(topic), score) for topic, score in pairs)
    return history


@app.post("/api/career-path/analyze", response_model=schemas.CareerPathResponse)
async def analyze_career(
    target_role: str = Form(...),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    candidate_name = current_user.name
    experienced = False
    skills = []
    projects = []

    if file is not None and file.filename:
        resume = await upload_resume(file, db, current_user)
        candidate_name = resume.candidate_name
        skills = resume.skills
        projects = [p.model_dump() for p in resume.extracted_projects]
    else:
        # Look for existing uploaded resume
        latest = _get_latest_resume(db, current_user.id)
        if latest:
            candidate_name = latest.candidate_name or current_user.name
            experienced = bool(latest.experience)
            skills = latest.skills or []
            projects = [{"title":p["title"]} for p in latest.extracted_projects or []]

    result = await run_in_threadpool(
        resume_parser.analyze_career_path,
        resume_skills=skills,
        target_role=target_role,
        candidate_name=candidate_name,
        projects=projects, experienced=experienced,
        history=_roadmap_history(db, current_user.id, target_role),
    )
    return result


@app.post("/api/career-path/download-pdf")
async def download_career_pdf(
    payload: schemas.CareerPathResponse,
    current_user: models.User = Depends(get_current_user),
):
    filepath = pdf_report.generate_career_roadmap_pdf(payload.dict())
    clean_role = payload.target_role.replace(" ", "_")
    return FileResponse(filepath, media_type="application/pdf", filename=f"InterviewIQ_Career_Roadmap_{clean_role}.pdf")


# ---------------------------------------------------------------------------
# Interview Flow (HR Mode & Technical Coding Mode)
# ---------------------------------------------------------------------------

@app.post("/api/interview/start", response_model=schemas.SessionOut)
def start_interview(
    payload: schemas.TechnicalStart | schemas.StartInterviewRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    mode = payload.mode
    difficulty = payload.difficulty or "medium"
    num_questions = payload.num_questions
    if mode == "technical":
        if not 1 <= num_questions <= coding_limits()[difficulty]:
            raise HTTPException(422, "Choose a count within the available difficulty pool.")
        # Absence on the existing NOT NULL role column. Never used for selection.
        role = company = role_type = ""
    else:
        if not payload.role.strip() or any(c in payload.role+(payload.company or "") for c in "<>\r\n") or len(payload.role)>70 or len(payload.company or "")>70:
            raise HTTPException(422, "Enter a valid role and company (up to 70 characters).")
        if difficulty not in ("easy","medium","hard") or num_questions not in (5,8,10):
            raise HTTPException(422, "Invalid interview settings.")
        role = payload.role.strip()
        company = (payload.company or "").strip() or "General"

        role_type = hr_flow.role_info(role).get("category","General")

    candidate_name = current_user.name
    skills = []
    projects = []
    coursework = []

    if mode == "hr" and payload.use_resume:
        latest = (db.query(models.Resume).filter_by(id=payload.resume_id,user_id=current_user.id,profile_version=PROFILE_VERSION).first()
                  if payload.resume_id else _get_latest_resume(db, current_user.id))
        if not latest and payload.resume_id:
            raise HTTPException(404,"Upload your resume again.")
        if latest:
            candidate_name = latest.candidate_name or current_user.name
            skills = latest.skills or []
            projects = latest.extracted_projects or []
            coursework = latest.coursework or []
            if payload.review is not None:
                review=payload.review
                def checked(values):
                    if len(values)>250 or any(len(x)>130 or resume_parser.private(x) for x in values):
                        raise HTTPException(422,"Please remove personal or academic details from your corrections.")
                    return [v.strip() for v in values if v.strip()]
                name=review.candidate_name.strip()
                if name and not resume_parser.valid_name(name):
                    raise HTTPException(422,"Please check your full name or leave it empty.")
                candidate_name=name or current_user.name
                skills=list(dict.fromkeys(checked(review.skills)))
                coursework=list(dict.fromkeys(checked(review.coursework))) if coursework else []
                checked(review.projects)
                projects=[dict(projects[i] if i<len(projects) else {},title=value.strip())
                          for i,value in enumerate(review.projects) if value.strip()]

    session = models.InterviewSession(
        user_id=current_user.id,
        company=company, role=role, role_type=role_type,
        candidate_name=candidate_name,
        difficulty=difficulty,
        mode=mode,
        num_questions=num_questions,
        status="in_progress",
        resume_skills_snapshot=skills,
        projects_snapshot=projects,
        coursework_snapshot=coursework,
    )
    if mode == "technical":
        generated_questions = ai_engine.generate_interview_questions(
            mode=mode, difficulty=difficulty, num_questions=num_questions
        )
    else:
        try:
            session.hr_plan = hr_flow.plan(session)
        except ValueError:
            raise HTTPException(422, "Could not build distinct questions. Check role or resume fields.")
        generated_questions = session.hr_plan[:1]
    db.add(session)
    db.flush()
    for idx, q in enumerate(generated_questions):
        db.add(models.Question(
            session_id=session.id,
            text=q["text"],
            topic=q.get("topic", "General"),
            difficulty=q.get("difficulty",difficulty) if mode=="technical" else difficulty,
            order_index=idx,
            stage=q.get("stage", mode),
            problem_details=q.get("problem_details")
        ))

    db.commit()
    db.refresh(session)
    out=schemas.SessionOut.model_validate(session)
    if mode=="technical":
        for q in out.questions:
            if q.problem_details:
                excluded={"exec_spec"}
                if coach_policy()=="strict":excluded.update({"hints","optimal_complexity"})
                q.problem_details={k:v for k,v in q.problem_details.items() if k not in excluded}
    if mode=="hr":
        out.overall_score=None
    return out


def _owned_session(db: Session, session_id: int, user: models.User) -> models.InterviewSession:
    session = db.query(models.InterviewSession).filter(models.InterviewSession.id == session_id).first()
    if not session or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


def _locked_hr(db, sid, user):
    # Serialize writers across SQLite connections (also takes a row lock on PostgreSQL).
    model=models.InterviewSession
    db.query(model).filter_by(id=sid,user_id=user.id,mode="hr").update(
        {model.status:model.status},synchronize_session=False)
    db.expire_all()
    return _owned_session(db,sid,user)


def _ordered(db,sid):
    return db.query(models.Question).options(selectinload(models.Question.answer)).filter_by(
        session_id=sid).order_by(models.Question.order_index).populate_existing().all()


@app.post("/api/interview/{session_id}/next", response_model=schemas.NextQuestionOut)
def next_hr_question(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = _locked_hr(db,session_id,current_user)
    if session.mode!="hr" or session.status!="in_progress":
        raise HTTPException(409,"This interview is not active.")
    total = session.num_questions
    questions = _ordered(db,session_id)
    pending = next((q for q in questions if q.answer is None), None)
    if pending is not None:
        return {"message": "Current question.", "question": pending, "is_complete": False,
                "asked": len(questions), "total": total, "source": None}

    if len(questions) >= total:
        return {"message": "All questions answered.", "question": None, "is_complete": True,
                "asked": len(questions), "total": total, "source": None}

    nxt=hr_flow.next_item(session,questions)
    new_q = models.Question(
        session_id=session.id, text=nxt["text"], topic=nxt.get("topic", "AI Interview Mode"),
        difficulty=session.difficulty, order_index=len(questions), stage="hr",
    )
    db.add(new_q)
    db.commit()
    db.refresh(new_q)
    return {"message": "Next question.", "question": new_q, "is_complete": False,
            "asked": len(questions) + 1, "total": total, "source": nxt.get("source")}


@app.get("/api/interview/runtimes")
def coding_runtimes(current_user: models.User = Depends(get_current_user)):
    return dict(languages=code_executor.capabilities(),coach=coach_policy())

def coach_policy():
    return {"strict":"strict","practice":"practice"}.get(os.getenv("IQ_COACH_MODE"),"guided")

_coding_locks=[threading.Lock() for _ in range(97)]
_recent={}
def _coding_input(question,payload):
    if question.stage!="coding" or not question.problem_details:
        raise HTTPException(422,"Select a coding challenge.")
    lang=(payload.code_language or "python").lower()
    code=payload.code_submission or ""
    if lang not in code_executor.INSTALL or not code.strip() or len(code)>32000:
        raise HTTPException(422,"Select a supported language and enter 1 to 32000 characters.")
    return lang,code,question.problem_details

def _run(qid,lang,code,problem,submit=False):
    raw=code_executor.run_test_cases(code,problem.get("exec_spec") or {},lang,submit)
    if not raw["total"]:raise HTTPException(503,raw["error"])
    samples=raw["details"]
    passed=sum(d["passed"] for d in samples)
    if len(_recent)>=64:_recent.pop(next(iter(_recent),None),None)
    _recent[qid]=(lang,hashlib.sha256(code.encode()).digest(),
                  dict(total=len(samples),passed=passed,details=samples,all_passed=passed==len(samples)))
    est=coding_analysis.estimate(code,lang,problem.get("optimal_complexity") if submit or coach_policy()!="strict" else None)
    for k in ("time_complexity","space_complexity"):est[k]+=" (estimated)"
    return dict(**est,execution_result=raw,analysis_mode=lang+"_execution",issues=[])

@app.post("/api/interview/analyze-code")
def analyze_code_endpoint(payload: schemas.CodeAnalysisRequest,db: Session=Depends(get_db),
                          current_user: models.User=Depends(get_current_user)):
    q=db.get(models.Question,payload.question_id)
    if not q:raise HTTPException(404,"Question not found.")
    session=_owned_session(db,q.session_id,current_user)
    if session.status!="in_progress" or q.answer:
        raise HTTPException(409,"This challenge is closed.")
    lang,code,problem=_coding_input(q,payload)
    if not code_executor.capabilities()[lang]["available"]:
        estimate=coding_analysis.estimate(code,lang,problem.get("optimal_complexity") if coach_policy()!="strict" else None)
        return dict(**estimate,analysis_mode="estimate_only",execution_result=None,
                    error=code_executor.capabilities()[lang]["message"])
    lock=_coding_locks[q.id%len(_coding_locks)]
    if not lock.acquire(False):raise HTTPException(409,"A challenge request is already running.")
    try:return _run(q.id,lang,code,problem)
    finally:lock.release()


@app.post("/api/interview/coach", response_model=schemas.CoachResponse)
def coding_coach(
    payload: schemas.CoachRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    message = (payload.message or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Please type a question for the coach.")
    if len(message) > 500:
        raise HTTPException(status_code=400, detail="Please keep your message under 500 characters.")

    question = db.query(models.Question).filter(models.Question.id == payload.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")
    session = _owned_session(db, question.session_id, current_user)
    problem = question.problem_details
    if session.mode != "technical" or not problem:
        raise HTTPException(status_code=400, detail="The coach is only available for coding problems in the technical round.")

    policy=coach_policy()
    if policy=="strict" or session.status!="in_progress" or question.answer:
        raise HTTPException(403,"Coaching is unavailable for this assessment or submitted answer.")
    lang=(payload.code_language or "python").lower()
    code=payload.code_submission or ""
    if lang not in code_executor.INSTALL or len(code)>32000:
        raise HTTPException(422,"Check the selected language and code length.")
    history=[dict(role=h.role,content=h.content[:800]) for h in (payload.history or [])[-8:]]
    qid=question.id
    lock=_coding_locks[qid%len(_coding_locks)]
    if not lock.acquire(False):raise HTTPException(409,"This challenge is already processing a request.")
    try:
        if db.query(models.Answer).filter_by(question_id=qid).first():raise HTTPException(409,"Already submitted.")
        question.coach_used=1
        db.commit()
        visible={k:v for k,v in problem.items() if k!="exec_spec"}
        recent=_recent.get(qid)
        result=recent[2] if recent and recent[:2]==(lang,hashlib.sha256(code.encode()).digest()) else None
        return ai_engine.coach_reply(visible,message,history,code=code,language=lang,
                                     exec_result=result,practice=policy=="practice")
    finally:lock.release()


@app.post("/api/interview/answer", response_model=schemas.AnswerFeedbackOut | schemas.SavedAnswer)
def submit_answer(
    payload: schemas.SubmitAnswerRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    question = db.query(models.Question).filter(models.Question.id == payload.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")

    session = db.query(models.InterviewSession).filter(models.InterviewSession.id == question.session_id).first()
    if session.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized for this session.")

    if session.mode=="hr":
        answer=(payload.answer_text or "").strip()
        if not answer or len(answer)>12000 or payload.code_submission:
            raise HTTPException(422,"Use a non-empty answer of up to 12000 characters.")
        session=_locked_hr(db,session.id,current_user)
        if session.status!="in_progress":
            raise HTTPException(409,"Interview already ended.")
        questions=_ordered(db,session.id)
        if question.answer:
            if question.answer.answer_text!=answer:
                raise HTTPException(409,"This question has already been answered.")
        elif questions[-1].id!=question.id:
            raise HTTPException(409,"Answer the current question.")
        else:
            db.add(models.Answer(question_id=question.id,answer_text=answer))
            db.commit()
        return {"question_id":payload.question_id,"saved":True}

    if question.stage=="coding":
        lang,code,problem=_coding_input(question,payload)
        qid=question.id
        with _coding_locks[qid%len(_coding_locks)]:
            db.expire_all()
            existing=db.query(models.Answer).filter_by(question_id=qid).first()
            if existing:
                if existing.code_submission==code and existing.code_language==lang and existing.coding_result:
                    return existing.coding_result
                raise HTTPException(409,"Already submitted. Start a new practice session to try again.")
            if session.status!="in_progress":raise HTTPException(409,"Interview closed.")
            output=_run(qid,lang,code,problem,True)
            raw=output["execution_result"]
            passed,total=raw["passed"],raw["total"]
            # Serialize the short persistence step across workers as well.
            db.query(models.Question).filter_by(id=qid).update({models.Question.id:qid},synchronize_session=False)
            db.refresh(question)
            if db.query(models.Answer).filter_by(question_id=qid).first():
                raise HTTPException(409,"Already submitted.")
            db.refresh(session)
            if session.status!="in_progress":raise HTTPException(409,"Interview closed.")
            assisted=bool(question.coach_used)
            feedback=f"Passed {passed}/{total} tests. "+raw["status"]+(". Coach assisted." if assisted else ". No Coach requests recorded.")
            output.update(question_id=qid,score=round(10*passed/total,1),feedback=feedback,
                strengths=f"{passed} correct results",assisted=assisted,test_results=raw["details"])
            db.add(models.Answer(question_id=qid,answer_text=code,code_submission=code,code_language=lang,
                coding_result=output,**{k:output[k] for k in ("score","feedback","strengths","improvement_tip","time_complexity","space_complexity")}))
            db.commit()
            return output

    raise HTTPException(422,"Unknown question stage.")


def _roadmap_topic(topic: str) -> str:
    """Adaptive HR questions are labelled 'Follow-up: X' / 'Deep-Dive: X'; for scoring and the
    roadmap they count towards topic X itself."""
    import re as _re
    return _re.sub(r"^(?:follow-up|deep-dive):\s*", "", topic or "General", flags=_re.IGNORECASE).strip() or "General"


@app.post("/api/interview/{session_id}/complete", response_model=schemas.SessionResultOut)
def complete_interview(
    session_id: int,
    early: bool = False,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = db.query(models.InterviewSession).filter(models.InterviewSession.id == session_id).first()
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found.")

    if session.mode=="hr":
        session=_locked_hr(db,session_id,current_user)
        if session.final_report:
            return session.final_report
        if session.status!="in_progress":
            raise HTTPException(409,"This historical interview is already closed.")
        questions=_ordered(db,session.id)
        answered=[q for q in questions if q.answer and (q.answer.answer_text or "").strip()]
        full=len(answered)==session.num_questions
        if not full and not early:
            raise HTTPException(409,"Confirm End Interview to finish early.")
        items=[]
        scores=defaultdict(list)
        dimensions=defaultdict(list)
        for q in answered:
            item=hr_flow.review(q,session)
            items.append(item)
            for field in ("score","feedback","strengths","improvement_tip"):
                setattr(q.answer,field,item[field])
            scores[_roadmap_topic(q.topic)].append(item["score"])
            for label,value in item["dimensions"].items():
                dimensions[label].append(value)
        def means(groups):
            return {k:round(sum(v)/len(v),1) for k,v in groups.items()}
        breakdown=means(scores)
        session.overall_score=round(sum(x["score"] for x in items)/len(items),1) if items else None
        session.status="completed" if full else "ended_early"
        report=dict(session_id=session.id,mode="hr",role=session.role,company=session.company,
            candidate_name=session.candidate_name,overall_score=session.overall_score,status=session.status,
            asked=len(questions),answered=len(items),planned=session.num_questions,dimensions=means(dimensions),
            criteria=hr_flow.CRITERIA,answers=items,topic_breakdown=breakdown,
            weak_topics=[k for k,v in breakdown.items() if v<6.5],
            roadmap=ai_engine.build_roadmap(breakdown, "hr", role=session.role, skills=session.resume_skills_snapshot) if items else [])
        if items:
            import roadmap as plans
            previous = _pdf_history(db, session, details=True)
            plans.personalize(report["roadmap"], items, {
                "role": session.role, "company": session.company,
                "resume_skills_snapshot": session.resume_skills_snapshot,
            }, [h[2] for h in previous])
        session.final_report=report
        db.commit()
        return report

    questions = db.query(models.Question).filter(models.Question.session_id == session_id).all()

    topic_scores = defaultdict(list)
    answers_out = []
    all_scores = []

    for q in questions:
        ans = db.query(models.Answer).filter(models.Answer.question_id == q.id).first()
        if not ans:
            raise HTTPException(409,"Submit every challenge before completing the coding interview.")
        score = ans.score
        all_scores.append(score)
        topic_scores[_roadmap_topic(q.topic)].append(score)
        answers_out.append({
            "question": q.problem_details.get("title", q.text) if q.problem_details else q.text,
            "topic": q.topic,
            "answer": ans.answer_text if ans else "",
            "code_submission": ans.code_submission if ans else None,
            "code_language": ans.code_language if ans else None,
            "time_complexity": ans.time_complexity if ans else None,
            "space_complexity": ans.space_complexity if ans else None,
            "score": score,
            "feedback": ans.feedback if ans else "Not answered.",
        })

    topic_breakdown = {t: round(sum(s) / len(s), 1) for t, s in topic_scores.items()}
    overall = round(sum(all_scores) / len(all_scores), 1) if all_scores else 0.0

    session.overall_score = overall
    session.status = "completed"
    db.commit()

    roadmap = ai_engine.build_roadmap(topic_breakdown, mode=session.mode)
    weak_topics = [t for t, s in topic_breakdown.items() if s < 6.5]

    return {
        "session_id": session.id,
        "mode": session.mode,
        "role": session.role,
        "company": session.company,
        "candidate_name": session.candidate_name,
        "overall_score": overall,
        "topic_breakdown": topic_breakdown,
        "weak_topics": weak_topics,
        "roadmap": roadmap,
        "answers": answers_out,
    }


def _pdf_history(db, session, details=False):
    """Only earlier, completed, comparable AI interviews from this account."""
    from sqlalchemy import func, or_, and_
    S = models.InterviewSession
    if session.mode != "hr" or session.status != "completed" or not session.created_at or not (session.role or "").strip():
        return []
    columns = [S.created_at, S.overall_score]
    if details:
        columns.extend([S.final_report["topic_breakdown"], S.final_report["dimensions"]])
    matches = (db.query(*columns)
            .filter(S.user_id == session.user_id, S.mode == "hr", S.status == "completed",
                    S.overall_score.isnot(None), S.difficulty == session.difficulty,
                    S.num_questions == session.num_questions,
                    func.lower(func.trim(S.role)) == session.role.strip().lower(),
                    or_(S.created_at < session.created_at,
                        and_(S.created_at == session.created_at, S.id < session.id)))
            .order_by(S.created_at.desc(), S.id.desc()).limit(3).all())
    if not details:
        return matches
    return [(dt, score, {"topic_breakdown": topics or {}, "dimensions": dims or {}})
            for dt, score, topics, dims in matches]


@app.get("/api/interview/{session_id}/roadmap-pdf")
def download_interview_pdf(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = db.query(models.InterviewSession).filter(models.InterviewSession.id == session_id).first()
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found.")
    if session.status not in ("completed","ended_early") or session.overall_score is None:
        raise HTTPException(status_code=400, detail="Please finish the interview before downloading the report.")

    from sqlalchemy.orm import joinedload
    saved = session.final_report or {}
    use_saved = session.mode == "hr" and "answers" in saved and saved.get("topic_breakdown")
    if session.mode != "hr":
        questions = db.query(models.Question).filter(models.Question.session_id == session_id).all()
    elif use_saved and session.status=="completed":
        questions = []
    else:
        questions = (db.query(models.Question).options(joinedload(models.Question.answer))
            .filter(models.Question.session_id == session_id)
            .order_by(models.Question.order_index, models.Question.id).all())
    history = _pdf_history(db, session, details=True)
    topic_scores = defaultdict(list)
    answers_out = []
    unanswered = []

    for q in questions:
        ans = q.answer
        if session.mode=="hr" and (ans is None or ans.score is None or not (ans.answer_text or "").strip()):
            unanswered.append({"question": q.text, "topic": q.topic})
            continue
        score = ans.score if ans else 0.0
        topic_scores[_roadmap_topic(q.topic)].append(score)
        answers_out.append({
            "question": q.problem_details.get("title", q.text) if q.problem_details else q.text,
            "topic": q.topic,
            "answer": ans.answer_text if ans else "",
            "code_submission": ans.code_submission if ans else None,
            "code_language": ans.code_language if ans else None,
            "time_complexity": ans.time_complexity if ans else None,
            "space_complexity": ans.space_complexity if ans else None,
            "score": score,
            "feedback": ans.feedback if ans else "Not answered.",
        })

    topic_breakdown = {t: round(sum(s) / len(s), 1) for t, s in topic_scores.items()}
    if session.final_report:
        answers_out = saved.get("answers", answers_out)
        roadmap = saved.get("roadmap") or []
        topic_breakdown = saved.get("topic_breakdown") or topic_breakdown
    else:
        roadmap = ai_engine.build_roadmap(topic_breakdown, mode=session.mode)
    if session.mode == "hr" and not answers_out and not topic_breakdown:
        raise HTTPException(status_code=400, detail="No scored answers are available for this report.")
    if session.mode == "hr" and unanswered:
        saved = {**saved,"unanswered":unanswered}
    filepath = pdf_report.generate_interview_report_pdf(
        session_info={
            "id": session.id,
            "report": saved or session.final_report,
            "history": [(dt, score) for dt, score, _ in history],
            "history_details": [details for _, _, details in history],
            "resume_skills_snapshot": session.resume_skills_snapshot,
            "created_at": session.created_at,
            "status": session.status,
            "planned": session.num_questions,
            "role": session.role,
            "company": session.company,
            "mode": session.mode,
            "difficulty": session.difficulty,
            "candidate_name": session.candidate_name or current_user.name
        },
        overall_score=session.overall_score,
        topic_breakdown=topic_breakdown,
        roadmap=roadmap,
        answers=answers_out,
    )
    return FileResponse(filepath, media_type="application/pdf", filename=f"InterviewIQ_Report_Session_{session.id}.pdf")


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.get("/api/interview/{session_id}/report")
def saved_report(session_id:int,db:Session=Depends(get_db),current_user:models.User=Depends(get_current_user)):
    report=_owned_session(db,session_id,current_user).final_report
    if not report:
        raise HTTPException(404,"No saved final report.")
    return report


@app.get("/api/dashboard", response_model=schemas.DashboardOut)
def dashboard(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    sessions = (
        db.query(models.InterviewSession)
        .filter(models.InterviewSession.user_id == current_user.id, models.InterviewSession.status.in_(("completed","ended_early")))
        .options(selectinload(models.InterviewSession.questions).selectinload(models.Question.answer))
        .order_by(models.InterviewSession.created_at.desc())
        .all()
    )

    if not sessions:
        return {
            "total_sessions": 0,
            "average_score": 0.0,
            "topic_progress": {},
            "recent_sessions": [],
            "strongest_topic": None,
            "weakest_topic": None,
        }

    topic_scores = defaultdict(list)
    for s in sessions:
        for q in s.questions:
            if q.answer:
                topic_scores[q.topic].append(q.answer.score)

    topic_progress = {t: round(sum(v) / len(v), 1) for t, v in topic_scores.items()}
    graded=[s.overall_score for s in sessions if s.overall_score is not None]
    avg_score = round(sum(graded)/len(graded),1) if graded else 0.0

    strongest = max(topic_progress, key=topic_progress.get) if topic_progress else None
    weakest = min(topic_progress, key=topic_progress.get) if topic_progress else None

    recent = [
        {
            "id": s.id,
            "role": s.role,
            "company": s.company,
            "mode": s.mode,
            "score": s.overall_score,
            "status": s.status,
            "has_report": bool(s.final_report),
            "date": s.created_at.strftime("%Y-%m-%d"),
        }
        for s in sessions
    ]

    return {
        "total_sessions": len(sessions),
        "average_score": avg_score,
        "graded_sessions": len(graded),
        "topic_progress": topic_progress,
        "recent_sessions": recent,
        "strongest_topic": strongest,
        "weakest_topic": weakest,
    }


# ---------------------------------------------------------------------------
# Serve the frontend
# ---------------------------------------------------------------------------

FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
@app.post("/api/practice/structures")
def practice_structures(payload: practice.Session, current_user: models.User = Depends(get_current_user)):
    return practice.practice(payload)


@app.post("/api/practice/topics")
def practice_topics(payload: topic_practice.Request, current_user: models.User = Depends(get_current_user)):
    return topic_practice.respond(payload)


class PublicFrontend(StaticFiles):
    def lookup_path(self, path):
        # Only public assets in this SPA belong on the static route.
        if os.path.normpath(path) not in (".", "", "index.html", "manifest.json", "sw.js", "icon.svg", "hr.js", "technical.js"):
            return "", None
        return super().lookup_path(path)


app.mount("/", PublicFrontend(directory=FRONTEND_DIR, html=True), name="frontend")

