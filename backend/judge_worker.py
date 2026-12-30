"""Standalone worker copied into the runner image. Never import candidate code."""
import json, os, shutil, subprocess, sys, threading, time
from pathlib import Path

TOOLS={
 "python":("Solution.py",[sys.executable,"-I","-m","py_compile","Solution.py"],[sys.executable,"-I","Solution.py"]),
 "javascript":("Solution.js",["node","--check","Solution.js"],["node","--max-old-space-size=256","Solution.js"]),
 "java":("Solution.java",["javac","-J-Xmx256m","-proc:none","Solution.java"],["java","-Xmx256m","-XX:ActiveProcessorCount=1","-cp",".","IQMain"]),
 "cpp":("solution.cpp",["g++","-std=c++17","-O1","-fmax-errors=3","solution.cpp","-o","solution"],["./solution"])}
def execute(cmd,limit):
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL) as p:
        data=bytearray()
        def drain():
            while chunk:=p.stdout.read1(4096):
                data.extend(chunk)
                if len(data)>65536:
                    p.kill()
                    return
        thread=threading.Thread(target=drain,daemon=True)
        thread.start()
        try:p.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            return "Time Limit Exceeded","","Time limit reached."
        thread.join(timeout=.5)
        if len(data)>65536:return "Runtime Error","","Output limit exceeded."
        text=data.decode("utf8","replace")
        if p.returncode and any(marker in text for marker in (
                "MemoryError", "OutOfMemoryError", "heap out of memory",
                "std::bad_alloc", "virtual memory exhausted", "Cannot allocate memory")):
            return "Memory Limit Exceeded","","The compiler or runtime exhausted available memory."
        if p.returncode == -9:
            return "Runtime Error","","Process killed by the sandbox or OS. Check memory usage."
        return ("error" if p.returncode else "ok"),text,text[-700:]

def evaluate(lang,source,commands=None):
    file,compile_cmd,run=commands or TOOLS[lang]
    Path(file).write_text(source,encoding="utf8")
    start=time.perf_counter()
    status,out,err=execute(compile_cmd,15)
    build=round((time.perf_counter()-start)*1000,2)
    if status!="ok":
        return dict(status="Compilation Error" if status=="error" else status,error=err,compile_ms=build)
    start=time.perf_counter()
    status,out,err=execute(run,4)
    times=dict(compile_ms=build,run_ms=round((time.perf_counter()-start)*1000,2))
    if status!="ok":return dict(status="Runtime Error" if status=="error" else status,error=err,**times)
    try:
        val=json.loads(out.rsplit("\nIQ_RESULT:",1)[1])
        json.dumps(val,allow_nan=False)
        return dict(status="ok",actual=val,**times)
    except (ValueError,IndexError,RecursionError):
        return dict(status="Runtime Error",error="Expected a serializable function return value.",**times)

if __name__=="__main__":
    if sys.argv[1]=="probe":
        print(json.dumps({k:all(shutil.which(c[0]) for c in steps if not c[0].startswith("./")) for k,(_, *steps) in TOOLS.items()}))
    else:
        print(json.dumps(evaluate(sys.argv[1],sys.stdin.read())))
