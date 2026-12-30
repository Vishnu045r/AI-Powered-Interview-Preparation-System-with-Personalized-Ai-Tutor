"""
Resume input reader: PDF, DOC, DOCX, TXT, images, audio and video  ->  plain text.

    PDF    text layer via PDFium or pdfplumber; if the PDF is a SCAN (no text layer) its pages are OCR'd
    DOCX   read directly from the Word XML (no extra package needed)
    TXT    plain text
    Image  OCR (RapidOCR, runs locally on your laptop -- works offline)
    Audio  speech-to-text (faster-whisper, local/offline after a one-time model download;
           optional online fallback through the OpenAI Whisper API if OPENAI_API_KEY is set)
    Video  the audio track is transcribed the same way (a spoken video resume / introduction)

Only PDF/DOCX/TXT work with the base install. Images, scans, audio and video need the optional add-ons in
requirements-media.txt; if they are missing, the user gets a clear message saying exactly what to install.

Everything is turned into text first, and then the SAME resume understanding (resume_parser.py) runs on it.
"""

import io
import local_ocr
import legacy_doc
import importlib.util
import struct
import subprocess
import os
import re
import tempfile
import threading
import zipfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple


class UnsupportedFileError(ValueError):
    """The file type isn't supported (or is too large)."""


class FileTooLargeError(UnsupportedFileError):
    """The file is bigger than the limit for its type."""


class ExtractionError(RuntimeError):
    """The file is supported but no usable text could be read from it (or a required add-on is missing)."""


class _Unavailable(Exception):
    """Internal: one backend (e.g. the local speech model) can't be used; the next one is tried."""


MB = 1024 * 1024

KINDS: Dict[str, set] = {
    "pdf": {".pdf"},
    "docx": {".docx"},
    "doc": {".doc"},
    "text": {".txt", ".md"},
    "image": {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"},
    "audio": {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".flac", ".opus", ".wma"},
    "video": {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".wmv"},
}
MAX_MB = {"doc": 10, "pdf": 10, "docx": 10, "text": 1, "image": 15, "audio": 60, "video": 250}

OCR_MAX_PAGES = int(os.getenv("OCR_MAX_PAGES", "12") or 12)             # scanned-PDF pages to OCR
MAX_MEDIA_SECONDS = int(os.getenv("MAX_MEDIA_SECONDS", "600") or 600)  # longest audio/video accepted (10 min)

SUPPORTED_TEXT = "PDF, DOCX, TXT, an image (PNG/JPG), audio (MP3/WAV/M4A) or video (MP4/MOV/WEBM)"


# ---------------------------------------------------------------------------
# Type detection
# ---------------------------------------------------------------------------

def detect_kind(filename: str, content_type: str = "") -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    for kind, exts in KINDS.items():
        if ext in exts:
            return kind
    ctype = (content_type or "").lower()
    if ctype=="application/msword":
        return "doc"
    if ctype == "application/pdf":
        return "pdf"
    if ctype == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return "docx"
    if ctype == "text/plain":
        return "text"
    for prefix in ("image", "audio", "video"):
        if ctype.startswith(prefix + "/"):
            return prefix
    shown = ext or (filename or "this file")
    raise UnsupportedFileError(f"'{shown}' isn't a supported resume format. Please upload {SUPPORTED_TEXT}.")


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def sniff(data,filename,content_type):
    if data.startswith(b"%PDF-"):return "pdf"
    if data.startswith(bytes.fromhex("d0cf11e0a1b11ae1")):return "doc"
    if data.startswith(b"PK\x03\x04"):return "docx"
    if data.startswith((b"\xff\xd8\xff",b"\x89PNG",b"II*\x00",b"MM\x00*",b"BM")):return "image"
    return detect_kind(filename,content_type)


def read_resume(file_bytes: bytes, filename: str, content_type: str = "") -> Dict[str, Any]:
    """Returns {'text', 'kind', 'method', 'notes'}. Raises UnsupportedFileError / ExtractionError with a
    human-readable message that can be shown to the user as-is."""
    kind = sniff(file_bytes,filename,content_type)
    if not file_bytes:
        raise ExtractionError("The uploaded file is empty.")
    limit = MAX_MB[kind]
    if len(file_bytes) > limit * MB:
        raise FileTooLargeError(f"This file is {len(file_bytes) / MB:.0f} MB; the limit for {kind} files is {limit} MB.")

    notes: List[str] = []
    if kind == "pdf":
        text, method = _read_pdf(file_bytes, notes)
    elif kind == "doc":
        try:
            text, method = legacy_doc.read(file_bytes), "doc"
        except PermissionError:
            raise ExtractionError("Unlock this Word file and upload a password-free copy.")
        except (KeyError, IndexError, ValueError, struct.error):
            raise ExtractionError("Damaged or unsupported .doc. Save as .docx and retry.")
    elif kind == "docx":
        text, method = _read_docx(file_bytes), "docx"
    elif kind == "text":
        text, method = _decode_text(file_bytes), "text"
    elif kind == "image":
        text, method = _read_image(file_bytes), "image-ocr"
    else:  # audio / video
        text, method = _read_media(file_bytes, filename, kind)
        method = f"{kind}-speech-to-text ({method})"

    if len(text.strip()) < 20:
        hint = {
            "image": " Try a sharper, higher-resolution image with the whole resume visible.",
            "audio": " Speak clearly and make sure the recording has sound.",
            "video": " Make sure the video has a clear spoken audio track.",
        }.get(kind, "")
        raise ExtractionError("Couldn't read any text from this file." + hint)
    return {"text": text, "kind": kind, "method": method, "notes": notes}


# ---------------------------------------------------------------------------
# PDF  (text layer first, OCR for scanned PDFs)
# ---------------------------------------------------------------------------

_pdf_lock = threading.RLock()


def _pdf_text(data: bytes) -> str:
    # PDFium is a dependency of pdfplumber. Serialize its native calls, including scan rendering.
    try:
        import pypdfium2 as pdfium
        parts = []
        with _pdf_lock, pdfium.PdfDocument(data) as pdf:
            for i in range(len(pdf)):
                page = pdf[i]
                try:
                    textpage = page.get_textpage()
                    try:
                        parts.append(textpage.get_text_bounded().replace("\r\n", "\n"))
                    finally:
                        textpage.close()
                finally:
                    page.close()
        text = "\n".join(parts)
        if len(text.strip()) >= 40 and "\ufffd" not in text and "\x00" not in text:
            return text
    except Exception:
        pass  # Keep the old path for unsupported PDFs and installations.
    import pdfplumber
    parts = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            parts.append(page.extract_text() or "")
    return "\n".join(parts)


def _readable(text):
    chars="".join(text.split())
    return (len(chars)>=15 and sum(c.isalnum() for c in chars)>=.55*len(chars)
            and text.count("\ufffd")<2 and "(cid:" not in text and "\x00" not in text)


def _ordered(words,width):
    """Split at a persistent central gutter. Keep wide header rows first."""
    if not words:return ""
    def rows(items):
        grouped=[]
        for x,y,right,bottom,word in sorted(items,key=lambda a:(a[1],a[0])):
            if not grouped or abs(grouped[-1][0]-y)>.55*max(1,bottom-y):
                grouped.append((y,[]))
            grouped[-1][1].append((x,word))
        return "\n".join(" ".join(w for _,w in sorted(line)) for _,line in grouped)
    for pct in (50,45,40,35,55,60,30,65):
        cut=width*pct/100
        left=[w for w in words if w[2]<=cut]
        right=[w for w in words if w[0]>=cut]
        cross=[w for w in words if w[0]<cut<w[2]]
        if not left or not right:continue
        top=min(w[1] for w in right)
        if any(w[1]>=top for w in cross):continue
        if min(w[0] for w in right)-max(w[2] for w in left)<width*.045:continue
        if min(rows(left).count("\n"),rows(right).count("\n"))>=2:
            return "\n".join([rows(cross),rows(left),rows(right)])
    return rows(words)


def _read_pdf(data, notes):
    if b"%PDF" not in data[:1024]:
        raise ExtractionError("This isn't a valid PDF. Please export it again.")
    try:
        return _pdf_pages(data,notes)
    except ExtractionError:
        raise
    except Exception:
        try:
            text=_pdf_text(data)
            if _readable(text):return text,"pdf-text"
        except Exception:
            pass
        raise ExtractionError("Cannot read this PDF. Check for damage or remove password protection.")


def _pdf_pages(data,notes):
    import pypdfium2 as pdfium
    result=[]
    scanned=0
    with _pdf_lock, pdfium.PdfDocument(data) as pdf:
        if len(pdf)>80:raise ExtractionError("Please upload only resume pages (80 pages maximum).")
        for index in range(len(pdf)):
            page=pdf[index]
            try:
                width,height=page.get_size()
                text=""
                try:
                    layer=page.get_textpage()
                    try:text=layer.get_text_bounded().replace("\r\n","\n")
                    finally:layer.close()
                except Exception:pass
                # Use coordinates only for suspected side-by-side sections.
                if _readable(text) and re.search(r"(?im)\S {3,}\S|(?:skills|projects|coursework|education|experience) +(?:skills|projects|coursework|education|experience)\b",text):
                    import pdfplumber
                    with pdfplumber.open(io.BytesIO(data),pages=[index+1]) as source:
                        words=source.pages[0].extract_words()
                        if words:
                            text=_ordered([(w["x0"],w["top"],w["x1"],w["bottom"],w["text"]) for w in words],width)
                # Some scans have only a searchable header or footer.
                partial=False
                if 0<len(text.strip())<130:
                    for obj in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE]):
                        x,y,right,top=obj.get_bounds()
                        if (right-x)*(top-y)>.42*width*height:
                            partial=True
                            break
                if partial or not _readable(text):
                    if not text.strip() and not any(page.get_objects()):continue
                    if scanned>=OCR_MAX_PAGES:
                        raise ExtractionError("Too many scanned pages. Split the resume into smaller files.")
                    bitmap=page.render(scale=min(2.5,2800/max(width,height)))
                    try:img=bitmap.to_pil().copy()
                    finally:bitmap.close()
                    if img.convert("L").getextrema()[0]>245:continue
                    text=normalize_ocr_text(_ocr_image(img))
                    scanned+=1
                    if not _readable(text):
                        raise ExtractionError(f"Page {index+1} is unreadable. Upload a sharper scan or text version.")
                result.append(text)
            finally:page.close()
    if scanned:notes.append(f"Local OCR used on {scanned} page(s). Check spelling before continuing.")
    return "\n".join(result), "pdf-ocr" if scanned else "pdf-text"


# DOCX  (no dependency: a .docx is a zip file containing Word XML)
# ---------------------------------------------------------------------------

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"


def _docx_part_lines(xml_bytes: bytes) -> List[str]:
    """Paragraph-by-paragraph text of one Word XML part. Handles text boxes (nested paragraphs) and skips the
    duplicate 'Fallback' copy Word stores for text boxes."""
    lines: List[str] = []
    stack: List[List[str]] = []
    fallback_depth = 0
    for event, el in ET.iterparse(io.BytesIO(xml_bytes), events=("start", "end")):
        if event == "start":
            if el.tag == _MC + "Fallback":
                fallback_depth += 1
            elif el.tag == _W + "p" and not fallback_depth:
                stack.append([])
            elif el.tag in (_W + "tab",) and stack and not fallback_depth:
                stack[-1].append(" ")
            elif el.tag in (_W + "br", _W + "cr") and stack and not fallback_depth:
                stack[-1].append("\n")
        else:
            if el.tag == _W + "t" and stack and not fallback_depth:
                stack[-1].append(el.text or "")
            elif el.tag == _MC + "Fallback":
                fallback_depth -= 1
            elif el.tag == _W + "p" and not fallback_depth and stack:
                line = "".join(stack.pop())
                for piece in line.split("\n"):
                    if piece.strip():
                        lines.append(piece.strip())
            el.clear()
    return lines


def _read_docx(data: bytes) -> str:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ExtractionError("This doesn't look like a valid .docx file.")
    if len(z.infolist())>2000 or sum(i.file_size for i in z.infolist())>48*1024*1024:
        raise ExtractionError("This Word file is too large when expanded.")
    names = z.namelist()
    if "word/document.xml" not in names:
        raise ExtractionError("This .docx file has no readable document content.")
    # Header parts first (names/contact details are often in the page header), then the body.
    headers = sorted(n for n in names if re.fullmatch(r"word/header\d*\.xml", n))
    try:
        from docx import Document
        doc=Document(io.BytesIO(data))
        # Text boxes are not exposed by python-docx. Keep the XML path for those files.
        if b"txbxContent" not in z.read("word/document.xml"):
            items=[]
            for section in doc.sections:
                items.extend(p.text for p in section.header.paragraphs)
            for part in doc.iter_inner_content():
                if hasattr(part,"rows"):
                    for column in part.columns:
                        items.extend(cell.text for cell in column.cells)
                else:items.append(part.text)
            if _readable("\n".join(items)):return "\n".join(items)
    except Exception:
        pass
    lines: List[str] = []
    try:
        for part in headers + ["word/document.xml"]:
            lines.extend(_docx_part_lines(z.read(part)))
    except (ET.ParseError,zipfile.BadZipFile,RuntimeError):
        raise ExtractionError("This .docx file is damaged and couldn't be read.")
    # drop immediate duplicate lines (e.g. same text in header and body)
    deduped = [l for i, l in enumerate(lines) if i == 0 or l != lines[i - 1]]
    return "\n".join(deduped)


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("latin-1", errors="replace")


# ---------------------------------------------------------------------------
# Images  (OCR, local)
# ---------------------------------------------------------------------------

_ocr_engine = None
_ocr_lock = threading.Lock()


def _get_ocr():
    global _ocr_engine
    with _ocr_lock:
        if _ocr_engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
            except ImportError:
                raise ExtractionError(
                    "Reading images and scanned PDFs needs the OCR add-on. In your activated virtual environment run: "
                    "pip install -r requirements-media.txt   then restart the server.")
            _ocr_engine = RapidOCR()
        return _ocr_engine


def ocr_installed():
    return bool(importlib.util.find_spec("rapidocr_onnxruntime")) or local_ocr.installed()


def _ocr_image(pil_img):
    from PIL import ImageOps, ImageFilter
    img=ImageOps.exif_transpose(pil_img).convert("L")
    if img.getextrema()[1]-img.getextrema()[0]<12:
        raise ExtractionError("This image is blank or too faint. Please retry with a clearer scan.")
    img=ImageOps.autocontrast(img,cutoff=0.2)
    if max(img.size)>3000:img.thumbnail((3000,3000))
    if max(img.size)<1200:
        scale=1200/max(img.size)
        img=img.resize(tuple(int(side*scale) for side in img.size))
    try:
        if importlib.util.find_spec("rapidocr_onnxruntime"):
            text=_rapid(img)
        elif local_ocr.installed():
            text=_ordered(local_ocr.words(img),img.width)
            if not _readable(text):
                clean=img.filter(ImageFilter.MedianFilter(3))
                for angle in (90,270,180):
                    rot=clean.rotate(angle,expand=True)
                    text=_ordered(local_ocr.words(rot),rot.width)
                    if _readable(text):break
        else:
            raise ExtractionError("Install Windows English OCR or pip install -r requirements-media.txt, then restart.")
    except ExtractionError:
        raise
    except (OSError,subprocess.SubprocessError,ValueError,TypeError,RuntimeError) as exc:
        raise ExtractionError("Local OCR failed. Check the OCR language pack or upload a clearer image.") from exc
    return text


def _rapid(pil_img) -> str:
    """OCR one PIL image into text, rebuilding reading order (top-to-bottom, left-to-right)."""
    engine = _get_ocr()
    import numpy as np
    from PIL import Image, ImageOps

    img = ImageOps.exif_transpose(pil_img).convert("RGB")       # phone photos carry a rotation flag
    w, h = img.size
    longest = max(w, h)
    if longest < 1400:                                          # small screenshots: enlarge so letters are readable
        s = 1400 / longest
        img = img.resize((int(w * s), int(h * s)), Image.LANCZOS)
    elif longest > 4000:
        s = 4000 / longest
        img = img.resize((int(w * s), int(h * s)), Image.LANCZOS)

    with _ocr_lock:
        # unclip_ratio 2.5 (default 1.6): wider text boxes -> fewer dropped/garbled lines on long lines with
        # punctuation. Measured on rendered resumes: 58/80 -> 66/80 lines read exactly, no merged lines.
        result, _ = engine(np.array(img), unclip_ratio=2.5)
    if not result:
        return ""

    boxes = []
    for box, text, _score in result:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        boxes.append({"yc": (min(ys) + max(ys)) / 2, "h": max(ys) - min(ys), "x": min(xs), "text": text})
    boxes.sort(key=lambda b: (b["yc"], b["x"]))

    lines: List[List[dict]] = []
    for b in boxes:
        if lines:
            ref = lines[-1]
            ref_yc = sum(i["yc"] for i in ref) / len(ref)
            ref_h = max(i["h"] for i in ref)
            if abs(b["yc"] - ref_yc) <= 0.5 * max(ref_h, b["h"]):
                ref.append(b)
                continue
        lines.append([b])
    return "\n".join(" ".join(i["text"] for i in sorted(ln, key=lambda i: i["x"])) for ln in lines)


def _read_image(data: bytes) -> str:
    from PIL import Image
    try:
        img = Image.open(io.BytesIO(data))
        if img.width*img.height>28000000:raise ValueError()
        img.load()
    except Exception:
        raise ExtractionError("This image couldn't be opened. Please upload a PNG or JPG.")
    return normalize_ocr_text(_ocr_image(img))


# Words that must never be split even though they contain lower->Upper letter changes.
_KEEP_WHOLE = {
    "javascript", "typescript", "postgresql", "mysql", "mongodb", "fastapi", "tensorflow", "pytorch", "numpy", "github",
    "gitlab", "linkedin", "youtube", "devops", "nodejs", "iphone", "ios", "macos", "openai", "sqlite", "graphql", "redis",
    "kubernetes", "scikit", "pandas", "opencv", "bootstrap", "jquery", "springboot", "hibernate", "powerbi", "excel",
}


def normalize_ocr_text(text: str) -> str:
    """OCR often drops the spaces between words ('RohitSharma', 'ComputerScience,VVIT'). This repairs the obvious
    cases conservatively so the downstream parsing still works:
      - a line with no spaces at all, or a very long CamelCase run, is split where lower->Upper changes
      - 'a,b' -> 'a, b' (also before a year: 'VVIT,2022')    and   'a|b' -> 'a | b'
    Known tech words (JavaScript, PostgreSQL, GitHub...) and short company-style names (TechNova) are left alone."""
    try:
        from resume_parser import SKILL_DEFINITIONS
        protected = _KEEP_WHOLE | {k.replace(" ", "") for k in SKILL_DEFINITIONS}
    except Exception:
        protected = set(_KEEP_WHOLE)

    def split_run(m):
        run = m.group(0)
        if run.lower() in protected or not re.search(r"[a-z][A-Z]", run):
            return run
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", run)

    fixed = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        space_starved = " " not in stripped and len(stripped) >= 8 and "@" not in stripped
        runs = re.findall(r"[A-Za-z]+", stripped)
        has_long_camel = any(len(r) >= 12 and re.search(r"[a-z][A-Z]", r) for r in runs)
        if space_starved or has_long_camel:
            stripped = re.sub(r"[A-Za-z]+", split_run, stripped)
        stripped = re.sub(r",(?=[A-Za-z]|(?:19|20)\d{2}\b)", ", ", stripped)   # 'VVIT,2022' -> 'VVIT, 2022' (but 1,200 stays)
        stripped = re.sub(r"\s*\|\s*", " | ", stripped)
        fixed.append(stripped)
    return "\n".join(fixed)


# ---------------------------------------------------------------------------
# Audio / video  (speech-to-text)
# ---------------------------------------------------------------------------

_whisper = None
_whisper_lock = threading.Lock()


def _get_whisper():
    global _whisper
    with _whisper_lock:
        if _whisper is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError:
                raise _Unavailable(
                    "Audio and video input needs the speech add-on. In your activated virtual environment run: "
                    "pip install -r requirements-media.txt   then restart the server.")
            size = (os.getenv("WHISPER_MODEL", "base") or "base").strip()
            try:
                _whisper = WhisperModel(size, device="cpu", compute_type="int8")
            except Exception as e:
                raise _Unavailable(
                    f"The local speech model '{size}' couldn't be loaded ({type(e).__name__}). The first use downloads it "
                    "(about 150 MB for 'base'), so connect to the internet once; after that it works offline.")
        return _whisper


def _transcribe_local(path: str) -> str:
    model = _get_whisper()
    language = (os.getenv("WHISPER_LANGUAGE", "") or "").strip() or None
    with _whisper_lock:
        try:
            segments, info = model.transcribe(path, beam_size=1, vad_filter=True, language=language)
        except Exception as e:
            raise ExtractionError(f"This audio/video file couldn't be decoded ({type(e).__name__}). Try MP3, WAV, M4A or MP4.")
        if info.duration and info.duration > MAX_MEDIA_SECONDS:
            raise ExtractionError(
                f"This recording is {info.duration / 60:.0f} minutes long; the limit is {MAX_MEDIA_SECONDS // 60} minutes. "
                "A 1-3 minute spoken introduction of your background works best.")
        try:
            text = " ".join(s.text.strip() for s in segments).strip()
        except Exception as e:
            raise ExtractionError(f"Speech recognition failed part-way ({type(e).__name__}).")
    if not text:
        raise ExtractionError("No speech was detected in this recording.")
    return text


def _transcribe_online(path: str) -> str:
    if os.getenv("ALLOW_CLOUD_AI") != "1":
        raise _Unavailable("Cloud transcription disabled.")
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        raise _Unavailable("No online speech service is configured (set OPENAI_API_KEY to enable the online fallback).")
    if os.path.getsize(path) > 25 * MB:
        raise _Unavailable("The file is over 25 MB, which is too large for the online speech service.")
    try:
        from openai import OpenAI
        with open(path, "rb") as f:
            r = OpenAI(api_key=key).audio.transcriptions.create(
                model=os.getenv("OPENAI_TRANSCRIBE_MODEL", "whisper-1"), file=f)
        return (r.text or "").strip()
    except Exception as e:
        raise _Unavailable(f"Online transcription failed ({type(e).__name__}).")


def _transcribe(path: str) -> Tuple[str, str]:
    """Local/offline model first, then the online service. Returns (text, which_one_was_used)."""
    problems: List[str] = []
    for label, fn in (("local Whisper", _transcribe_local), ("OpenAI Whisper API", _transcribe_online)):
        try:
            return fn(path), label
        except _Unavailable as e:
            problems.append(str(e))
    raise ExtractionError(" ".join(problems))


def _read_media(data: bytes, filename: str, kind: str) -> Tuple[str, str]:
    ext = os.path.splitext(filename or "")[1].lower() or (".mp4" if kind == "video" else ".mp3")
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    try:
        tmp.write(data)
        tmp.close()
        text, used = _transcribe(tmp.name)
    finally:
        try:
            os.remove(tmp.name)
        except OSError:
            pass
    # One sentence per line so the line-based parsers (projects, etc.) can work on spoken text too.
    return re.sub(r"(?<=[.!?])\s+", "\n", text.strip()), used
