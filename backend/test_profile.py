"""Controlled document-format checks. No genuine human records, never used for training."""
import io, json, os, struct, zipfile, sys
from pathlib import Path
from unittest.mock import patch
from fpdf import FPDF
from PIL import Image, ImageFont, ImageDraw
from fastapi.testclient import TestClient
if os.getenv("DATABASE_URL")!="sqlite:///./test_profile.py.db":
    raise RuntimeError("Run via research/check.py")
import main, models, document_reader, resume_parser
from database import SessionLocal

lines=["Alex Taylor","Education","Example University","B.Tech in Rust","Relevant Coursework: Algorithms, Databases",
       "Technical Skills","Python, SQL, Git","Projects","Atlas Tracker | Python, SQL",
       "- Built a dashboard for reports.","Experience","Developer Intern at Example Labs","Certifications","Azure"]
profile="\n".join(lines)
def doc():
    # Minimal OLE compound file with WordDocument and 1Table streams, one Unicode piece.
    data=(profile.replace("\n","\r")+"\r").encode("utf-16le")
    n=len(data)//2
    header=bytearray(512)
    header[:8]=bytes.fromhex("d0cf11e0a1b11ae1")
    struct.pack_into("<5H",header,24,62,3,65534,9,6)
    struct.pack_into("<9I",header,40,0,1,1,0,4096,0xfffffffe,0,0xfffffffe,0)
    struct.pack_into("<109I",header,76,0,*([0xffffffff]*108))
    fat=struct.pack("<128i",-3,-2,*range(3,10),-2,*range(11,18),-2,*([-1]*110))
    directory=bytearray(512)
    for j,(key,num,length) in enumerate([("Root Entry",-2,0),("WordDocument",2,4096),("1Table",10,4096)]):
        name=(key+"\0").encode("utf-16le")
        base=j*128
        directory[base:base+len(name)]=name
        struct.pack_into("<HBBiii",directory,base+64,len(name),2 if j else 5,1,2 if j==1 else -1,-1,1 if j==0 else -1)
        struct.pack_into("<iQ",directory,base+116,num,length)
    body=bytearray(4096)
    struct.pack_into("<HH",body,0,0xa5ec,0xc1)
    struct.pack_into("<H",body,10,0x200)
    struct.pack_into("<II",body,24,1024,1024+len(data))
    for idx,value in [(32,14),(62,22),(152,93)]:struct.pack_into("<H",body,idx,value)
    struct.pack_into("<I",body,76,n)
    struct.pack_into("<II",body,418,0,21)
    body[1024:1024+len(data)]=data
    table=struct.pack("<BIIIHIH",2,16,0,n,0,1024,0).ljust(4096,b"\0")
    return bytes(header+fat+directory+body+table)


def docx():
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w") as z:
        z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+''.join('<w:p><w:r><w:t>'+x+'</w:t></w:r></w:p>' for x in lines)+'</w:body></w:document>')
    return stream.getvalue()


def picture(content,fmt):
    img=Image.new("RGB",(1400,1080),"white")
    font=ImageFont.truetype("arial.ttf" if os.name=="nt" else "DejaVuSans.ttf",38)
    painter=ImageDraw.Draw(img)
    for i,line in enumerate(content):painter.text((50,45+i*64),line,font=font,fill="black")
    out=io.BytesIO()
    img.save(out,fmt,quality=95)
    return out.getvalue()


def pdf(layout):
    f=FPDF()
    f.set_font("Helvetica",size=11)
    for i,part in enumerate(layout):
        f.add_page()
        if isinstance(part,bytes):f.image(io.BytesIO(part),x=5,y=10,w=200)
        elif part=="hybrid":
            f.text(10,250,"Candidate resume document")
            f.image(io.BytesIO(picture(lines,"PNG")),x=5,y=20,w=200)
        elif part=="columns":
            for x,content in [(10,[lines[0],*lines[5:7],lines[4]]),(115,lines[7:])]:
                for j,s in enumerate(content):f.text(x,20+j*10,s)
        else:
            for j,s in enumerate(part):f.text(10,20+j*10,s)
    return bytes(f.output())


c=TestClient(main.app)
main.app.dependency_overrides[main.get_current_user]=lambda:models.User(id=1,name='Test User')
def upload(ext,data):
    return c.post('/api/resume/upload',files={'file':('test.'+ext,data,'application/octet-stream')})

def check(name,data):
    ext=name.split('.')[-1]
    res=upload(ext,data)
    assert res.status_code==200,(name,res.status_code,res.text[:120])
    d=res.json()
    checks=[d["candidate_name"]=="Alex Taylor",set(d["skills"])=={"Python","SQL","Git"},
            d["extracted_projects"]==[{"title":"Atlas Tracker"}], d["coursework"]==["Algorithms","Databases"]]
    print("fixture",name,checks,flush=True)
    if not all(checks):print("FAIL controlled fixture",name,d,flush=True)
    assert all(x not in res.text for x in ["University","Rust","B.Tech","Azure","Labs","Built a dashboard","experience","education"])
    return sum(checks)

cases={"sample.txt":profile.encode(),"sample.doc":doc(),"sample.docx":docx(),
       "text.pdf":pdf([lines]),"multi.pdf":pdf([lines[:7],lines[7:]]),"columns.pdf":pdf(["columns"])}
if document_reader.ocr_installed():
    png=picture(lines,"PNG")
    cases.update({"hybrid.pdf":pdf(["hybrid"]),"scan.pdf":pdf([png]),"mixed.pdf":pdf([lines[:7],picture(lines[7:],"PNG")]),
                  "image.png":png,"image.jpg":picture(lines,"JPEG"),"image.jpeg":picture(lines,"JPEG")+b"\0"})
points=sum(check(k,v) for k,v in cases.items())
print("RESULT: profile fixture fields",points,4*len(cases),flush=True)
r=upload("txt",profile.encode()).json()
assert r["cached"]
assert upload("doc",b"corrupt").status_code==422
assert upload("docx",b"corrupt").status_code==422
assert upload("png",b"corrupt").status_code==422
simple=upload("txt",b"Alex Taylor\nTechnical Skills: SQL, Python, Python\nProjects\nExample Service | SQL").json()
assert simple["coursework"]==[] and len(simple["skills"])==2
with SessionLocal() as db:
    row=db.get(models.Resume,r["id"])
    assert row.extracted_projects[0]["description"].endswith("reports.") and not row.extracted_text and not row.experience
    db.add(models.Resume(user_id=1,skills=["Excluded"],experience=[{"company":"Private"}]))
    db.commit()
    stale=db.query(models.Resume).filter_by(profile_version=None).one().id
assert c.post("/api/interview/start",json=dict(role="Developer",use_resume=True,resume_id=stale)).status_code==404
assert "Excluded" not in c.get("/api/resume/latest").text
payload=dict(role="Software Engineer",company="Amazon",use_resume=True,resume_id=r["id"],
             review=dict(candidate_name="Alex Morgan",skills=["SQL"],projects=["Revised Tracker"],coursework=["Algorithms"]))
with patch.object(main.ai_engine,"ai_available",return_value=True),patch.object(main.ai_engine,"_call_llm_json",return_value={}) as call:
    session=c.post("/api/interview/start",json=payload)
    assert session.is_success,session.text
    prompt=call.call_args.args[0]
    assert all(x in prompt for x in ["Revised Tracker","Built a dashboard","Algorithms","Amazon","Software Engineer"])
    assert not any(x in prompt for x in ["Example Labs","B.Tech","Azure","University","Rust"])
    assert session.json()["candidate_name"]=="Alex Morgan"
payload["review"]["skills"]=["example@example.com"]
assert c.post("/api/interview/start",json=payload).status_code==422
assert points==4*len(cases)
print("Profile checks passed")
