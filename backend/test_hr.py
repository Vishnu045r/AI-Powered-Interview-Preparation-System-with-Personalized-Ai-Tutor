"""Synthetic fixtures only, run through research/check.py."""
import os
if os.environ.get("DATABASE_URL")!="sqlite:///./test_hr.py.db":
    raise RuntimeError("Use research/check.py")
from fastapi.testclient import TestClient
import main,hr_flow
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from database import SessionLocal
import models

c=TestClient(main.app)
def login(addr):
    data={"email":addr,"password":"testing123","name":"Fixture User"}
    key=c.post("/api/register",json=data).json()["dev_verification_link"].split("verify=")[1]
    assert c.get("/api/verify-email",params={"token":key}).is_success
    del data["name"]
    return {"Authorization":"Bearer "+c.post("/api/login",json=data).json()["access_token"]}
auth=login("first@example.com")
other=login("second@example.com")
def post(path,body=None,headers=auth,code=200):
    r=c.post("/api/interview/"+path,headers=headers,json=body)
    assert r.status_code==code,(path,r.status_code,r.text[:120])
    return r.json()
def upload(headers):
    data=b"Alex Taylor\nEducation\nB.Tech in Rust\nExample University\nSkills\nPython, Git, SQL\nExperience\nDeveloper Intern | TechNova | 2025\nProjects\nFoodRush | Python\n- Built an ordering service."
    return c.post("/api/resume/upload",headers=headers,files={"file":("sample.txt",data)}).json()
with patch.object(main.ai_engine,"ai_available",side_effect=AssertionError("resume called provider")):
    r=upload(auth)
    assert r["candidate_name"]=="Alex Taylor" and "education" not in r and "Rust" not in r["skills"]
    assert r["extracted_projects"]==[{"title":"FoodRush"}] and "experience" not in r
    with SessionLocal() as db:
        assert "ordering" in db.get(models.Resume,r["id"]).extracted_projects[0]["description"]
    assert upload(auth)["cached"] and not upload(other)["cached"]
assert c.get("/hr.js").is_success
post("start",dict(role="Developer",num_questions=3),code=422)
post("start",dict(role="Developer",resume_id=r["id"],use_resume=True),other,404)
for n,role,difficulty,company,resume in [(5,"Software Engineer","easy","Amazon",True),(10,"AI/ML Engineer","hard","",True),(8,"Python Developer","medium","",False)]:
    s=post("start",dict(role=role,difficulty=difficulty,company=company,num_questions=n,use_resume=resume,resume_id=r["id"] if resume else None))
    assert s["overall_score"] is None and s["num_questions"]==n
    sid=str(s["id"])
    q=s["questions"][0]
    seen=[]
    with patch.object(hr_flow,'review',wraps=hr_flow.review) as grader:
        for i in range(n):
            assert q["order_index"]==i and q["difficulty"]==difficulty
            assert not any(hr_flow.similar(x,q["text"]) for x in seen)
            seen.append(q["text"])
            a=dict(question_id=q["id"],answer_text="During my project I built an API because users needed it. I tested it with the team and reduced delays.")
            if not i:
                post("answer",a,other,403)
                post("answer",dict(a,answer_text=" "),code=422)
                post(sid+"/complete",code=409)
                with ThreadPoolExecutor(2) as pool:
                    receipts=list(pool.map(lambda _:post("answer",a),range(2)))
                assert receipts[0]==receipts[1]
            assert post("answer",a)==dict(saved=True,question_id=q["id"])
            post("answer",dict(a,answer_text="conflicting answer"),code=409)
            assert not grader.called
            if i==0:
                with ThreadPoolExecutor(2) as pool:
                    pending=list(pool.map(lambda _:post(sid+"/next"),range(2)))
                assert pending[0]["question"]==pending[1]["question"]
            result=post(sid+"/next")
            q=result["question"]
        assert result["is_complete"] and not q
        assert role in seen[0] and ("FoodRush" in str(seen))==resume
        if company:assert company in seen[0] and "customer" in seen[1]
        if n==10:assert "model validation" in seen[4] and "conflicting" in seen[1]
        with ThreadPoolExecutor(2) as pool:
            reports=list(pool.map(lambda _:post(sid+"/complete"),range(2)))
        final=reports[0]
        assert final==reports[1] and grader.call_count==n
        assert final["status"]=="completed" and final["answered"]==n and "STAR" in final["dimensions"]
        assert c.get("/api/interview/"+sid+"/report",headers=auth).json()==final
        assert c.get("/api/interview/"+sid+"/roadmap-pdf",headers=auth).content.startswith(b"%PDF")
        assert c.get("/api/interview/"+sid+"/report",headers=other).status_code==404
        post("answer",a,code=409)
        post(sid+"/next",code=409)
    print("PASS",n,"questions")
for count in [0,1]:
    with patch.object(main.ai_engine,"ai_available",side_effect=ConnectionError):
        s=post("start",dict(role="Software Engineer"))
    sid=str(s["id"])
    if count:
        post('answer',dict(question_id=s["questions"][0]["id"],answer_text="I built an API."))
        post(sid+"/next")
    final=post(sid+"/complete?early=true")
    assert final["status"]=="ended_early" and final["answered"]==count and final["asked"]==count+1
    assert (final["overall_score"] is None)==(count==0)
    assert len(final["answers"])==count and post(sid+"/complete")==final
assert c.get("/api/dashboard",headers=auth).json()["total_sessions"]==5
with SessionLocal() as db:
    assert db.query(models.Answer).count()==24
    assert db.query(models.Resume).count()==2
    assert all("B.Tech" not in str(s.hr_plan) for s in db.query(models.InterviewSession))
print("PASS early end, history, cache isolation, duplicate and concurrency checks")
