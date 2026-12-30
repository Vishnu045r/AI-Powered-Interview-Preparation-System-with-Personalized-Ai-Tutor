import os
import sys
from fastapi.testclient import TestClient

import main
import models
import schemas
import resume_parser
import pdf_report
from database import engine, Base

# Recreate tables for testing
Base.metadata.create_all(bind=engine)

client = TestClient(main.app)

def test_full_pipeline():
    print("\n--- 1. Testing Registration and Login ---")
    reg_payload = {"name": "Alex Taylor", "email": "alex.taylor@test.com", "password": "password123"}
    # Register (or login if exists)
    reg_resp = client.post("/api/register", json=reg_payload)
    if reg_resp.status_code == 200:
        key = reg_resp.json()["dev_verification_link"].split("verify=")[1]
        assert client.get("/api/verify-email", params={"token": key}).status_code == 200
        token = client.post("/api/login", json={"email": reg_payload["email"], "password": reg_payload["password"]}).json()["access_token"]
        print("Registration successful.")
    else:
        login_resp = client.post("/api/login", json={"email": "alex.taylor@test.com", "password": "password123"})
        token = login_resp.json()["access_token"]
        print("Login successful.")

    headers = {"Authorization": f"Bearer {token}"}

    print("\n--- 2. Testing Roles API ---")
    roles_resp = client.get("/api/roles", headers=headers)
    assert roles_resp.status_code == 200
    roles = roles_resp.json()["roles"]
    print(f"Loaded {len(roles)} roles: {roles[:3]}...")

    print("\n--- 3. Testing Career Path Analysis ---")
    cp_resp = client.post(
        "/api/career-path/analyze",
        headers=headers,
        data={"target_role": "Full Stack Developer"}
    )
    assert cp_resp.status_code == 200
    cp_data = cp_resp.json()
    print(f"Career Target: {cp_data['target_role']} | Match: {cp_data['match_percentage']}% | Readiness: {cp_data['readiness']}")
    print(f"Matched Skills: {cp_data['matched_skills']} | Missing Skills: {cp_data['missing_skills'][:3]}...")

    print("\n--- 4. Testing Career Roadmap PDF Generation ---")
    pdf_resp = client.post("/api/career-path/download-pdf", headers=headers, json=cp_data)
    assert pdf_resp.status_code == 200
    assert len(pdf_resp.content) > 1000
    print(f"Career Roadmap PDF successfully generated ({len(pdf_resp.content)} bytes).")

    print("\n--- 5. Testing HR Interview Mode ---")
    hr_resp = client.post(
        "/api/interview/start",
        headers=headers,
        json={
            "role": "Full Stack Developer",
            "role_type": "Web & Cloud Development",
            "company": "Stripe",
            "difficulty": "medium",
            "num_questions": 5,
            "mode": "hr",
            "use_resume": True
        }
    )
    assert hr_resp.status_code == 200
    hr_session = hr_resp.json()
    print(f"HR Session created ID: {hr_session['id']} with {len(hr_session['questions'])} questions.")
    
    # Submit answer to question 1
    q1 = hr_session["questions"][0]
    ans_resp = client.post(
        "/api/interview/answer",
        headers=headers,
        json={
            "question_id": q1["id"],
            "answer_text": "In my previous project, we had to build a real-time event streaming dashboard. I designed the architecture using FastAPI and WebSockets, resolving connection drops with heartbeat checks and Redis pub/sub."
        }
    )
    assert ans_resp.status_code == 200
    ans_data = ans_resp.json()
    assert ans_data["saved"] and "score" not in ans_data

    # Complete session
    comp_resp = client.post(f"/api/interview/{hr_session['id']}/complete?early=true", headers=headers)
    assert comp_resp.status_code == 200
    comp_data = comp_resp.json()
    print(f"HR Session Completed: Overall Score={comp_data['overall_score']}/10 | Topics={comp_data['topic_breakdown']}")

    # Download Interview PDF
    report_pdf_resp = client.get(f"/api/interview/{hr_session['id']}/roadmap-pdf", headers=headers)
    assert report_pdf_resp.status_code == 200
    print(f"HR Interview Report PDF successfully generated ({len(report_pdf_resp.content)} bytes).")

    print("\n--- 6. Testing Technical Coding Mode (LeetCode DSA) ---")
    tech_resp = client.post(
        "/api/interview/start",
        headers=headers,
        json={
            "role": "Software Engineer",
            "role_type": "Core Software Engineering",
            "company": "Google",
            "difficulty": "medium",
            "num_questions": 2,
            "mode": "technical",
            "use_resume": False
        }
    )
    assert tech_resp.status_code == 200
    tech_session = tech_resp.json()
    print(f"Technical Session created ID: {tech_session['id']} with {len(tech_session['questions'])} coding challenges.")

    # Submit code to question 1
    tech_q1 = tech_session["questions"][0]
    prob_title = tech_q1["problem_details"]["title"] if tech_q1.get("problem_details") else "Coding Challenge"
    print(f"Challenge 1: {prob_title}")

    code_sub = """def twoSum(nums: list[int], target: int) -> list[int]:
    seen = {}
    for i, num in enumerate(nums):
        complement = target - num
        if complement in seen:
            return [seen[complement], i]
        seen[num] = i
    return []
"""
    code_eval_resp = client.post(
        "/api/interview/answer",
        headers=headers,
        json={
            "question_id": tech_q1["id"],
            "code_submission": code_sub,
            "code_language": "python"
        }
    )
    assert code_eval_resp.status_code == 200
    code_eval_data = code_eval_resp.json()
    print(f"Code Evaluated: Score={code_eval_data['score']}/10 | Time={code_eval_data['time_complexity']} | Space={code_eval_data['space_complexity']}")
    print(f"Evaluation Feedback: {code_eval_data['feedback']}")

    assert client.post(f"/api/interview/{tech_session['id']}/complete",headers=headers).status_code==409
    second=tech_session["questions"][1]
    other=client.post("/api/interview/answer",headers=headers,json=dict(question_id=second["id"],
          code_submission=second["problem_details"]["starter_templates"]["python"],code_language="python"))
    assert other.is_success
    # Complete technical session
    tech_comp_resp = client.post(f"/api/interview/{tech_session['id']}/complete", headers=headers)
    assert tech_comp_resp.status_code == 200
    print(f"Technical Interview Completed: Overall Score={tech_comp_resp.json()['overall_score']}/10")

    # Download Technical PDF
    tech_pdf_resp = client.get(f"/api/interview/{tech_session['id']}/roadmap-pdf", headers=headers)
    assert tech_pdf_resp.status_code == 200
    print(f"Technical Interview Report PDF successfully generated ({len(tech_pdf_resp.content)} bytes).")

    print("\n==========================================")
    print("ALL INTERVIEWIQ END-TO-END TESTS PASSED!")
    print("==========================================\n")

if __name__ == "__main__":
    test_full_pipeline()
