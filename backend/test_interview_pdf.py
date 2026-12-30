"""Synthetic report checks. Run this file with the backend venv."""
import os
import sys
import tempfile
import shutil
from pathlib import Path


def checks():
    from datetime import datetime,timedelta
    from fastapi.testclient import TestClient
    from database import SessionLocal
    import models, main, hr_flow, roadmap, interview_pdf, pdfplumber
    from io import BytesIO
    client = TestClient(main.app)
    user = models.User(id=1,name="Demo")
    main.app.dependency_overrides[main.get_current_user] = lambda:user
    with SessionLocal() as db:
        def session(day,score,**changes):
            fields = dict(user_id=1,role="Software Engineer",difficulty="medium",mode="hr",
                          overall_score=score,created_at=datetime(2026,1,1)+timedelta(days=day),
                          status="completed",num_questions=10,candidate_name="Sample Candidate")
            row=models.InterviewSession(**{**fields,**changes})
            db.add(row)
            db.flush()
            return row
        def sample(day,count,**kwargs):
            row=session(day,6.5,**kwargs)
            names=["Role fit","Situational judgment","Project decisions","Teamwork","Software testing",
                   "Learning","Accountability","Prioritization","Quality","Initiative"]
            topics=dict(zip(names[:count],[4,5,8,6,9,7,7,6,8,5]))
            rows=roadmap.interview(topics,"hr",None,None,role=row.role)
            answers=[dict(topic=k,question="Describe a decision you made and explain how you checked its outcome.",
                 answer="I built a test and measured the change.",feedback="Explain the result.",
                 improvement_tip="Use a specific example.",suggested_answer="State a decision and an outcome.",
                 strengths="Relevance",score=v,dimensions={"Relevance":8,"Completeness":5}) for k,v in topics.items()]
            row.final_report=dict(topic_breakdown=topics, answers=answers, roadmap=rows, criteria=hr_flow.CRITERIA,
                 status=row.status,asked=count,answered=count,planned=row.num_questions,
                 dimensions=dict(zip(["Relevance","Communication clarity","Completeness","Technical knowledge evidence","Behavioral competency","STAR"],[8,7,5,6,9,4])))
            db.flush()
            return row.id
        first=sample(0,10)
        session(1,5)
        session(2,6)
        previous = session(3,7)
        previous.final_report = {"topic_breakdown":{"Role fit":3}, "dimensions":{"Relevance":6}}
        for field,value in dict(user_id=2,role="Data Analyst",difficulty="hard",mode="technical",
                                status="ended_early",num_questions=5).items():
            session(4,9.9,**{field:value})
        current=sample(5,10)
        session(6,9.9)
        early=sample(7,1,status="ended_early")
        db.add(models.Question(session_id=early,topic="Learning",text="What skill will you practise?",order_index=1))
        empty = session(9,None,status="ended_early").id
        legacy=sample(8,1,num_questions=1)
        source=db.get(models.InterviewSession,legacy)
        original=source.final_report
        source.final_report={**original,"roadmap":[dict(topic="Role fit",priority="High",average_score=4,resources=["Legacy resource"])],
                             "answers":[{**original["answers"][0],"answer":"Detailed explanation. "*500+"ENDMARK"}]}
        db.commit()
        assert [s for d,s in main._pdf_history(db,db.get(models.InterviewSession,current))]==[7,6,5]
    assert client.get(f"/api/interview/{empty}/roadmap-pdf").status_code==400
    for sid in [current,first,early,legacy]:
        response=client.get(f"/api/interview/{sid}/roadmap-pdf")
        assert response.status_code==200
        with pdfplumber.open(BytesIO(response.content)) as doc:
            text=" ".join(" ".join(page.extract_text() for page in doc.pages).split())
            print(sid,len(doc.pages),[len(page.extract_text()) for page in doc.pages])
            assert all(0<=w["x0"]<w["x1"]<=page.width and 0<=w["top"]<w["bottom"]<=page.height
                       for page in doc.pages for w in page.extract_words())
            assert all(v in text for v in ("Strengths and areas to improve","Topic scores","Weekly preparation plan",
                       "Objective","Beginner","Intermediate","Advanced","Answer outline","Milestone")),text[:500]
            assert any(p.hyperlinks for p in doc.pages)
            if sid==current:
                assert "-0.5 points" in text and "9.9/10" not in text and text.count("Milestone")==10
                assert "Role fit +1.0" in text and "Relevance +2.0" in text
                assert "Below 5 across all" not in text  # Two earlier reports lack topic scores.
            if sid==first:assert "No earlier completed" in text
            if sid==early:assert "partial score" in text and "What skill will you practise?" in text
            if sid==legacy:assert "ENDMARK" in text and "Legacy resource" in text
    with SessionLocal() as db:
        obj=db.get(models.InterviewSession,legacy)
        assert "steps" not in obj.final_report["roadmap"][0]
        rows=db.get(models.InterviewSession,current).final_report["roadmap"]
        lo,hi,weeks=interview_pdf.schedule(rows)
        assert sum(n for n,_ in weeks)==hi and all(n<=6 for n,_ in weeks)
        assert [r for _,batch in weeks for r in batch]==rows
    user.id=2
    assert client.get(f"/api/interview/{current}/roadmap-pdf").status_code==404
    from unittest.mock import patch
    with patch.object(main.ai_engine, "_call_llm_json", side_effect=AssertionError("Unexpected model call")):
        for score,role,difficulty in [(0,"Software Engineer","easy"), (10,"Data Scientist","hard")]:
            topic = "software testing" if score==0 else "model validation"
            items = [{"question":"What would you test?", "answer":"Café / résumé / Δ / 15% / C++",
                      "topic":topic,"score":score,"dimensions":{"Relevance":score}}]
            info = dict(id=score+500,role=role,difficulty=difficulty,report={"unanswered":[
                {"topic":"Learning","question":"What skill comes next?"}]}, status="ended_early")
            plan = roadmap.interview({topic:score},"hr",None,None)
            assert plan[0]["links"][0]["url"]==roadmap.BOOKS[38 if not score else 4][1]
            path = interview_pdf.render(info,score,{topic:score},plan,items,Path.cwd())
            with pdfplumber.open(path) as doc:
                text = " ".join(p.extract_text() for p in doc.pages)
                assert f"{score:.1f}/10" in text and "What skill comes next?" in text
                assert "Café" in text and "C++" in text and "Unanswered" in text
                assert "partial score" in text and "None" not in text
                assert any(link["uri"]==plan[0]["links"][0]["url"] for p in doc.pages for link in p.hyperlinks)
    print("Report checks passed")


if __name__=="__main__":
    from test_roadmap import offline
    sys.addaudithook(offline)
    root=Path(__file__).resolve().parent
    old=Path.cwd()
    with tempfile.TemporaryDirectory() as folder:
        work=Path(folder)/"backend"
        work.mkdir()
        for f in root.glob("*.py"):
            shutil.copy(f,work)
        shutil.copytree(root.parent/"frontend",work.parent/"frontend")
        os.environ.update(DATABASE_URL="sqlite:///./pdf.db",JWT_SECRET="test-only",OLLAMA_ENABLED="false",AI_PROVIDER="")
        os.chdir(work)
        sys.path.insert(0,str(work))
        try:
            checks()
        finally:
            if "database" in sys.modules:sys.modules["database"].engine.dispose()
            os.chdir(old)

