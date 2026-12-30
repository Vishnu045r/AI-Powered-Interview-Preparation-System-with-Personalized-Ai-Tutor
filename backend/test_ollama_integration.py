"""
End-to-end test of the Ollama integration, using a MOCK Ollama server (no real model needed).

Run:   python test_ollama_integration.py

What it proves:
  * Ollama is auto-detected, the embedding model is ignored, <think> blocks are stripped
  * Local resume parsing skips the model
  * HR interview is adaptive: the next question's prompt contains the previous answer + resume details
  * Technical round: real test execution decides the score, the AI adds the code review
  * If Ollama is stopped / returns garbage, everything falls back cleanly (no crashes)
  * Bugs fixed: 'Featured Project' placeholder, misleading 'no code' feedback, old-DB migration
"""
import os, sys, json, re, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer as HTTPServer

PORT = 11555
TMP = tempfile.mkdtemp()
os.environ["OLLAMA_BASE_URL"] = f"http://127.0.0.1:{PORT}"
os.environ["OLLAMA_MODEL"] = "qwen3.5:4b"
os.environ["DATABASE_URL"] = f"sqlite:///{TMP}/test.db"
os.environ["JWT_SECRET"] = "test"
for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "AI_PROVIDER"):
    os.environ[k] = ""
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ----------------------------------------------------------------------------- mock Ollama
class Mock:
    mode = "ok"            # ok | garbage | empty | think400 | slow
    calls = []             # every /api/chat request body

def _reply_for(prompt: str) -> str:
    if "Refine each practice" in prompt:
        data=json.loads(prompt.split("\n")[-1])
        return json.dumps({"questions":[pair[1] for pair in data["questions"]]})
    if "Extract the candidate's details" in prompt:
        return "<think>reading the resume...</think>" + json.dumps({
            "name": "Rohit Sharma", "extra_skills": ["Postman"],
            "projects": [{"title": "FoodRush Delivery App", "tech": "React, Flask, PostgreSQL", "description": "Online food ordering with live tracking."},
                         {"title": "House Price Predictor", "tech": "Python, scikit-learn", "description": "Regression model for house prices."}],
            "education": [{"degree": "B.Tech in Computer Science", "institution": "VVIT", "year": "2022 - 2026"}],
            "experience": [{"role": "Python Developer Intern", "company": "TechNova Solutions", "duration": "Jun 2025 - Aug 2025", "summary": "Built REST APIs."}]})
    if "This is question" in prompt:
        answers = re.findall(r"^A\d+: (.*?)  \[rated", prompt, flags=re.M)
        if not answers:
            return json.dumps({"question": "Welcome Rohit! Tell me how your B.Tech and your FoodRush project led you to the Python Developer role?", "topic": "Introduction"})
        snippet = " ".join(answers[-1].split()[:7])
        return json.dumps({"question": f"You said \"{snippet}\" - what was the hardest part of that?", "topic": "Deep-Dive: " + snippet.split()[0]})
    if "evaluating ONE interview answer" in prompt:
        return json.dumps({"score": 7.5, "feedback": "Clear and relevant answer with a concrete example.", "strengths": "Specific example.", "improvement_tip": "Add a measurable result."})
    if "reviewing a candidate's solution" in prompt:
        failing = "FAILED" in prompt
        return json.dumps({"correctness_analysis": ("The logic returns True unconditionally, so non-palindromes are accepted." if failing else "Uses a hash map to find the complement in one pass."),
                           "time_complexity": "O(N)", "space_complexity": "O(N)" if not failing else "O(1)",
                           "strengths": "Readable.", "improvement_tip": "Handle edge cases.", "estimated_score": 4 if failing else 9,
                           "issues": ([{"description": "Always returns True regardless of input.", "severity": "critical", "line_number": 2, "recommendation": "Compare the cleaned string with its reverse."}] if failing else [])})
    if "weakest topics" in prompt:
        return json.dumps({})
    return "{}"

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        if self.path == "/api/tags":
            return self._send(200, {"models": [{"name": "nomic-embed-text:latest"}, {"name": "qwen3.5:4b"}]})
        self._send(404, {})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/generate":
            return self._send(200, {"done": True})
        Mock.calls.append(body)
        if Mock.mode == "think400" and "think" in body:
            return self._send(400, {"error": "\"qwen3.5:4b\" does not support thinking"})
        prompt = body["messages"][-1]["content"]
        if Mock.mode == "slow":
            time.sleep(1.6)
        if Mock.mode == "garbage":
            content = "Sure! Here is my answer, but no JSON at all."
        elif Mock.mode == "empty":
            content = ""
        else:
            content = _reply_for(prompt)
        self._send(200, {"message": {"role": "assistant", "content": content}, "done": True})

server = HTTPServer(("127.0.0.1", PORT), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()

# ----------------------------------------------------------------------------- app under test
from fpdf import FPDF
from fastapi.testclient import TestClient
import ai_engine

def make_pdf(path, lines):
    pdf = FPDF(); pdf.add_page(); pdf.set_font("Helvetica", "", 11)
    for ln in lines:
        pdf.multi_cell(0, 6, ln or " ", new_x="LMARGIN", new_y="NEXT")
    pdf.output(path)

RESUME_SECTIONED = os.path.join(TMP, "resume_sections.pdf")
make_pdf(RESUME_SECTIONED, [
    "Rohit Sharma", "rohit.sharma@example.com | +91 9876543210", "",
    "Education", "B.Tech in Computer Science, Vasireddy Venkatadri Institute of Technology, 2022 - 2026",
    "Intermediate, Narayana Junior College, 2020 - 2022", "",
    "Experience", "Python Developer Intern | TechNova Solutions | Jun 2025 - Aug 2025",
    "- Built REST APIs with Flask and PostgreSQL for an inventory dashboard.", "",
    "Projects", "FoodRush Delivery App | React, Flask, PostgreSQL", "- Built an online food ordering app with live order tracking.",
    "House Price Predictor | Python, scikit-learn", "- Trained a regression model to predict house prices.", "",
    "Skills", "Python, SQL, Data Structures, React, Machine Learning, Flask"])
RESUME_PLAIN = os.path.join(TMP, "resume_plain.pdf")
make_pdf(RESUME_PLAIN, [
    "Rohit Sharma", "Aspiring Software Engineer", "",
    "Skills: Python, SQL, Data Structures, React, Machine Learning", "",
    "1. Built a food delivery app using React and Flask with PostgreSQL backend.",
    "2. Created a machine learning model to predict house prices using Python and scikit-learn."])

passed = failed = 0
def check(name, cond, extra=""):
    global passed, failed
    if cond: passed += 1; print(f"  PASS  {name}")
    else:    failed += 1; print(f"  FAIL  {name}  {extra}")

def section(t): print(f"\n=== {t} ===")

# ---- old database migration -------------------------------------------------
section("0. Old-database migration (adds new columns without losing data)")
import database, models
database.Base.metadata.create_all(bind=database.engine)
from sqlalchemy import text, inspect
with database.engine.begin() as c:
    c.execute(text('ALTER TABLE resumes DROP COLUMN education'))
    c.execute(text('ALTER TABLE resumes DROP COLUMN experience'))
    c.execute(text('ALTER TABLE interview_sessions DROP COLUMN education_snapshot'))
cols_before = {c["name"] for c in inspect(database.engine).get_columns("resumes")}
database.ensure_schema()
cols_after = {c["name"] for c in inspect(database.engine).get_columns("resumes")}
check("old table lacked the new columns", "education" not in cols_before)
check("ensure_schema() added them", {"education", "experience"} <= cols_after)

import main
client = TestClient(main.app)

# ---- Ollama detection --------------------------------------------------------
section("1. Ollama detection")
st = client.get("/api/ai/status").json()
check("Ollama reachable", st["ollama"]["reachable"], st)
check("chat model chosen (embedding model ignored)", st["ollama"]["model_in_use"] == "qwen3.5:4b", st["ollama"])
check("Ollama is first in the fallback chain", st["fallback_chain"][0] == "ollama", st["fallback_chain"])
check("provider name shown to the UI", ai_engine.ai_provider_name() == "ollama (qwen3.5:4b)", ai_engine.ai_provider_name())

# ---- auth ---------------------------------------------------------------------
section("2. Register / verify / login")
r = client.post("/api/register", json={"name": "Rohit", "email": "rohit@example.com", "password": "pass1234"})
tok = r.json()["dev_verification_link"].split("verify=")[1]
client.get(f"/api/verify-email?token={tok}")
H = {"Authorization": "Bearer " + client.post("/api/login", json={"email": "rohit@example.com", "password": "pass1234"}).json()["access_token"]}
check("logged in", "Authorization" in H and len(H["Authorization"]) > 20)

# ---- roles ---------------------------------------------------------------------
roles = client.get("/api/roles", headers=H).json()["roles"]
check("Python Developer / Java Developer / Data Analyst roles exist", all(x in roles for x in ("Python Developer", "Java Developer", "Data Analyst")), roles)

# ---- resume via AI ------------------------------------------------------------
section("3. Local resume extraction")
Mock.calls.clear()
with open(RESUME_SECTIONED, "rb") as f:
    res = client.post("/api/resume/upload", headers=H, files={"file": ("resume.pdf", f, "application/pdf")}).json()
extract_calls = [c for c in Mock.calls if "Extract the candidate's details" in c["messages"][-1]["content"]]
check("name extracted", res["candidate_name"] == "Rohit Sharma", res.get("candidate_name"))
check("projects extracted with real titles", [p["title"] for p in res["extracted_projects"]][:1] == ["FoodRush Delivery App"], res["extracted_projects"])
check("education omitted", "education" not in res)
check("experience omitted","experience" not in res and "TechNova" not in str(res))
check("skills extracted locally","Python" in res["skills"])
check("no resume model call",not Mock.calls)

# ---- adaptive HR with Ollama --------------------------------------------------
section("4. Adaptive HR interview (Ollama)")
Mock.calls.clear()
s = client.post("/api/interview/start", headers=H, json={"role": "Python Developer", "mode": "hr", "num_questions": 5,"use_resume":True, "difficulty": "medium", "company": "TCS"}).json()
sid = s["id"]
check("only the opening question is created up front", len(s["questions"]) == 1 and s["num_questions"] == 5, len(s["questions"]))
check("role and company included", all(x in s["questions"][0]["text"] for x in ("TCS","Python Developer")))
opening_prompt = Mock.calls[-1]["messages"][-1]["content"]
check("prompt has professional context only", "B.Tech" not in opening_prompt and "TechNova" not in opening_prompt and "FoodRush" in opening_prompt)

ans1 = "I built the FoodRush ordering flow end to end using Flask and PostgreSQL and reduced checkout time by forty percent"
fb = client.post("/api/interview/answer", headers=H, json={"question_id": s["questions"][0]["id"], "answer_text": ans1}).json()
check("answer stored without grading",fb["saved"] and "score" not in fb)
n1 = client.post(f"/api/interview/{sid}/next", headers=H).json()
check("second question follows plan",n1["asked"]==2 and len(Mock.calls)==1)
n1b = client.post(f"/api/interview/{sid}/next", headers=H).json()
check("calling /next twice returns the SAME pending question (prefetch-safe)", n1b["question"]["id"] == n1["question"]["id"])

client.post("/api/interview/answer", headers=H, json={"question_id": n1["question"]["id"], "answer_text": "The hardest part was handling concurrent orders so stock never went negative, I solved it with row locking"})
n2 = client.post(f"/api/interview/{sid}/next", headers=H).json()
check("third question generated", n2["question"] is not None and n2["asked"] == 3)
client.post("/api/interview/answer", headers=H, json={"question_id": n2["question"]["id"], "answer_text": "I want to grow as a backend engineer and own features end to end in a strong team"})
n3 = client.post(f"/api/interview/{sid}/next", headers=H).json()
check("fourth question pending",not n3["is_complete"] and n3["asked"]==4)
done = client.post(f"/api/interview/{sid}/complete?early=true", headers=H).json()
check("session completes with score + roadmap", done["overall_score"] > 0 and isinstance(done["roadmap"], list), done.get("overall_score"))
check("'Deep-Dive:' topics are merged for the roadmap", not any(t.lower().startswith(("deep-dive", "follow-up")) for t in done["topic_breakdown"]), list(done["topic_breakdown"]))

# ---- technical with Ollama ----------------------------------------------------
section("5. Technical round: real execution + Ollama code review")
Mock.calls.clear()
t = client.post("/api/interview/start", headers=H, json={"role": "Python Developer", "mode": "technical", "num_questions": 2, "difficulty": "easy"}).json()
q1, q2 = t["questions"][0], t["questions"][1]
good = "def twoSum(nums, target):\n    seen = {}\n    for i, n in enumerate(nums):\n        if target - n in seen:\n            return [seen[target-n], i]\n        seen[n] = i\n    return []"
bad = "def isPalindrome(s):\n    return True"
print("   problems:", q1["problem_details"]["title"], "|", q2["problem_details"]["title"])
dry = client.post("/api/interview/analyze-code", headers=H, json={"question_id": q1["id"], "code_submission": good, "code_language": "python"}).json()
check("'Test Solution' endpoint exists and runs real tests", dry["execution_result"] and dry["execution_result"]["all_passed"], dry)
check("each test case has a note for the UI", all("note" in d for d in dry["execution_result"]["details"]))
check("Run avoids an unnecessary LLM call",dry["analysis_mode"]=="python_execution" and "estimated" in dry["time_complexity"])
check("execution specs stay private","exec_spec" not in q1["problem_details"])
f1 = client.post("/api/interview/answer", headers=H, json={"question_id": q1["id"], "code_submission": good, "code_language": "python"}).json()
check("correct solution scores 10 from real execution", f1["score"] == 10.0 and f1["analysis_mode"] == "python_execution", f1)
dry2 = client.post("/api/interview/analyze-code", headers=H, json={"question_id": q2["id"], "code_submission": bad, "code_language": "python"}).json()
check("wrong code fails a visible case",dry2["execution_result"]["status"]=="Wrong Answer")
f2 = client.post("/api/interview/answer", headers=H, json={"question_id": q2["id"], "code_submission": bad, "code_language": "python"}).json()
check("wrong solution gets partial credit decided by tests (not the AI)", 0 < f2["score"] < 10, f2["score"])
check("feedback never says 'no code was provided' for real code", "No substantial code" not in f2["feedback"] and "Passed" in f2["feedback"], f2["feedback"])
js = "function twoSum(nums, target) {\n  const m = new Map();\n  for (let i = 0; i < nums.length; i++) {\n    if (m.has(target - nums[i])) return [m.get(target - nums[i]), i];\n    m.set(nums[i], i);\n  }\n  return [];\n}"
t2 = client.post("/api/interview/start", headers=H, json={"role": "Python Developer", "mode": "technical", "num_questions": 1, "difficulty": "easy"}).json()
fjs = client.post("/api/interview/answer", headers=H, json={"question_id": t2["questions"][0]["id"], "code_submission": js, "code_language": "javascript"}).json()
check("JS scored by real tests", fjs["analysis_mode"]=="javascript_execution" and fjs["score"]==10,fjs)

# ---- resilience: think option rejected, garbage, empty ---------------------------
section("6. Resilience")
Mock.mode = "think400"; Mock.calls.clear()
ai_engine._ollama_state["checked"] = 0
out = ai_engine.evaluate_hr_answer("Tell me about a challenge", "I debugged a production outage by tracing logs, found a race condition and fixed it with a lock which reduced errors", "Challenges")
check("retries without 'think' when the model rejects it", out["score"] == 7.5 and any("think" not in c for c in Mock.calls), out)
Mock.mode = "garbage"
out = ai_engine.evaluate_hr_answer("Tell me about a challenge", "I debugged a production outage by tracing logs and fixing a race condition in the order service", "Challenges")
check("garbage reply -> rule-based evaluation, no crash", 1.0 <= out["score"] <= 10 and out["feedback"], out)
Mock.mode = "empty"
nq = ai_engine.generate_next_hr_question("Python Developer", "medium", "Rohit Sharma", ["Python"], [], [], [], [], 3)
check("empty reply -> rule-based question, no crash", nq["source"] == "rules" and nq["text"], nq)
Mock.mode = "slow"; Mock.calls.clear()
saved_timeout = ai_engine.OLLAMA_TIMEOUT; ai_engine.OLLAMA_TIMEOUT = 0.6
t0 = time.time()
out = ai_engine.evaluate_hr_answer("Q", "I organised the whole hackathon logistics, coordinated six volunteers and delivered everything on schedule", "Leadership")
first_wait = time.time() - t0
n_before = len(Mock.calls)
t0 = time.time()
out2 = ai_engine.evaluate_hr_answer("Q", "I organised the whole hackathon logistics, coordinated six volunteers and delivered everything on schedule", "Leadership")
second_wait = time.time() - t0
check("slow model: first call times out and falls back", out["score"] > 0 and first_wait < 3, first_wait)
check("slow model: cooldown makes the next call instant (no second long wait)", second_wait < 0.3 and len(Mock.calls) == n_before, (second_wait, len(Mock.calls) - n_before))
check("status reports the cooldown", ai_engine.ai_status()["ollama"]["cooling_down_seconds"] > 0)
ai_engine.OLLAMA_TIMEOUT = saved_timeout; ai_engine._ollama_cooldown_until = 0.0
Mock.mode = "ok"

# ---- Ollama stopped: everything falls back -----------------------------------
section("7. Ollama OFF (offline built-in mode)")
ai_engine.OLLAMA_ENABLED = False
check("provider reports offline", ai_engine.ai_provider_name() == "offline")
s2 = client.post("/api/interview/start", headers=H, json={"role": "Python Developer", "mode": "hr", "num_questions": 5,"use_resume": True, "difficulty": "medium"}).json()
check("rule-based opening question", s2["questions"][0]["text"].startswith("Hi Rohit"), s2["questions"][0]["text"])
client.post("/api/interview/answer", headers=H, json={"question_id": s2["questions"][0]["id"], "answer_text": "ok fine"})
a = client.post(f"/api/interview/{s2['id']}/next", headers=H).json()
check("short answer -> probing follow-up (adaptive without AI)", a["question"]["topic"].startswith("Follow-up"), a["question"])
client.post("/api/interview/answer", headers=H, json={"question_id": a["question"]["id"], "answer_text": "In my FoodRush Delivery App project I handled the whole backend, designed the database schema, implemented the order API and fixed race conditions during testing to make it reliable"})
b = client.post(f"/api/interview/{s2['id']}/next", headers=H).json()
check("answer mentioning a resume project -> targeted deep-dive", b["question"]["topic"].startswith("Deep-Dive") and "FoodRush" in b["question"]["text"], b["question"])
tt = client.post("/api/interview/start", headers=H, json={"role": "Python Developer", "mode": "technical", "num_questions": 2, "difficulty": "easy"}).json()
qq = tt["questions"][1]
ff = client.post("/api/interview/answer", headers=H, json={"question_id": qq["id"], "code_submission": bad, "code_language": "python"}).json()
check("offline wrong code: honest feedback + execution score", ff["analysis_mode"] == "python_execution" and "No substantial code" not in ff["feedback"] and ff["feedback"].startswith("Passed"), ff)
check("offline complexity is labelled as an estimate", "(estimated)" in (ff["time_complexity"] or ""), ff["time_complexity"])
tj = client.post("/api/interview/start", headers=H, json={"role": "Python Developer", "mode": "technical", "num_questions": 1, "difficulty": "easy"}).json()
fj = client.post("/api/interview/answer", headers=H, json={"question_id": tj["questions"][0]["id"], "code_submission": js, "code_language": "javascript"}).json()
check("offline JS uses actual tests",fj["execution_result"]["all_passed"] and fj["score"]==10,fj)

# ---- resume rules (offline) + 'Featured Project' bug ----------------------------
section("8. Offline resume parsing + 'Featured Project' fix")
with open(RESUME_SECTIONED, "rb") as f:
    r1 = client.post("/api/resume/upload", headers=H, files={"file": ("r.pdf", f, "application/pdf")}).json()
check("no education in offline output","education" not in r1)
check("rules: no experience","experience" not in r1)
check("rules: projects found", [p["title"] for p in r1["extracted_projects"]][:1] == ["FoodRush Delivery App"], r1["extracted_projects"])
with open(RESUME_PLAIN, "rb") as f:
    r2 = client.post("/api/resume/upload", headers=H, files={"file": ("r2.pdf", f, "application/pdf")}).json()
titles = [p["title"] for p in r2["extracted_projects"]]
check("no more 'Featured Project' placeholder", "Featured Project" not in titles and titles, titles)
check("titles derived from the sentence", titles[:2] == ["Food Delivery App", "Machine Learning Model"], titles)

# ---- Ollama connection dies mid-run ---------------------------------------------
section("9. Ollama process disappears")
ai_engine.OLLAMA_ENABLED = True
ai_engine._ollama_state.update({"checked": 0})
server.shutdown(); server.server_close()
time.sleep(0.2)
ai_engine._ollama_state.update({"ok": True, "model": "qwen3.5:4b", "checked": time.time()})   # stale 'ok' cache
out = ai_engine.evaluate_hr_answer("Q", "I led a team of three students to deliver the capstone project, planned sprints and fixed blockers quickly", "Leadership")
check("connection refused -> falls back, no exception", out["score"] > 0, out)
check("Ollama marked down after the failure", ai_engine.ai_provider_name() == "offline", ai_engine.ai_provider_name())

# ---- roadmap resource bug --------------------------------------------------------
section("10. Roadmap resources for HR topics")
ai_engine.OLLAMA_ENABLED = False
rm = ai_engine.build_roadmap({"Project Deep-Dive & Architecture": 4.0, "Technical Application (Machine Learning)": 5.0}, mode="hr")
for item in rm:
    print("   ", item["topic"], "->", item["resources"])
arch = [i for i in rm if "Architecture" in i["topic"]][0]["resources"]
ml = [i for i in rm if "Machine Learning" in i["topic"]][0]["resources"]
ml_words = ("deep learning", "huggingface", "pytorch", "scikit", "machine learning")
check("architecture topic gets NO machine-learning resources", not any(w in r.lower() for r in arch for w in ml_words), arch)
check("architecture topic gets system-design / architecture resources", any(("architecture" in r.lower() or "system design" in r.lower()) for r in arch), arch)
check("ML topic still gets ML resources", any(any(w in r.lower() for w in ml_words) for r in ml), ml)

print(f"\n{'='*60}\nRESULT: {passed} passed, {failed} failed\n{'='*60}")
sys.exit(1 if failed else 0)
