"""Isolated execution only. No local interpreter fallback, even in development."""
import json,math,os,shutil,subprocess,sys,threading,time,uuid
from pathlib import Path
from coding_harness import unit
from coding_cases import extra

INSTALL=("python","javascript","java","cpp")
INTERNAL="Internal Execution Error"
slots=threading.BoundedSemaphore(2)
_cache=(0,{})
_health_lock=threading.Lock()


class RunnerError(OSError):
    """Only curated, non-sensitive messages may reach the API."""


def _docker_failure(stderr):
    text=stderr.decode("utf8","replace").lower()
    if "unknown or invalid runtime" in text or "runsc" in text:
        return "Register and start gVisor runsc on the isolated Linux Docker host."
    if "no such image" in text or "unable to find image" in text:
        return "Build interviewiq-judge:1 in the selected Docker context."
    if "permission denied" in text or "access denied" in text:
        return "Runner access denied. Check SSH and Docker permissions on the judge host."
    return "Cannot start the sandbox. Check Docker context, SSH connectivity and Linux engine health."


def host_tools():
    java=Path(os.getenv("JAVA_HOME",""))/"bin"
    dirs=[java,Path("C:/Program Files/Java/jdk-17/bin")]
    jdk=next((d for d in dirs if all((d/x).exists() for x in ("javac.exe","java.exe"))),None)
    return dict(python=sys.executable,javascript=shutil.which("node"),cpp=shutil.which("g++"),
                java=str(jdk/"javac.exe") if jdk else shutil.which("javac") if shutil.which("java") else None)

def docker_command():
    distro=os.getenv("IQ_WSL_DISTRO")
    if distro:
        if distro not in ("Ubuntu","Ubuntu-24.04"):
            raise RunnerError("Unsupported WSL judge distribution.")
        wsl=Path(os.environ.get("SystemRoot","C:/Windows"))/"System32"/"wsl.exe"
        if not wsl.is_file():
            raise RunnerError("Install WSL2 and Ubuntu before starting the local judge.")
        return [str(wsl),"-d",distro,"-u","root","--cd","/","--exec",
                "/usr/bin/docker","--host=unix:///var/run/docker.sock"]
    docker=shutil.which("docker")
    if not docker:raise RunnerError("Docker CLI missing from the backend PATH. See README Technical setup.")
    return [docker]


def _container(lang,source):
    name="iq-"+uuid.uuid4().hex
    docker=docker_command()
    args=[*docker,"run","--pull=never","--rm","-i","--name",name,"--runtime=runsc",
          "--network=none","--cap-drop=ALL","--security-opt=no-new-privileges",
          "--user=65534:65534","--read-only","--tmpfs=/tmp:rw,exec,nosuid,nodev,size=96m,mode=1777",
          "--memory=768m","--memory-swap=768m","--cpus=1","--pids-limit=64","--ulimit","nofile=256:256",
          "--log-driver=none","interviewiq-judge:1",lang]
    try:
        p=subprocess.run(args,input=source.encode(),capture_output=True,timeout=25 if lang!="probe" else 8)
        if p.returncode:
            if os.getenv("IQ_WSL_DISTRO") and b"runsc" not in p.stderr and b"No such image" not in p.stderr:
                raise RunnerError("Local judge unavailable. Run Start-Technical.ps1 -Local -Build -CheckOnly.")
            raise RunnerError(_docker_failure(p.stderr))
        reply=json.loads(p.stdout)
        if not isinstance(reply,dict):
            raise RunnerError("Unexpected runner response. Rebuild the judge image.")
        return reply
    except subprocess.TimeoutExpired:
        subprocess.run([*docker,"rm","-f",name],capture_output=True,timeout=6)
        raise

def capabilities():
    global _cache
    with _health_lock:
        if time.monotonic()<_cache[0]:
            return _cache[1]
        ready={}
        reason="Execution disabled. Configure IQ_JUDGE=runsc with an isolated Linux judge, then restart the backend."
        if os.getenv("IQ_JUDGE")=="runsc":
            try:
                ready=_container("probe","")
                reason="Language tools missing inside the judge. Rebuild interviewiq-judge:1."
            except RunnerError as exc:
                reason=str(exc)
            except subprocess.TimeoutExpired:
                reason="Runner probe timed out. Check Docker and SSH connectivity."
            except (OSError,subprocess.SubprocessError,ValueError):
                reason="Invalid sandbox response. Verify the Docker context and judge image."
        data={k:dict(detected=bool(v),available=ready.get(k) is True,
                     message="Isolated runner ready" if ready.get(k) is True else reason)
              for k,v in host_tools().items()}
        _cache=(time.monotonic()+(20 if all(x["available"] for x in data.values()) else 5),data)
        return data

def _values_equal(a,b):
    if type(b) is float:return type(a) in (float,int) and math.isclose(a,b,rel_tol=1e-7,abs_tol=1e-8)
    if type(a)!=type(b):return False
    if isinstance(a,list):return len(a)==len(b) and all(_values_equal(x,y) for x,y in zip(a,b))
    return a==b

def match(value,expected,spec):
    try:
        if spec.get("unordered_inner"):
            value,expected=[sorted(sorted(v) for v in group) for group in (value,expected)]
        elif spec.get("function_name")=="twoSum":value,expected=sorted(value),sorted(expected)
        return _values_equal(value,expected)
    except (TypeError,ValueError,RecursionError):return False

def failed(msg):
    return dict(status=INTERNAL,error=msg,passed=0,total=0,details=[],all_passed=False)

def run_test_cases(code,exec_spec,language="python",submit=False):
    visible=exec_spec.get("tests") or exec_spec.get("op_tests") or []
    if not visible or language not in INSTALL or not code.strip():return failed("Missing code or test specification.")
    info=capabilities()[language]
    if not info["available"]:return failed(info["message"])
    if not slots.acquire(False):return failed("Runner busy. Retry shortly.")
    try:
        cases=visible+(extra(exec_spec) if submit else [])
        start=time.monotonic()
        passed=0
        details=[]
        status="Accepted"
        for i,case in enumerate(cases):
            if time.monotonic()-start>90:return failed("Runner deadline reached. Retry shortly.")
            result=_container(language,unit(code,language,exec_spec,case))
            kind=result["status"]
            if kind not in {"ok","Compilation Error","Runtime Error","Time Limit Exceeded","Memory Limit Exceeded"}:
                raise RunnerError("Invalid judge status. No score recorded.")
            actual=result.get("actual")
            if kind=="ok":kind="Accepted" if match(actual,case["expected"],exec_spec) else "Wrong Answer"
            ok=kind=="Accepted"
            passed+=int(ok)
            if not ok and status in ("Accepted","Wrong Answer"):status=kind
            if i<len(visible):
                details.append(dict(case=i+1,passed=ok,input=case.get("ops") and [case["ops"],case["args"]] or case["args"],
                    expected=case["expected"],actual=actual,error=result.get("error"),status=kind,
                    note=result.get("error") or kind,run_ms=result.get("run_ms"),compile_ms=result.get("compile_ms")))
        return dict(status=status,passed=passed,failed=len(cases)-passed,total=len(cases),all_passed=passed==len(cases),
                    details=details,elapsed_ms=round((time.monotonic()-start)*1000,2))
    except RunnerError as exc:
        return failed(str(exc))
    except (OSError,subprocess.SubprocessError,ValueError,KeyError,TypeError,RecursionError):
        return failed("Runner failed. Check the sandbox and retry.")
    finally:slots.release()
