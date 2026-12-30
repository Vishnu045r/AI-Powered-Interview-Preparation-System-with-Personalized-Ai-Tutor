"""Run with the backend venv. Use only temporary settings, files and synthetic profiles."""
import os
import sys
import time
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch


def offline(event, args):
    if event == "socket.connect" and args[1][0] == "127.0.0.1" and sys._getframe(1).f_code.co_name == "_fallback_socketpair":
        return  # Windows asyncio wake-up pipe
    if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system", "os.startfile"}:
        raise PermissionError(event)


def checks():
    from fastapi.testclient import TestClient
    import main, roadmap, ai_engine, resume_parser as rp, models
    from database import SessionLocal
    from question_bank import CODING_PROBLEM_BANK
    from io import BytesIO
    import pdfplumber
    assert len(dict(roadmap.BOOKS)) == len(roadmap.BOOKS)
    for key, spec in rp.ROLE_BENCHMARKS.items():
        for skills in ([], spec["core_skills"][::2], spec["core_skills"] + spec["recommended_skills"]):
            data = rp.analyze_career_path(skills, spec["title"])
            assert data["target_role"] == spec["title"]
            rows = data["roadmap_phases"]
            assert [p["stage"] for p in rows] == ["Beginner","Intermediate","Advanced"]
            assert len({p["exercise"] for p in rows}) == 3
            for p in rows:
                assert all(p[k] for k in ("focus","duration","exercise","milestone","resources","links"))
                assert all(dict(roadmap.BOOKS)[r["title"]] == r["url"] and r["url"].startswith("https://") for r in p["links"])
            assert set(data["missing_skills"]) == set(s for p in rows for s in p["topics"]) | {s for s in data["missing_skills"] if s in rows[-1]["focus"]}
    analyst = rp.analyze_career_path(["SQL"],"Data Analyst", history=[("Teamwork",3),("SQL",2)])["roadmap_phases"]
    assert analyst[0]["topics"][0]=="SQL" and "Teamwork" in analyst[2]["reason"]
    assert "disagreement" in analyst[2]["exercise"]
    print("30 career profiles and behavioral review passed")
    topics = {q["topic"]: i%11 for i,q in enumerate(CODING_PROBLEM_BANK)}
    rows = ai_engine.build_roadmap(topics,"technical")
    assert [x["average_score"] for x in rows] == sorted(topics.values())
    assert all(len(x["steps"])==3 and x["links"] for x in rows)
    assert ai_engine.build_roadmap({}) == []
    with patch.object(roadmap.rag_engine, "retrieve_resources_detailed", side_effect=RuntimeError):
        assert ai_engine.build_roadmap({"Unseen interview label":4})[0]["links"]
    with patch.object(ai_engine,"ai_available",return_value=True), patch.object(ai_engine,"_call_llm_json",return_value={
        "0":"Try a missing customer ID.", "1":"Visit https://example.org", "2":"Try a missing customer ID."
    }) as call:
        plan = rp.analyze_career_path(["SQL"],"Data Analyst","private-name",[{"title":"private-project"}])["roadmap_phases"]
        assert ["ai_tip" in r for r in plan] == [True,False,False]
        assert "private-" not in call.call_args.args[0]
        call.side_effect = RuntimeError("offline")
        assert not ai_engine.build_roadmap({"Arrays":3},"technical")[0].get("ai_tip")
    print("Interview topics, empty, retrieval and AI fallback checks passed")
    user = models.User(id=1,name="Fixture")
    client = TestClient(main.app)
    main.app.dependency_overrides[main.get_current_user] = lambda:user
    with SessionLocal() as db:
        for uid,role,status,score in [(1,"Data Analyst","completed",2),(2,"Data Analyst","completed",9),
              (1,"Software Engineer","completed",8),(1,"Data Analyst","in_progress",10)]:
            session = models.InterviewSession(user_id=uid,mode="hr",role=role,status=status)
            q = models.Question(topic="SQL",text="Fixture",session=session)
            db.add(models.Answer(question=q,score=score))
        db.commit()
        assert list(main._roadmap_history(db,1,"Data Analyst")) == [("SQL",2)]
    for role in ["Data Analyst","DevOps & Cloud Engineer","Python Developer"]:
        resp = client.post("/api/career-path/analyze",data={"target_role":role})
        assert resp.status_code==200, resp.text
        payload=resp.json()
        assert payload["target_role"]==role
        if role=="Data Analyst":
            assert "SQL (2.0/10)" in payload["roadmap_phases"][0]["reason"]
        pdf=client.post("/api/career-path/download-pdf",json=payload)
        assert pdf.content.startswith(b"%PDF")
        with pdfplumber.open(BytesIO(pdf.content)) as doc:
            text=" ".join(page.extract_text() for page in doc.pages)
            assert text.count("Milestone:")==3 and text.count("Practice:")==3
            assert any(page.hyperlinks for page in doc.pages)
    payload["roadmap_phases"]=[dict(phase="Legacy",resources=["Book"],duration="1 week",focus="SQL")]
    assert client.post("/api/career-path/download-pdf",json=payload).content.startswith(b"%PDF")
    print("Account isolation, role, session state, API, PDF content, links and legacy export passed")
    slow = lambda *a,**kw: time.sleep(.3)
    start=time.perf_counter()
    roadmap.suggestions(lambda:True, slow, rows, "test", budget=.03)
    assert time.perf_counter()-start < .2
    print("Bounded response passed")


if __name__=="__main__":
    sys.addaudithook(offline)
    source=Path(__file__).resolve().parent
    old=Path.cwd()
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)/"backend"
        work.mkdir()
        for f in source.glob("*.py"):
            shutil.copy(f,work)
        shutil.copytree(source.parent/"frontend",work.parent/"frontend")
        os.environ.update(DATABASE_URL="sqlite:///./roadmap.db", JWT_SECRET="fixture",
                          OLLAMA_ENABLED="false", AI_PROVIDER="", OPENAI_API_KEY="",
                          ANTHROPIC_API_KEY="", GEMINI_API_KEY="", DO_NOT_TRACK="1")
        os.chdir(work)
        sys.path.insert(0,str(work))
        try:
            checks()
        finally:
            if "database" in sys.modules:
                sys.modules["database"].engine.dispose()
            os.chdir(old)

