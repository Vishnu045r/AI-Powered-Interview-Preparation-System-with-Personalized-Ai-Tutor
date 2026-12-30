"""Read-only AI interview report. No live grading or model calls during export."""
import os
import re
from pathlib import Path

from fpdf import FPDF

import roadmap

NAVY = (19, 36, 58)
TEAL = (0, 112, 104)
AMBER = (169, 82, 7)
MUTED = (68, 89, 111)
LIGHT = (237, 243, 248)
W = 178
LEVELS = ("Beginner", "Intermediate", "Advanced")


class Report(FPDF):
    def __init__(self, number):
        super().__init__()
        self.number = number
        self.set_margins(16, 24, 16)
        self.set_auto_page_break(True, 19)
        self.set_title("InterviewIQ | AI interview report")
        self.family = "Helvetica"
        fonts = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts"
        if all((fonts / name).is_file() for name in ("arial.ttf", "arialbd.ttf")):
            self.add_font("ReportSans", "", str(fonts / "arial.ttf"))
            self.add_font("ReportSans", "B", str(fonts / "arialbd.ttf"))
            self.family = "ReportSans"

    def clean(self, text):
        value = str(text).replace("\r\n","\n").replace("\r","\n").replace("\t", "    ")
        if self.family == "Helvetica":
            return value.encode("latin1", "backslashreplace").decode("latin1")
        # Preserve code points explicitly if the installed font lacks a glyph.
        if not value.isascii():
            cmap = self.current_font.cmap
            return "".join(c if ord(c) in cmap or c=="\n" else f"[U+{ord(c):04X}]" for c in value)
        return value

    def style(self, size, bold=False, color=NAVY):
        self.set_font(self.family, "B" if bold else "", size)
        self.set_text_color(*color)

    def block(self, x, y, width, height, color):
        self.set_fill_color(*color)
        self.rect(x, y, width, height, "F")

    def header(self):
        self.block(0, 0, 210, 16, NAVY)
        self.style(13, True, (255, 205, 108))
        self.text(16, 10.5, "InterviewIQ")
        self.style(9, True, (255, 255, 255))
        self.text(52, 10.2, "AI INTERVIEW    /    PRACTICE REPORT")
        self.set_xy(16, 24)

    def footer(self):
        self.block(16, 282, W, .35, (200, 214, 222))
        self.style(8, False, MUTED)
        self.text(16, 288, f"Personal practice report     /     Session {self.number}")
        self.text(170, 288, f"Page {self.page_no()} / {{nb}}")

    def room(self, height):
        if self.get_y() + height > 277 and self.get_y() > 24.1:
            self.add_page()

    def para(self, text, size=10, bold=False, color=NAVY, gap=2, link="", measure=False):
        self.style(size, bold, color)
        self.set_x(16)
        h = self.multi_cell(W, size*.49, self.clean(text), new_x="LMARGIN", new_y="NEXT",
                            dry_run=measure, output="HEIGHT", link=link)
        if not measure:
            self.ln(gap)
        return h + gap


    def section_title(self, title, room=56):
        if not self.page_no() or self.get_y()+room > 277:
            self.add_page()
        else:
            self.ln(4)
        self.para(title, 16, True, gap=3)

    def group(self, title, rows):
        fields = [(title, 11.5, True, TEAL, 2, "")]
        for label, value, url in rows:
            if value:
                fields.append((label + "   " + str(value), 10, False, TEAL if url else NAVY, 1.45, url))
        # Measure wrapped lines only where a page break is possible.
        height = 6
        for field in fields:
            self.style(field[1], field[2])
            if "\n" not in field[0] and self.get_string_width(self.clean(field[0])) < W-3:
                height += field[1]*.49 + field[4]
            else:
                height += self.para(*field, measure=True)
            if height > 253:
                break
        self.room(height if height <= 253 else 36)
        self.block(16, self.get_y(), W, .45, (184, 203, 215))
        self.ln(3)
        for field in fields:
            self.para(*field)
        self.ln(3)

    def chart(self, title, pairs):
        if not pairs:
            return
        self.room(25)
        self.para(title, 12, True, gap=1)
        for label, score in pairs:
            self.style(9.5)
            label = self.clean(label)
            height = 4.5 if self.get_string_width(label)<69 else self.multi_cell(72,4.5,label,dry_run=True,output="HEIGHT")
            self.room(height+3)
            y = self.get_y()
            self.set_xy(16, y)
            self.multi_cell(72, 4.5, label)
            self.block(91, y+1, 81, 3, LIGHT)
            if score > 0:
                self.block(91, y+1, 8.1*min(10, score), 3, band(score))
            self.style(9, True)
            self.text(176, y+3.6, f"{score:.1f}/10")
            self.set_xy(16, y+height+2)
        self.ln(3)


def band(score):
    return AMBER if score < 5 else (54, 96, 158) if score < 7.5 else TEAL


COACH = {
    "Relevance":"Lead with your decision and connect it to the question's constraint.",
    "Communication clarity":"Use two short sentences, one for the action and one for the reason.",
    "Completeness":"State what changed and how you would verify it.",
    "Technical knowledge evidence":"Name an alternative and a test that distinguishes it from your choice.",
    "Behavioral competency":"Describe who was affected and how you checked their response.",
    "STAR":"Separate the situation, task, your action and the result."
}


def overview(pdf, info, total, topics, answers):
    report = info.get("report") or {}
    dimensions = report.get("dimensions") or {}
    pdf.section_title("Interview performance")
    y = pdf.get_y()
    pdf.block(16, y, W, 34, LIGHT)
    pdf.style(10, True, MUTED)
    pdf.text(21, y+10, "OVERALL PRACTICE SCORE")
    pdf.style(10)
    pdf.text(21, y+18, "Average of submitted answers on a 0 to 10 scale")
    pdf.style(9, True, band(total))
    pdf.text(21, y+26, "Focus first" if total<5 else "Keep practising" if total<7.5 else "Try a harder follow-up")
    pdf.set_line_width(2.2)
    pdf.set_draw_color(206,220,229)
    pdf.ellipse(151,y+4,26,26)
    pdf.set_draw_color(*band(total))
    if total>=10:
        pdf.ellipse(151,y+4,26,26)
    elif total>0:
        pdf.arc(151,y+4,26,270,270+total*36)
    pdf.set_line_width(.2)
    pdf.style(16,True)
    value = f"{total:.1f}"
    pdf.text(164-pdf.get_string_width(value)/2,y+19,value)
    pdf.set_y(y+38)
    details = [info.get(k) for k in ("candidate_name","role","company")]
    pdf.para("   /   ".join(x for x in details if x), 11, True)
    status = (report.get("status") or info.get("status") or "").replace("_"," ").title()
    date = info.get("created_at")
    counts = [str(report[k])+" "+k for k in ("asked","answered","planned") if k in report]
    pdf.para("   |   ".join(filter(None,[date.strftime("%d %b %Y") if date else "",
        (info.get("difficulty") or "").title(), status, ", ".join(counts or [f"{len(answers)} answered"])])),9,color=MUTED,gap=4)
    ordered = sorted(topics.items(), key=lambda item:item[1])
    if ordered:
        first = "Start with" if ordered[0][1]<7.5 else "Extend your practice in"
        pdf.para(f"{first} {ordered[0][0]} ({ordered[0][1]:g}/10). " +
                 (f"Your highest topic score was {ordered[-1][0]} ({ordered[-1][1]:g}/10)." if len(ordered)>1 else ""),10,True)
    pdf.chart("Topic scores", ordered)
    pdf.chart("Evaluation dimensions", list(dimensions.items()))
    pdf.para("Practice priority    /    Amber below 5: high     /    Blue 5 to under 7.5: medium     /    Teal 7.5 and above: low",9,color=MUTED)
    pdf.para("The answer rubric flags individual signals below 7 for review. Practice levels use topic averages and reserve advanced work for 7.5 or higher.",9,color=MUTED)
    if report.get("criteria"):
        pdf.para(report["criteria"],9,color=MUTED)
    pdf.para("STAR means situation, task, action and result. These signals describe wording and evidence in this session. They do not predict hiring decisions or verify factual accuracy.",9,color=MUTED)


def analysis(pdf, answers):
    from collections import defaultdict
    evidence = defaultdict(list)
    for n,a in enumerate(answers,1):
        for key,value in (a.get("dimensions") or {}).items():
            evidence[key].append((value,n))
    rows = []
    for label,positive in [("Strength",True),("Review",False)]:
        ranked = []
        for key,pairs in evidence.items():
            values = [(v,n) for v,n in pairs if (v>=7)==positive]
            if values:
                value,n = max(values) if positive else min(values)
                ranked.append((len(values),value if positive else -value,key,n,value,len(pairs)))
        for count,_,key,n,value,base in sorted(ranked,reverse=True)[:2]:
            quote = " ".join((answers[n-1].get("answer") or "").split())
            excerpt = quote[:85]+("..." if len(quote)>85 else "")
            detail = f'{key} scored {value:g}/10 in Q{n}. '
            if positive:
                detail += f'Answer excerpt: "{excerpt}"'
            else:
                detail += f'Below 7 in {count} of {base} applicable answers. '+COACH.get(key,"Rehearse an example.")
            rows.append((label,detail,""))
    pdf.group("Strengths and areas to improve",rows or [("Evidence","No per-answer dimension breakdown was saved.","")])


def review(pdf, answers, ungraded):
    pdf.section_title("Question-by-question review",90)
    for n,item in enumerate(answers,1):
        topic = item.get("topic") or "General"
        question, answer = item.get("question") or "", item.get("answer") or ""
        dims = item.get("dimensions") or {}
        strong = [k for k,v in dims.items() if v>=7]
        gaps = sorted((v,k) for k,v in dims.items() if v<7)
        _,task,_,follow,_ = roadmap.drill(topic,question,answer)
        focus = COACH.get(gaps[0][1],"") if gaps else ""
        if topic.casefold()=="role fit":
            outline = "I am drawn to [role requirement]. In [project], I used [skill] to [action]. I verified [outcome] by [check]."
        elif "release" in question.lower() and "situational" in topic.lower():
            outline = "I would inspect [failed check] before deciding. If [risk] affects users, I would pause the release until [verification] passes."
        elif "testing" in topic.lower() and "explain" in question.lower():
            outline = "A test covers [case] but can miss [other input]. I would use [analogy] and ask the listener to describe the risk."
        elif "STAR" in dims:
            outline = "[Situation] led to [task]. I chose [action] because [reason]. I checked [result] using [evidence]."
        elif "Technical knowledge evidence" in dims:
            outline = "Given [constraint], I would choose [approach] over [alternative]. I would check [expected result] with [test]."
        else:
            outline = item.get("suggested_answer") or "I would choose [action] because [reason] and check [outcome]."
        if not answer.strip():
            focus = "Start with a direct response."
        elif "teamwork" in topic.lower() and not re.search(r"\b(their|they|listen\w*|others?|colleague)\b",answer,re.I):
            focus = "Make the other person's concern explicit before explaining the compromise."
        elif "postpone" in answer.lower() and "release" in question.lower() and not re.search(
                r"\b(until|once|when|after|if)\b",answer,re.I):
            focus = "You proposed postponement. Make the restart condition explicit."
        score = item.get("score")
        fields = [("Question",question,""),("Your answer",answer or "No response recorded.",""),
                  ("Rubric","  /  ".join(f"{k} {v:g}/10" for k,v in dims.items()),""),
                  ("Strong signals",", ".join(strong) if dims else item.get("strengths"),""),
                  ("Feedback",item.get("feedback"),""),
                  ("Next step",(focus+" "+task).strip() if dims else item.get("improvement_tip") or task,""),
                  ("Answer outline (illustrative)",outline,""),("Follow-up",follow,"")]
        pdf.group(f"{n:02}    {topic}    /    "+(f"{score:g}/10" if score is not None else "Unscored"),fields)
    for q in ungraded:
        pdf.group(f"Unanswered    /    {q.get('topic') or 'General'}",[("Question",q.get("question"),""),
                  ("Practice","Try this prompt in your next mock. Excluded from the average.","")])


def complete_rows(info, topics, saved, answers):
    prior = {r["topic"]:r for r in saved if r.get("topic")}
    if topics and set(prior)==set(topics) and all(r.get("reason") and r.get("steps") and
            r.get("duration") in ("1-2 hours","2-3 hours","3-4 hours") and
            all(r.get(k) for k in ("stage","exercise","focus","milestone","resources","priority"))
            and r.get("average_score")==topics[r["topic"]] for r in prior.values()):
        return sorted(prior.values(), key=lambda r:r["average_score"])
    scores = {k:r["average_score"] for k,r in prior.items() if r.get("average_score") is not None}
    scores.update(topics)
    defaults = roadmap.interview(scores,"hr",None,None,role=info.get("role") or "")
    roadmap.personalize(defaults,answers,info,info.get("history_details") or [])
    for row in defaults:
        old = prior.get(row["topic"],{})
        row["resources"] = list(dict.fromkeys(row["resources"]+(old.get("resources") or [])))
        if old.get("exercise") and old["exercise"] != row["exercise"]:
            row["saved_exercise"] = old["exercise"]
        if old.get("ai_tip"):
            row["ai_tip"] = old["ai_tip"]
    return defaults


def learning(pdf, rows):
    pdf.section_title("Personalized practice roadmap",96)
    pdf.para("Start at the level shown. Use earlier steps for revision and finish with the completion check. Times are planning estimates.",color=MUTED)
    books = dict(roadmap.BOOKS)
    for n,row in enumerate(rows,1):
        parts = [("Start",row["stage"]+"   /   "+row["duration"],""),("Reason",row.get("reason"),""),
                 ("Objective",row["focus"],""),("Practice",row["exercise"],""),
                 ("Original exercise",row.get("saved_exercise"),"")]
        parts.extend((level,step,"") for level,step in zip(LEVELS,row["steps"]))
        parts.extend([("Milestone",row["milestone"],""),("Optional AI tip",row.get("ai_tip"),"")])
        parts.extend(("Open resource" if title in books else "Saved resource",title,books.get(title,""))
                     for title in row["resources"])
        pdf.group(f"{n:02}    {row['topic']}    /    {row['priority']} priority    /    {row['average_score']}/10",parts)


def schedule(rows):
    weeks = []
    low = high = 0
    for row in rows:
        a,b = map(int,re.findall(r"\d+",row["duration"]))
        low += a
        high += b
        if not weeks or weeks[-1][0]+b > 6:
            weeks.append([0,[]])
        weeks[-1][0] += b
        weeks[-1][1].append(row)
    return low,high,weeks



def trend(pdf, points):
    y = pdf.get_y()+7
    pdf.set_line_width(.25)
    for tick in (0,5,10):
        h = y+3*(10-tick)
        pdf.set_draw_color(205,218,229)
        pdf.line(27,h,193,h)
        pdf.style(8,False,MUTED)
        pdf.text(18,h+1,str(tick))
    prev = None
    pdf.set_line_width(.8)
    for i,(label,value) in enumerate(points):
        x = 43+132*i/(len(points)-1)
        h = y+3*(10-value)
        pdf.set_draw_color(*TEAL)
        if prev:
            pdf.line(*prev,x,h)
        prev = x,h
        pdf.set_fill_color(*TEAL)
        pdf.ellipse(x-1.4,h-1.4,2.8,2.8,"F")
        for caption,pos in [(f"{value:.1f}/10",h-3),(label,y+36)]:
            pdf.style(9,True if pos<h else False)
            pdf.text(x-pdf.get_string_width(caption)/2,pos,caption)
    pdf.set_line_width(.2)
    pdf.set_y(y+40)


def timeline(pdf, info, total, rows):
    low,high,weeks = schedule(rows)
    pdf.section_title("Weekly preparation plan",min(125,42+11*len(weeks)+8*len(rows)))
    if weeks:
        unit = "week" if len(weeks)==1 else "weeks"
        pdf.para(f"{low}-{high} hours in total    /    {len(weeks)} {unit}    /    Up to 6 hours per week",11,True,TEAL)
        pdf.para("Suggested pace only. Within each time block, practise the task, revise once and finish with a mock answer. Tick the box when you meet the roadmap milestone.",color=MUTED)
        for i,(hours,batch) in enumerate(weeks,1):
            pdf.room(10+7*len(batch))
            pdf.para(f"Week {i}    /    Up to {hours} hours",11,True,TEAL,gap=1)
            for r in batch:
                pdf.room(12)
                pdf.set_draw_color(*MUTED)
                pdf.rect(17,pdf.get_y()+.6,3.4,3.4)
                pdf.set_x(22)
                pdf.style(10)
                pdf.multi_cell(W-6,5,pdf.clean(f"{r['topic']} ({r['duration']})   /   {r['focus']}"),new_x="LMARGIN",new_y="NEXT")
                pdf.ln(1.5)
            pdf.ln(2)
    else:
        pdf.para("No scored topics available for scheduling.")
    history = info.get("history") or []
    pdf.section_title("Previous interview comparison",118 if history else 34)
    if info.get("status")=="ended_early":
        pdf.para("This interview ended early. A partial score is not compared with complete interviews.")
    elif not history:
        pdf.para("No earlier completed AI interview matches this role, difficulty and planned question count.")
    else:
        delta = total-history[0][1]
        pdf.para(f"{delta:+.1f} points versus the previous matching interview on a 10-point scale.",11,True,TEAL if delta>=0 else AMBER)
        trend(pdf,[(d.strftime("%d %b %Y"),s) for d,s in reversed(history)]+[("This session",total)])
        pdf.para("Up to three previous completed AI interviews in start order, matched by role, difficulty and planned question count. Questions and companies can differ. Changes alone do not establish learning.",9,color=MUTED)
        details = info.get("history_details") or []
        for key,label in [("topic_breakdown","Topics"),("dimensions","Dimensions")]:
            prior = details[0].get(key,{}) if details else {}
            changes = []
            for name,value in ((info.get("report") or {}).get(key) or {}).items():
                if isinstance(prior.get(name),(int,float)):
                    changes.append(f"{name} {value-prior[name]:+.1f}")
            if changes:
                pdf.para(label+" vs previous    /    "+"    /    ".join(changes),9.5,True)
        repeated = [r["topic"] for r in rows if r["average_score"]<5 and details and
                    all(isinstance(v,(float,int)) and v<5 for v in
                        [(h.get("topic_breakdown") or {}).get(r["topic"]) for h in details])]
        if repeated:
            pdf.para("Below 5 across all displayed interviews    /    "+", ".join(repeated),10,True,AMBER)
    if rows:
        pdf.room(35)
        pdf.para("Next interview goals",13,True)
        for r in rows[:2]:
            pdf.para(r["topic"]+"    /    "+r["milestone"])
        pdf.para("Use a new example for each prompt. Compare the evidence in your answers before comparing scores.",9,color=MUTED)


def render(info, total, topics, saved, answers, directory):
    pdf = Report(info["id"])
    report = info.get("report") or {}
    topics = report.get("topic_breakdown") or topics
    info = {**info,"report":{**report,"topic_breakdown":topics}}
    rows = complete_rows(info,topics,saved or [],answers)
    overview(pdf,info,total,topics,answers)
    analysis(pdf,answers)
    review(pdf,answers,report.get("unanswered") or [])
    learning(pdf,rows)
    timeline(pdf,info,total,rows)
    path = Path(directory) / f"InterviewIQ_Report_Session_{info['id']}.pdf"
    pdf.output(str(path))
    return str(path)
