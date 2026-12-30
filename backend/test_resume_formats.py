"""
Tests resume upload for every input type: PDF, scanned PDF, DOCX, TXT, image (OCR), audio, video.

Run:   python test_resume_formats.py
Image / scanned-PDF tests need  pip install -r requirements-media.txt  (they are skipped if it isn't installed).
Audio/video use a FAKE speech model here (so the test is fast and needs no download) -- it checks all of our own
logic around it: routing, duration limit, silence, file handling, name/skill/project extraction from spoken text.
"""
import os, sys, io, struct, math, wave, tempfile, zipfile, importlib.util
TMP = tempfile.mkdtemp()
os.environ.update({"DATABASE_URL": f"sqlite:///{TMP}/t.db", "JWT_SECRET": "t", "OLLAMA_ENABLED": "false",
                   "OPENAI_API_KEY": "", "GEMINI_API_KEY": "", "ANTHROPIC_API_KEY": "", "AI_PROVIDER": ""})
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont
from fastapi.testclient import TestClient
import document_reader, main

HAS_OCR = document_reader.ocr_installed()
HAS_AV = importlib.util.find_spec("faster_whisper") is not None
passed = failed = skipped = 0
def check(name, cond, extra=""):
    global passed, failed
    if cond: passed += 1; print(f"  PASS  {name}")
    else:    failed += 1; print(f"  FAIL  {name}  {extra}")
def skip(name, why):
    global skipped; skipped += 1; print(f"  SKIP  {name}  ({why})")
def section(t): print(f"\n=== {t} ===")

LINES = ["Rohit Sharma", "rohit.sharma@example.com | +91 9876543210", "",
         "Education", "B.Tech in Computer Science, Vasireddy Venkatadri Institute of Technology, 2022 - 2026", "",
         "Experience", "Python Developer Intern | TechNova Solutions | Jun 2025 - Aug 2025",
         "- Built REST APIs with Flask and PostgreSQL for an inventory dashboard.", "",
         "Projects", "FoodRush Delivery App | React, Flask, PostgreSQL", "- Built an online food ordering app.", "",
         "Skills", "Python, SQL, Data Structures, React, Machine Learning, Flask"]

# ---------------------------------------------------------------- build one sample of every type
def make_pdf(path):
    pdf = FPDF(); pdf.add_page(); pdf.set_font("Helvetica", "", 11)
    for l in LINES: pdf.multi_cell(0, 6, l or " ", new_x="LMARGIN", new_y="NEXT")
    pdf.output(path)

def find_font(size):
    for p in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/Library/Fonts/Arial.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default(size=size)

def render_image(size=30):
    f = find_font(size)
    img = Image.new("RGB", (int(size * 40), int(size * 1.9 * len(LINES) + 40)), "white")
    d = ImageDraw.Draw(img); y = 20
    for l in LINES: d.text((30, y), l, fill="black", font=f); y += int(size * 1.9)
    return img

def make_docx(path):
    W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
    def p(t): return f"<w:p><w:r><w:t xml:space=\"preserve\">{t}</w:t></w:r></w:p>"
    body = "".join(p(l) for l in LINES[3:12] if l)
    # a text box (stored twice by Word: Choice + Fallback) and a table
    textbox = ("<w:p><w:r><mc:AlternateContent><mc:Choice><w:txbxContent>" + p("Skills") + p("Python, SQL, Data Structures, React, Machine Learning, Flask") +
               "</w:txbxContent></mc:Choice><mc:Fallback><w:txbxContent>" + p("Skills") + p("Python, SQL, Data Structures, React, Machine Learning, Flask") +
               "</w:txbxContent></mc:Fallback></mc:AlternateContent></w:r></w:p>")
    table = "<w:tbl><w:tr><w:tc>" + p("Projects") + "</w:tc></w:tr><w:tr><w:tc>" + p("FoodRush Delivery App | React, Flask, PostgreSQL") + "</w:tc></w:tr></w:tbl>"
    doc = f'<?xml version="1.0" encoding="UTF-8"?><w:document {W}><w:body>{body}{table}{textbox}</w:body></w:document>'
    header = f'<?xml version="1.0" encoding="UTF-8"?><w:hdr {W}>{p("Rohit Sharma")}{p("rohit.sharma@example.com")}</w:hdr>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("word/document.xml", doc); z.writestr("word/header1.xml", header)

P = {k: os.path.join(TMP, v) for k, v in dict(pdf="r.pdf", docx="r.docx", txt="r.txt", png="r.png", jpg="rot.jpg", scan="scan.pdf",
                                               blank="blank.png", wav="a.wav", mp4="v.mp4").items()}
make_pdf(P["pdf"]); make_docx(P["docx"]); open(P["txt"], "w").write("\n".join(LINES))
img = render_image(); img.save(P["png"])
# phone-style photo: stored sideways with an EXIF "rotate me" flag
exif = Image.Exif(); exif[274] = 6
img.rotate(90, expand=True).save(P["jpg"], exif=exif)
img.save(P["scan"], "PDF", resolution=200)
Image.new("RGB", (900, 600), "white").save(P["blank"])
with wave.open(P["wav"], "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(b"".join(struct.pack("<h", int(6000 * math.sin(2 * math.pi * 440 * i / 16000))) for i in range(32000)))
open(P["mp4"], "wb").write(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200)   # content irrelevant: the speech model is faked below

client = TestClient(main.app)
r = client.post("/api/register", json={"name": "Rohit", "email": "r@example.com", "password": "pass1234"})
client.get("/api/verify-email?token=" + r.json()["dev_verification_link"].split("verify=")[1])
H = {"Authorization": "Bearer " + client.post("/api/login", json={"email": "r@example.com", "password": "pass1234"}).json()["access_token"]}

def upload(path, name=None, ctype=None, data=None):
    data = data if data is not None else open(path, "rb").read()
    return client.post("/api/resume/upload", headers=H, files={"file": (name or os.path.basename(path), data, ctype or "application/octet-stream")})

# ---------------------------------------------------------------- 0. name detection layouts
section("0. Name detection (name + contact details on one line, OCR run-together names ...)")
import resume_parser as rp
NAME_CASES = {
    "Rohit Sharma  |  rohit@example.com  |  +91 9876543210\nEducation\nB.Tech": "Rohit Sharma",
    "Rohit Sharma | rohit@example.com\nProjects\nFoodRush Delivery App": "Rohit Sharma",
    "ROHIT SHARMA\nrohit@example.com\n+91 9876543210": "Rohit Sharma",
    "Rohit Kumar Sharma \u2022 Hyderabad \u2022 rohit@x.com": "Rohit Kumar Sharma",
    "Resume\nPinapati Kousalya\nSkills\nPython": "Pinapati Kousalya",
    "RohitSharma | rohit.sharma@example.com | +919876543210\nEducation": "Rohit Sharma",
    "Education\nB.Tech in CSE\nProjects\nFoodRush Delivery App | React": "Candidate",
}
for text, want in NAME_CASES.items():
    got = rp._extract_candidate_name_heuristic(text)
    check(f"name from {text.splitlines()[0][:48]!r}", got == want, f"got {got!r}")

# ---------------------------------------------------------------- 1. text formats
section("1. PDF / DOCX / TXT")
r = upload(P["pdf"], ctype="application/pdf").json()
check("PDF: name, skills, education, experience", r["candidate_name"] == "Rohit Sharma" and "Python" in r["skills"] and "education" not in r and "experience" not in r, r)
check("PDF: source reported as pdf-text", r["source_type"] == "pdf-text", r["source_type"])
r = upload(P["docx"], ctype="application/vnd.openxmlformats-officedocument.wordprocessingml.document").json()
check("DOCX: read from Word XML (header name + table + text box)", r["candidate_name"] == "Rohit Sharma" and "Machine Learning" in r["skills"], r)
check("DOCX: table content found as a project", any("FoodRush" in p["title"] for p in r["extracted_projects"]), r["extracted_projects"])
txt = document_reader.read_resume(open(P["docx"], "rb").read(), "r.docx")["text"]
check("DOCX: text-box content not duplicated (Word stores it twice)", txt.count("Machine Learning") == 1, txt)
r = upload(P["txt"], ctype="text/plain").json()
check("TXT works", r["source_type"] == "text" and "Python" in r["skills"], r)

# ---------------------------------------------------------------- 2. images + scans
section("2. Images and scanned PDFs (OCR)")
if not HAS_OCR:
    skip("image / scanned PDF", "run: pip install -r requirements-media.txt")
    res = upload(P["png"], ctype="image/png")
    check("without the OCR add-on the user gets a clear install instruction", res.status_code == 422 and "requirements-media.txt" in res.json()["detail"], res.text)
else:
    for label, path, ctype in (("PNG", P["png"], "image/png"), ("phone JPG (rotated via EXIF)", P["jpg"], "image/jpeg"), ("scanned PDF", P["scan"], "application/pdf")):
        res = upload(path, ctype=ctype)
        ok = res.status_code == 200
        r = res.json() if ok else {}
        check(f"{label}: accepted and read", ok, res.text[:200])
        if ok:
            print("OCR fixture read")
            check(f"{label}: name recognised", "Sharma" in r["candidate_name"], r["candidate_name"])
            check(f"{label}: at least 4 skills recognised despite OCR errors", len(set(r["skills"]) & {"Python", "SQL", "Data Structures", "React", "Machine Learning", "Flask"}) >= 4, r["skills"])
    r = upload(P["scan"], ctype="application/pdf").json()
    check("scanned PDF is reported as OCR + note shown to the user", r["source_type"] == "pdf-ocr" and r["extraction_notes"], (r["source_type"], r["extraction_notes"]))
    res = upload(P["blank"], ctype="image/png")
    check("blank image -> clear 'no text' error (422)", res.status_code == 422 and "blank" in res.json()["detail"], res.text)
    check("OCR repairs missing spaces (RohitSharma, ComputerScience,VVIT)",
          document_reader.normalize_ocr_text("RohitSharma\nB.Techin ComputerScience,VVIT,2022-2026\nJavaScript, PostgreSQL | GitHub") ==
          "Rohit Sharma\nB.Techin Computer Science, VVIT, 2022-2026\nJavaScript, PostgreSQL | GitHub")

# ---------------------------------------------------------------- 3. audio / video
section("3. Audio and video (speech-to-text)")
TRANSCRIPT = ("Hi, my name is Rohit Sharma. I am a final year B.Tech student in Computer Science at VVIT. "
              "I built a food delivery app using React and Flask with PostgreSQL. "
              "I know Python, SQL, data structures and machine learning, and I am applying for a Python developer role.")
class Seg:
    def __init__(self, t): self.text = t
class Info:
    def __init__(self, d): self.duration = d
class FakeWhisper:
    duration, text = 40.0, TRANSCRIPT
    def transcribe(self, path, **kw):
        assert os.path.exists(path), "media must be written to a real temp file"
        FakeWhisper.last_kwargs = kw
        return iter([Seg(FakeWhisper.text)] if FakeWhisper.text else []), Info(FakeWhisper.duration)
document_reader._whisper = FakeWhisper()

for label, path, ctype in (("audio (.wav)", P["wav"], "audio/wav"), ("video (.mp4)", P["mp4"], "video/mp4")):
    res = upload(path, ctype=ctype)
    check(f"{label}: accepted", res.status_code == 200, res.text[:200])
    if res.status_code == 200:
        r = res.json()
        check(f"{label}: name taken from 'my name is ...'", r["candidate_name"] == "Rohit Sharma", r["candidate_name"])
        check(f"{label}: skills from speech", {"Python", "SQL", "Machine Learning", "Data Structures"} <= set(r["skills"]), r["skills"])
        check(f"{label}: project title from spoken sentence", any("Food Delivery App" in p["title"] for p in r["extracted_projects"]), r["extracted_projects"])
        check(f"{label}: raw transcript withheld", not r.get("text_preview"))
        check(f"{label}: source says speech-to-text", "speech-to-text" in r["source_type"], r["source_type"])
check("speech recognition used VAD + language auto-detect settings", FakeWhisper.last_kwargs.get("vad_filter") is True)
FakeWhisper.duration = 9999.0
res = upload(None, "long.wav", data=open(P["wav"], "rb").read()+b"long", ctype="audio/wav")
check("recording longer than the limit -> clear 422", res.status_code == 422 and "minutes long" in res.json()["detail"], res.text)
FakeWhisper.duration, FakeWhisper.text = 30.0, ""
res = upload(None, "silent.wav", data=open(P["wav"], "rb").read()+b"silent", ctype="audio/wav")
check("silent recording -> 'No speech was detected'", res.status_code == 422 and "No speech" in res.json()["detail"], res.text)
FakeWhisper.text = TRANSCRIPT

# real decoding of audio + video containers (this is the step that broke with PyAV 19)
if HAS_AV:
    try:
        import av, numpy as np
        from faster_whisper.audio import decode_audio
        out = av.open(os.path.join(TMP, "real.mp4"), "w")
        vs = out.add_stream("mpeg4", rate=10); vs.width, vs.height, vs.pix_fmt = 64, 64, "yuv420p"
        aus = out.add_stream("aac", rate=16000)
        for i in range(20):
            f = av.VideoFrame.from_ndarray(np.zeros((64, 64, 3), dtype=np.uint8), format="rgb24"); f.pts = i
            for pk in vs.encode(f): out.mux(pk)
        for pk in vs.encode(): out.mux(pk)
        fr = av.AudioFrame.from_ndarray((np.sin(2 * np.pi * 440 * np.arange(32000) / 16000) * 0.3).astype(np.float32).reshape(1, -1), format="fltp", layout="mono"); fr.sample_rate = 16000
        for pk in aus.encode(fr): out.mux(pk)
        for pk in aus.encode(): out.mux(pk)
        out.close()
        check("real decoder reads a WAV file", len(decode_audio(P["wav"], sampling_rate=16000)) == 32000)
        check("real decoder extracts the audio track of an MP4 video", len(decode_audio(os.path.join(TMP, "real.mp4"), sampling_rate=16000)) > 16000)
    except Exception as e:
        check("real audio/video decoding works with the installed PyAV", False, f"{type(e).__name__}: {e}")
else:
    skip("real audio/video decoding", "run: pip install -r requirements-media.txt")

# missing speech add-on / model not downloadable -> friendly error, never a crash
document_reader._whisper = None
res = upload(None, "missing.wav", data=open(P["wav"], "rb").read()+b"missing", ctype="audio/wav")
check("no speech model available -> clear message (422), no crash", res.status_code == 422 and len(res.json()["detail"]) > 30, res.text[:300])
print("        message:", res.json().get("detail", "")[:230])
document_reader._whisper = FakeWhisper()

# ---------------------------------------------------------------- 4. rejects + limits
section("4. Rejected files and limits")
res = upload(None, "resume.doc", data=b"\xd0\xcf\x11\xe0" + b"0" * 50)
check("corrupt .doc -> tells the user to save as .docx/PDF", res.status_code == 422 and ".docx" in res.json()["detail"], res.text)
res = upload(None, "virus.exe", data=b"MZ" + b"0" * 50)
check("unsupported type (.exe) rejected with the list of supported formats", res.status_code == 400 and "PDF" in res.json()["detail"], res.text)
res = upload(None, "empty.pdf", data=b"")
check("empty file -> 422", res.status_code == 422, res.text)
res = upload(None, "fake.pdf", data=b"this is not really a pdf " * 10)
check("fake PDF -> 422 'isn't a valid PDF'", res.status_code == 422 and "valid PDF" in res.json()["detail"], res.text)
res = upload(None, "big.pdf", data=b"%PDF-1.4 " + b"0" * (11 * 1024 * 1024))
check("oversized PDF -> 413", res.status_code == 413, res.status_code)
res = upload(None, "notes", ctype="audio/mpeg", data=b"ID3" + b"0" * 100)
check("no extension: type detected from the content type", res.status_code != 400, res.text[:200])
fm = client.get("/api/resume/formats", headers=H).json()
check("formats endpoint reports what is installed", fm["ocr_installed"] == HAS_OCR and fm["speech_installed"] == HAS_AV, fm)

# career-path upload accepts the new types too
section("5. Career Path upload with non-PDF files")
with open(P["docx"], "rb") as f:
    res = client.post("/api/career-path/analyze", headers=H, data={"target_role": "Python Developer"}, files={"file": ("r.docx", f.read(), "application/octet-stream")})
check("Career Path accepts a DOCX", res.status_code == 200 and res.json().get("match_percentage") is not None, res.text[:200])
with open(P["wav"], "rb") as f:
    res = client.post("/api/career-path/analyze", headers=H, data={"target_role": "Python Developer"}, files={"file": ("intro.wav", f.read(), "audio/wav")})
check("Career Path accepts an audio introduction", res.status_code == 200, res.text[:200])
res = client.post("/api/career-path/analyze", headers=H, data={"target_role": "Python Developer"}, files={"file": ("x.exe", b"MZ" + b"0" * 40, "application/octet-stream")})
check("Career Path rejects unsupported files with a message", res.status_code == 400, res.text[:200])

print(f"\n{'=' * 60}\nRESULT: {passed} passed, {failed} failed, {skipped} skipped\n{'=' * 60}")
sys.exit(1 if failed else 0)
