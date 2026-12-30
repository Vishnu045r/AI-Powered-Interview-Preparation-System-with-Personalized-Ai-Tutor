"""
InterviewIQ PDF Report Generation Engine:
1. generate_interview_report_pdf: Detailed performance report & improvement roadmap for completed mock interviews.
2. generate_career_roadmap_pdf: Comprehensive career path & skill gap analysis roadmap report.
"""

import os
from datetime import datetime
from typing import Dict, List, Any
from fpdf import FPDF

OUTPUT_DIR = "generated_reports"
os.makedirs(OUTPUT_DIR, exist_ok=True)


class InterviewIQPDF(FPDF):
    def __init__(self, subtitle="AI Interview & Career Intelligence"):
        super().__init__()
        self.report_subtitle = subtitle

    def header(self):
        # Header banner
        self.set_fill_color(15, 23, 32)  # Dark ink
        self.rect(0, 0, 210, 18, "F")

        self.set_font("Helvetica", "B", 13)
        self.set_text_color(242, 181, 76)  # Amber
        self.set_xy(14, 4)
        self.cell(40, 10, "InterviewIQ", ln=False)

        self.set_font("Helvetica", "", 9)
        self.set_text_color(200, 215, 230)
        self.set_xy(56, 4)
        self.cell(80, 10, f"|  {self.report_subtitle}", ln=False)

        self.set_font("Helvetica", "", 8)
        self.set_text_color(160, 175, 190)
        self.set_xy(140, 4)
        self.cell(56, 10, datetime.now().strftime("%b %d, %Y - %H:%M"), align="R")

        self.set_xy(14, 24)

    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(140, 150, 160)
        self.cell(0, 8, f"InterviewIQ Career & Interview Report  -  Page {self.page_no()}", align="C")


def _sanitize(text: str) -> str:
    """Sanitize strings to Latin-1 range for fpdf compatibility."""
    if not text:
        return ""
    return str(text).encode("latin-1", "replace").decode("latin-1")


# ---------------------------------------------------------------------------
def _practice_details(pdf, row, width):
    from roadmap import BOOKS
    for label, key in [("Recent evidence", "reason"), ("Practice", "exercise"),
                       ("Milestone", "milestone"), ("Optional AI tip", "ai_tip")]:
        if row.get(key):
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(width, 4.5, _sanitize(f"{label}: {row[key]}"))
    pdf.set_x(pdf.l_margin)
    urls = dict(BOOKS)
    for title in row.get("resources", []):
        pdf.cell(width, 4.5, _sanitize(f"   * {title}"), ln=True, link=urls.get(str(title), ""))


# 1. Interview Performance & Roadmap PDF
# ---------------------------------------------------------------------------

def generate_interview_report_pdf(
    session_info: Dict[str, Any],
    overall_score: float,
    topic_breakdown: Dict[str, float],
    roadmap: List[Dict[str, Any]],
    answers: List[Dict[str, Any]]
) -> str:
    """Builds an interview performance report with question & code review + study roadmap."""
    if session_info.get("mode") == "hr":
        from interview_pdf import render
        return render(session_info, overall_score, topic_breakdown, roadmap, answers, OUTPUT_DIR)
    mode_title = "Coding / DSA" if session_info.get("mode") == "technical" else "AI Interview"
    pdf = InterviewIQPDF(subtitle=f"Mock Interview Report: {session_info.get('role') or mode_title}")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    content_w = pdf.w - pdf.l_margin - pdf.r_margin

    # Session Summary Box
    pdf.set_fill_color(240, 244, 248)
    pdf.rect(pdf.l_margin, pdf.get_y(), content_w, 28, "F")

    pdf.set_xy(pdf.l_margin + 4, pdf.get_y() + 3)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(20, 30, 45)
    pdf.cell(100, 6, _sanitize(f"Candidate: {session_info.get('candidate_name', 'Candidate')}"), ln=False)

    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(200, 120, 20)
    pdf.cell(content_w - 104, 6, _sanitize(f"Overall Score: {overall_score}/10"), align="R", ln=True)

    pdf.set_xy(pdf.l_margin + 4, pdf.get_y() + 2)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(60, 75, 90)
    mode_label = "Technical (Coding / DSA)" if session_info.get("mode") == "technical" else "AI Interview Mode"
    meta_line = f"Role: {session_info.get('role', '')}  |  Company: {session_info.get('company', 'General')}  |  Mode: {mode_label}  |  Difficulty: {session_info.get('difficulty', 'medium').capitalize()}"
    if session_info.get("mode") == "technical" and not session_info.get("role"):
        meta_line = f"Mode: {mode_label}  |  Difficulty: {session_info['difficulty'].capitalize()}"
    pdf.cell(content_w - 8, 5, _sanitize(meta_line), ln=True)

    pdf.set_xy(pdf.l_margin + 4, pdf.get_y() + 1)
    status_text = "Strong practice score" if overall_score >= 7.5 else ("Solid Foundation (Minor Refinements Needed)" if overall_score >= 5.0 else "Focus Area Required (Follow Roadmap Below)")
    report=session_info.get("report")
    if report:
        status_text=f"{report['status'].replace('_',' ').title()} | {report['asked']} asked, {report['answered']} answered, {report['planned']} planned"
    pdf.cell(content_w - 8, 5, _sanitize(f"Assessment Status: {status_text}"), ln=True)

    pdf.set_y(pdf.get_y() + 8)

    if report:
        pdf.multi_cell(content_w,5,_sanitize(report["criteria"]))
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(content_w,5,_sanitize(" | ".join(f"{k}: {v}/10" for k,v in report["dimensions"].items())))
        pdf.set_x(pdf.l_margin)
    # Topic Breakdown
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 32)
    pdf.cell(content_w, 6, "1. Topic-Wise Performance Breakdown", ln=True)
    pdf.ln(1)

    for topic, score in topic_breakdown.items():
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(50, 60, 70)
        score_pill = f"Score: {score}/10"
        pdf.cell(content_w * 0.7, 5, _sanitize(f"   - {topic.title()}"), ln=False)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_text_color(40, 120, 60) if score >= 7 else (pdf.set_text_color(180, 110, 20) if score >= 5 else pdf.set_text_color(180, 40, 40))
        pdf.cell(content_w * 0.3, 5, _sanitize(score_pill), align="R", ln=True)

    pdf.ln(4)

    # Personalized Study Roadmap
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 32)
    pdf.cell(content_w, 6, "2. Personalized Improvement Roadmap", ln=True)
    pdf.ln(1)

    if not roadmap:
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(60, 70, 80)
        pdf.multi_cell(content_w, 5, "Great work! No critical weak areas were detected in this session.")
    else:
        for item in roadmap:
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.set_text_color(25, 35, 50)
            pdf.cell(content_w, 5, _sanitize(f"   * {item['topic'].title()}  [{item['priority']} Priority - Avg {item['average_score']}/10]"), ln=True)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.set_text_color(70, 85, 100)
            if item.get("stage"):
                pdf.cell(content_w, 5, _sanitize(f"{item['stage']} - {item['duration']}"), ln=True)
            _practice_details(pdf, item, content_w)
            pdf.ln(1)

    pdf.ln(4)

    # Question & Answer / Code Submissions
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 32)
    pdf.cell(content_w, 6, "3. Question-by-Question / Coding Challenge Review", ln=True)
    pdf.ln(1)

    for i, ans in enumerate(answers, start=1):
        pdf.set_fill_color(248, 250, 252)
        pdf.rect(pdf.l_margin, pdf.get_y(), content_w, 6, "F")

        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_text_color(20, 30, 45)
        pdf.cell(content_w * 0.8, 6, _sanitize(f" {i}. [{ans.get('topic', 'General').title()}] {ans.get('question', '')[:65]}..."), ln=False)
        pdf.set_font("Helvetica", "B", 9.5)
        score_val = ans.get('score', 0)
        pdf.cell(content_w * 0.2, 6, _sanitize(f"Score: {score_val}/10"), align="R", ln=True)

        pdf.set_font("Helvetica", "I", 8.5)
        pdf.set_text_color(90, 100, 110)
        pdf.multi_cell(content_w, 4.5, _sanitize(f"Full Question: {ans.get('question', '')}"))

        if ans.get("code_submission"):
            pdf.set_font("Courier", "", 8)
            pdf.set_text_color(30, 40, 50)
            pdf.multi_cell(content_w, 4, _sanitize(f"Code Submission ({ans.get('code_language', 'code')}):\n{ans.get('code_submission', '')[:400]}..."))
            if ans.get("time_complexity"):
                pdf.set_font("Helvetica", "B", 8)
                pdf.cell(content_w, 4, _sanitize(f"Complexity: Time {ans.get('time_complexity', 'N/A')} | Space {ans.get('space_complexity', 'N/A')}"), ln=True)
        else:
            pdf.set_font("Helvetica", "", 8.5)
            pdf.set_text_color(50, 60, 70)
            pdf.multi_cell(content_w, 4.5, _sanitize(f"Candidate Answer: {ans.get('answer', '(No answer)')}"))

        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(40, 80, 120)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(content_w, 4.5, _sanitize(f"Feedback: {ans.get('feedback', '')}"))
        for key,label in (("strengths","Strengths"),("improvement_tip","Next step"),("suggested_answer","Answer outline")):
            if ans.get(key):
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(content_w,4.5,_sanitize(f"{label}: {ans[key]}"))
        pdf.ln(3)

    filename = f"InterviewIQ_Report_Session_{session_info.get('id', 'x')}.pdf"
    filepath = os.path.join(OUTPUT_DIR, filename)
    pdf.output(filepath)
    return filepath


# ---------------------------------------------------------------------------
# 2. Career Path & Skill Gap Roadmap PDF
# ---------------------------------------------------------------------------

def generate_career_roadmap_pdf(career_data: Dict[str, Any]) -> str:
    """Builds a comprehensive Career Path Roadmap PDF from resume analysis & target role."""
    pdf = InterviewIQPDF(subtitle=f"Career Path Roadmap: {career_data.get('target_role', 'Engineering')}")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    content_w = pdf.w - pdf.l_margin - pdf.r_margin

    # Profile & Match Banner
    pdf.set_fill_color(240, 245, 250)
    pdf.rect(pdf.l_margin, pdf.get_y(), content_w, 28, "F")

    pdf.set_xy(pdf.l_margin + 4, pdf.get_y() + 3)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(20, 30, 45)
    pdf.cell(110, 6, _sanitize(f"Candidate: {career_data.get('candidate_name', 'Candidate')}"), ln=False)

    pdf.set_font("Helvetica", "B", 13)
    match_pct = career_data.get('match_percentage', 0)
    pdf.set_text_color(40, 140, 70) if match_pct >= 75 else (pdf.set_text_color(200, 120, 20) if match_pct >= 50 else pdf.set_text_color(200, 40, 40))
    pdf.cell(content_w - 114, 6, _sanitize(f"Role Match: {match_pct}%"), align="R", ln=True)

    pdf.set_xy(pdf.l_margin + 4, pdf.get_y() + 2)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(60, 75, 90)
    pdf.cell(content_w - 8, 5, _sanitize(f"Target Role: {career_data.get('target_role', '')} ({career_data.get('category', '')})"), ln=True)

    pdf.set_xy(pdf.l_margin + 4, pdf.get_y() + 1)
    pdf.cell(content_w - 8, 5, _sanitize(f"Readiness: {career_data.get('readiness', 'Moderate Match')}"), ln=True)

    pdf.set_y(pdf.get_y() + 8)

    # Skills Gap Analysis
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 32)
    pdf.cell(content_w, 6, "1. Skills Gap Analysis (Current vs Target Role)", ln=True)
    pdf.ln(1)

    # Matched Skills
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(40, 130, 60)
    pdf.cell(content_w, 5, _sanitize(f"  [+] Matched Skills ({len(career_data.get('matched_skills', []))} Found):"), ln=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(50, 65, 80)
    matched_text = ", ".join(career_data.get("matched_skills", [])) or "No direct core skill matches detected."
    pdf.multi_cell(content_w, 4.5, _sanitize(f"      {matched_text}"))
    pdf.ln(2)

    # Missing Skills
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.set_text_color(190, 50, 50)
    pdf.cell(content_w, 5, _sanitize(f"  [-] Missing Skills to Acquire ({len(career_data.get('missing_skills', []))} Key Gaps):"), ln=True)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(50, 65, 80)
    missing_text = ", ".join(career_data.get("missing_skills", [])) or "None! You meet all benchmark skills for this role."
    pdf.multi_cell(content_w, 4.5, _sanitize(f"      {missing_text}"))
    pdf.ln(4)

    # Phased Step-by-Step Roadmap
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 32)
    pdf.cell(content_w, 6, "2. Step-by-Step Phased Career Learning Roadmap", ln=True)
    pdf.ln(1)

    for phase in career_data.get("roadmap_phases", []):
        pdf.set_fill_color(245, 248, 252)
        pdf.rect(pdf.l_margin, pdf.get_y(), content_w, 6, "F")

        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_text_color(20, 40, 70)
        pdf.cell(content_w * 0.75, 6, _sanitize(f" {phase.get('phase', '')}"), ln=False)
        pdf.set_font("Helvetica", "I", 8.5)
        pdf.set_text_color(100, 110, 120)
        pdf.cell(content_w * 0.25, 6, _sanitize(phase.get("duration", "")), align="R", ln=True)

        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(50, 60, 70)
        pdf.multi_cell(content_w, 4.5, _sanitize(f"Focus: {phase.get('focus', '')}"))

        pdf.set_font("Helvetica", "B", 8)
        pdf.set_text_color(60, 80, 100)
        pdf.set_font("Helvetica", "", 8)
        _practice_details(pdf, phase, content_w)
        pdf.ln(2)

    pdf.ln(2)

    # Recommended Projects
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 32)
    pdf.cell(content_w, 6, "3. Recommended Capstone Portfolio Projects", ln=True)
    pdf.ln(1)

    for idx, proj in enumerate(career_data.get("recommended_projects", []), start=1):
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(40, 50, 65)
        pdf.multi_cell(content_w, 4.5, _sanitize(f"   {idx}. {proj}"))
        pdf.ln(1)

    filename = f"InterviewIQ_Career_Roadmap_{career_data.get('target_role', 'role').replace(' ', '_')}.pdf"
    filepath = os.path.join(OUTPUT_DIR, filename)
    pdf.output(filepath)
    return filepath
