from collections import defaultdict
from typing import Optional, Dict, Any
import secrets
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

import models
import schemas
import ai_engine
import resume_parser
import code_executor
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
    allow_origins=["*"],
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
    if not sent:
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

@app.get("/api/roles")
def get_roles_list():
    roles_data = resume_parser.get_supported_roles()
    return {
        "roles": [r["title"] for r in roles_data],
        "roles_detailed": roles_data,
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

def _get_latest_resume(db: Session, user_id: int) -> Optional[models.Resume]:
    return (
        db.query(models.Resume)
        .filter(models.Resume.user_id == user_id)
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
        "always": ["PDF", "DOCX", "TXT"],
        "ocr_installed": iu.find_spec("rapidocr_onnxruntime") is not None,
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
    file_bytes = await file.read()
    # Reading (OCR / speech-to-text / AI) can take a while, so it runs in a worker thread and the
    # server stays responsive for everyone else in the meantime.
    parsed = await run_in_threadpool(_parse_upload, file_bytes, file.filename, file.content_type)

    resume = models.Resume(
        user_id=current_user.id,
        candidate_name=parsed["candidate_name"] if parsed["candidate_name"] != "Candidate" else current_user.name,
        filename=file.filename,
        extracted_text=parsed["extracted_text"],
        skills=parsed["skill_names"],
        skill_data=parsed["skills"],
        extracted_projects=parsed["projects"],
        education=parsed.get("education", []),
        experience=parsed.get("experience", []),
        source_type=parsed.get("source_type"),
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    resume.text_preview = parsed["extracted_text"][:700]
    resume.extraction_notes = parsed.get("notes", [])
    return resume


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

@app.post("/api/career-path/analyze", response_model=schemas.CareerPathResponse)
async def analyze_career(
    target_role: str = Form(...),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    candidate_name = current_user.name
    skills = []
    projects = []

    if file is not None and file.filename:
        file_bytes = await file.read()
        parsed = await run_in_threadpool(_parse_upload, file_bytes, file.filename, file.content_type)
        candidate_name = parsed["candidate_name"] if parsed["candidate_name"] != "Candidate" else current_user.name
        skills = parsed["skill_names"]
        projects = parsed["projects"]

        # Save resume for future sessions
        resume = models.Resume(
            user_id=current_user.id,
            candidate_name=candidate_name,
            filename=file.filename,
            extracted_text=parsed["extracted_text"],
            skills=parsed["skill_names"],
            skill_data=parsed["skills"],
            extracted_projects=parsed["projects"],
            education=parsed.get("education", []),
            experience=parsed.get("experience", []),
            source_type=parsed.get("source_type"),
        )
        db.add(resume)
        db.commit()
    else:
        # Look for existing uploaded resume
        latest = _get_latest_resume(db, current_user.id)
        if latest:
            candidate_name = latest.candidate_name or current_user.name
            skills = latest.skills or []
            projects = latest.extracted_projects or []

    result = resume_parser.analyze_career_path(
        resume_skills=skills,
        target_role=target_role,
        candidate_name=candidate_name,
        projects=projects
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
    payload: schemas.StartInterviewRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    mode = payload.mode if payload.mode in ("hr", "technical") else "hr"
    difficulty = payload.difficulty or "medium"
    num_questions = payload.num_questions or 5

    candidate_name = current_user.name
    skills = []
    projects = []
    education = []
    experience = []

    if payload.use_resume:
        latest = _get_latest_resume(db, current_user.id)
        if latest:
            candidate_name = latest.candidate_name or current_user.name
            skills = latest.skills or []
            projects = latest.extracted_projects or []
            education = latest.education or []
            experience = latest.experience or []

    session = models.InterviewSession(
        user_id=current_user.id,
        company=payload.company or "General",
        role=payload.role,
        role_type=payload.role_type or "Software Engineering",
        candidate_name=candidate_name,
        difficulty=difficulty,
        mode=mode,
        num_questions=num_questions,
        status="in_progress",
        resume_skills_snapshot=skills,
        projects_snapshot=projects,
        education_snapshot=education,
        experience_snapshot=experience,
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    # Technical mode: the coding problems are fixed up-front.
    # HR mode: ADAPTIVE -- only the opening question is created now; every later question is generated
    # by POST /api/interview/{id}/next from the role, the resume and the candidate's previous answers.
    if mode == "technical":
        generated_questions = ai_engine.generate_interview_questions(
            mode=mode, role=payload.role, difficulty=difficulty, num_questions=num_questions,
            skills=skills, projects=projects, candidate_name=candidate_name
        )
    else:
        first = ai_engine.generate_next_hr_question(
            role=payload.role, difficulty=difficulty, candidate_name=candidate_name,
            skills=skills, projects=projects, experience=experience, education=education,
            history=[], total=num_questions
        )
        generated_questions = [{"text": first["text"], "topic": first["topic"], "stage": "hr", "problem_details": None}]

    for idx, q in enumerate(generated_questions):
        db.add(models.Question(
            session_id=session.id,
            text=q["text"],
            topic=q.get("topic", "General"),
            difficulty=difficulty,
            order_index=idx,
            stage=q.get("stage", mode),
            problem_details=q.get("problem_details")
        ))

    db.commit()
    db.refresh(session)
    return session


def _owned_session(db: Session, session_id: int, user: models.User) -> models.InterviewSession:
    session = db.query(models.InterviewSession).filter(models.InterviewSession.id == session_id).first()
    if not session or session.user_id != user.id:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


@app.post("/api/interview/{session_id}/next", response_model=schemas.NextQuestionOut)
def next_hr_question(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """ADAPTIVE HR INTERVIEW: generates the next question from the role, the resume details and
    everything the candidate has answered so far (Ollama / online model when available, otherwise
    the built-in adaptive rules). Safe to call twice -- if a question is still waiting for an
    answer it is returned instead of creating another one (this is what makes prefetching safe)."""
    session = _owned_session(db, session_id, current_user)
    if session.mode != "hr":
        raise HTTPException(status_code=400, detail="Adaptive questions are only used in HR mode.")

    total = session.num_questions or 5
    questions = (
        db.query(models.Question)
        .filter(models.Question.session_id == session_id)
        .order_by(models.Question.order_index)
        .all()
    )

    pending = next((q for q in questions if q.answer is None), None)
    if pending is not None:
        return {"message": "Current question.", "question": pending, "is_complete": False,
                "asked": len(questions), "total": total, "source": None}

    if len(questions) >= total:
        return {"message": "All questions answered.", "question": None, "is_complete": True,
                "asked": len(questions), "total": total, "source": None}

    history = [
        {"question": q.text, "topic": q.topic, "answer": q.answer.answer_text or "", "score": q.answer.score}
        for q in questions
    ]
    nxt = ai_engine.generate_next_hr_question(
        role=session.role, difficulty=session.difficulty, candidate_name=session.candidate_name or current_user.name,
        skills=session.resume_skills_snapshot or [], projects=session.projects_snapshot or [],
        experience=session.experience_snapshot or [], education=session.education_snapshot or [],
        history=history, total=total,
    )
    new_q = models.Question(
        session_id=session.id, text=nxt["text"], topic=nxt.get("topic", "HR & Behavioral"),
        difficulty=session.difficulty, order_index=len(questions), stage="hr",
    )
    db.add(new_q)
    db.commit()
    db.refresh(new_q)
    return {"message": "Next question.", "question": new_q, "is_complete": False,
            "asked": len(questions) + 1, "total": total, "source": nxt.get("source")}


@app.post("/api/interview/analyze-code")
def analyze_code_endpoint(
    payload: schemas.CodeAnalysisRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """'Test Solution' button (technical mode): runs the Python test cases for real and asks the AI model
    (Ollama / online) to review the code. Nothing is saved -- this is a dry run before the final submit."""
    question = db.query(models.Question).filter(models.Question.id == payload.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found.")
    _owned_session(db, question.session_id, current_user)

    details = question.problem_details or {}
    title = details.get("title", question.text)
    description = details.get("description", question.text)
    lang = (payload.code_language or "python").lower()
    code = payload.code_submission or ""
    exec_spec = details.get("exec_spec")

    execution_result = None
    if exec_spec and lang == "python" and code.strip():
        raw = code_executor.run_test_cases(code, exec_spec)
        execution_result = {**raw, "details": [
            {**d, "note": ("Correct output." if d["passed"] else (d.get("error") or f"Expected {d.get('expected')!r}, got {d.get('actual')!r}."))}
            for d in raw.get("details", [])
        ]}

    analysis = ai_engine.analyze_code(title, description, code, lang, exec_result=execution_result,
                                      optimal_complexity=details.get("optimal_complexity"))
    out: Dict[str, Any] = {"execution_result": execution_result, "issues": []}
    if analysis:
        out.update({k: analysis[k] for k in ("correctness_analysis", "time_complexity", "space_complexity",
                                             "strengths", "improvement_tip", "issues")})
        out["analysis_mode"] = "python_execution+ai" if execution_result else "ai_static"
    else:
        rule = ai_engine._rule_based_code_eval(title, code, lang)
        out.update({"correctness_analysis": rule["feedback"], "time_complexity": rule["time_complexity"],
                    "space_complexity": rule["space_complexity"], "strengths": rule["strengths"],
                    "improvement_tip": rule["improvement_tip"]})
        out["analysis_mode"] = "python_execution" if execution_result else "rule_based"
    return out


@app.post("/api/interview/coach", response_model=schemas.CoachResponse)
def coding_coach(
    payload: schemas.CoachRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """DSA coach chat for the technical round. Explains the question and the LOGIC when asked, gives progressive
    hints, and never returns code (see ai_engine.coach_reply). Stateless: the browser sends the recent chat history."""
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

    code = (payload.code_submission or "")[:6000]
    lang = (payload.code_language or "python").lower()
    history = [{"role": h.role, "content": h.content} for h in (payload.history or [])[-8:]]

    # Real test results make "why is my code failing?" concrete. Only run when the candidate is actually asking about their code.
    exec_result = None
    exec_spec = problem.get("exec_spec")
    if ai_engine.classify_coach_intent(message) == "debug" and code.strip() and exec_spec and lang == "python":
        exec_result = code_executor.run_test_cases(code, exec_spec)

    return ai_engine.coach_reply(problem, message, history, code=code, language=lang, exec_result=exec_result)


@app.post("/api/interview/answer", response_model=schemas.AnswerFeedbackOut)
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

    if question.stage == "coding" or payload.code_submission:
        # Evaluate code submission
        prob_title = question.problem_details.get("title", question.text) if question.problem_details else question.text
        prob_desc = question.problem_details.get("description", "") if question.problem_details else question.text
        code_sub = payload.code_submission or payload.answer_text
        lang = payload.code_language or "python"
        exec_spec = question.problem_details.get("exec_spec") if question.problem_details else None

        optimal = question.problem_details.get("optimal_complexity") if question.problem_details else None
        exec_result = None
        if exec_spec and lang == "python":
            exec_result = code_executor.run_test_cases(code_sub, exec_spec)
            if not exec_result.get("total"):
                exec_result = None           # no tests configured -> review-only grading below

        if exec_result is not None:
            # Real execution-based grading (see code_executor.py): the score is DECIDED by whether the
            # code produces correct output on real test cases. The AI model (Ollama / online) only adds the
            # explanation, complexity and issues -- and is told the real test results, so it can't contradict them.
            passed, total = exec_result["passed"], exec_result["total"]
            correctness_score = round((passed / total) * 10, 1)

            test_results = []
            for d in exec_result["details"]:
                if d["passed"]:
                    note = "Correct output."
                elif d["error"]:
                    note = d["error"]
                else:
                    note = f"Expected {d['expected']!r}, got {d['actual']!r}."
                test_results.append({"test": f"Test Case {d['case']}", "passed": d["passed"], "note": note})

            analysis = ai_engine.analyze_code(prob_title, prob_desc, code_sub, lang,
                                              exec_result=exec_result, optimal_complexity=optimal)
            est = ai_engine.estimate_complexity_heuristic(code_sub)

            feedback = (f"Passed all {total} test case(s)." if exec_result["all_passed"]
                        else f"Passed {passed}/{total} test case(s) -- see the failing cases below.")
            if analysis and analysis["correctness_analysis"]:
                feedback += " " + analysis["correctness_analysis"]

            if exec_result["all_passed"]:
                det_strength, det_tip = "All provided test cases pass.", "Consider whether your solution meets the optimal time/space complexity."
            elif passed:
                det_strength, det_tip = f"{passed} of {total} test cases already pass.", "Trace the failing cases above by hand and fix the logic that handles them."
            else:
                det_strength, det_tip = "A solution structure is in place.", "Re-check your logic against the sample inputs; the failing cases above show what is expected."

            eval_result = {
                "score": correctness_score,
                "feedback": feedback.strip(),
                "strengths": (analysis or {}).get("strengths") or det_strength,
                "improvement_tip": (analysis or {}).get("improvement_tip") or det_tip,
                "time_complexity": (analysis or {}).get("time_complexity") or est["time"],
                "space_complexity": (analysis or {}).get("space_complexity") or est["space"],
                "test_results": test_results,
                "issues": (analysis or {}).get("issues", []),
                "analysis_mode": "python_execution+ai" if analysis else "python_execution",
            }
        else:
            # No runnable tests (non-Python language, or no test spec): the AI model reviews the code
            # (Ollama / online). Without any model, a clearly-labelled structural check is used instead.
            eval_result = ai_engine.evaluate_code_submission(
                problem_title=prob_title,
                problem_description=prob_desc,
                code_submission=code_sub,
                language=lang,
                optimal_complexity=optimal,
            )
            eval_result.setdefault("test_results", None)

        existing_answer = db.query(models.Answer).filter(models.Answer.question_id == question.id).first()
        if existing_answer:
            existing_answer.answer_text = payload.answer_text or code_sub
            existing_answer.code_submission = code_sub
            existing_answer.code_language = lang
            existing_answer.time_complexity = eval_result.get("time_complexity")
            existing_answer.space_complexity = eval_result.get("space_complexity")
            existing_answer.score = eval_result["score"]
            existing_answer.feedback = eval_result["feedback"]
            existing_answer.strengths = eval_result["strengths"]
            existing_answer.improvement_tip = eval_result["improvement_tip"]
        else:
            existing_answer = models.Answer(
                question_id=question.id,
                answer_text=payload.answer_text or code_sub,
                code_submission=code_sub,
                code_language=lang,
                time_complexity=eval_result.get("time_complexity"),
                space_complexity=eval_result.get("space_complexity"),
                score=eval_result["score"],
                feedback=eval_result["feedback"],
                strengths=eval_result["strengths"],
                improvement_tip=eval_result["improvement_tip"],
            )
            db.add(existing_answer)

        db.commit()

        return {
            "question_id": question.id,
            "score": eval_result["score"],
            "feedback": eval_result["feedback"],
            "strengths": eval_result["strengths"],
            "improvement_tip": eval_result["improvement_tip"],
            "time_complexity": eval_result.get("time_complexity"),
            "space_complexity": eval_result.get("space_complexity"),
            "test_results": eval_result.get("test_results"),
            "issues": eval_result.get("issues"),
            "analysis_mode": eval_result.get("analysis_mode"),
        }

    # Evaluate HR answer (the model also sees the role + a short resume summary for context)
    eval_result = ai_engine.evaluate_hr_answer(
        question_text=question.text,
        answer_text=payload.answer_text,
        topic=question.topic,
        role=session.role,
        resume_brief=ai_engine._resume_brief(
            session.resume_skills_snapshot or [], session.projects_snapshot or [],
            session.experience_snapshot or [], session.education_snapshot or []),
    )

    existing_answer = db.query(models.Answer).filter(models.Answer.question_id == question.id).first()
    if existing_answer:
        existing_answer.answer_text = payload.answer_text
        existing_answer.score = eval_result["score"]
        existing_answer.feedback = eval_result["feedback"]
        existing_answer.strengths = eval_result["strengths"]
        existing_answer.improvement_tip = eval_result["improvement_tip"]
    else:
        existing_answer = models.Answer(
            question_id=question.id,
            answer_text=payload.answer_text,
            score=eval_result["score"],
            feedback=eval_result["feedback"],
            strengths=eval_result["strengths"],
            improvement_tip=eval_result["improvement_tip"],
        )
        db.add(existing_answer)

    db.commit()

    return {
        "question_id": question.id,
        "score": eval_result["score"],
        "feedback": eval_result["feedback"],
        "strengths": eval_result["strengths"],
        "improvement_tip": eval_result["improvement_tip"],
        "time_complexity": None,
        "space_complexity": None,
        "test_results": None
    }


def _roadmap_topic(topic: str) -> str:
    """Adaptive HR questions are labelled 'Follow-up: X' / 'Deep-Dive: X'; for scoring and the
    roadmap they count towards topic X itself."""
    import re as _re
    return _re.sub(r"^(?:follow-up|deep-dive):\s*", "", topic or "General", flags=_re.IGNORECASE).strip() or "General"


@app.post("/api/interview/{session_id}/complete", response_model=schemas.SessionResultOut)
def complete_interview(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = db.query(models.InterviewSession).filter(models.InterviewSession.id == session_id).first()
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found.")

    questions = db.query(models.Question).filter(models.Question.session_id == session_id).all()

    topic_scores = defaultdict(list)
    answers_out = []
    all_scores = []

    for q in questions:
        ans = db.query(models.Answer).filter(models.Answer.question_id == q.id).first()
        score = ans.score if ans else 0.0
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


@app.get("/api/interview/{session_id}/roadmap-pdf")
def download_interview_pdf(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    session = db.query(models.InterviewSession).filter(models.InterviewSession.id == session_id).first()
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Session not found.")
    if session.status != "completed":
        raise HTTPException(status_code=400, detail="Please finish the interview before downloading the report.")

    questions = db.query(models.Question).filter(models.Question.session_id == session_id).all()
    topic_scores = defaultdict(list)
    answers_out = []

    for q in questions:
        ans = q.answer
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
    roadmap = ai_engine.build_roadmap(topic_breakdown, mode=session.mode)

    filepath = pdf_report.generate_interview_report_pdf(
        session_info={
            "id": session.id,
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

@app.get("/api/dashboard", response_model=schemas.DashboardOut)
def dashboard(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    sessions = (
        db.query(models.InterviewSession)
        .filter(models.InterviewSession.user_id == current_user.id, models.InterviewSession.status == "completed")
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
    avg_score = round(sum(s.overall_score for s in sessions) / len(sessions), 1)

    strongest = max(topic_progress, key=topic_progress.get) if topic_progress else None
    weakest = min(topic_progress, key=topic_progress.get) if topic_progress else None

    recent = [
        {
            "id": s.id,
            "role": s.role,
            "company": s.company,
            "mode": s.mode,
            "score": s.overall_score,
            "date": s.created_at.strftime("%Y-%m-%d"),
        }
        for s in sessions[:10]
    ]

    return {
        "total_sessions": len(sessions),
        "average_score": avg_score,
        "topic_progress": topic_progress,
        "recent_sessions": recent,
        "strongest_topic": strongest,
        "weakest_topic": weakest,
    }


# ---------------------------------------------------------------------------
# Serve the frontend
# ---------------------------------------------------------------------------

import os
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


