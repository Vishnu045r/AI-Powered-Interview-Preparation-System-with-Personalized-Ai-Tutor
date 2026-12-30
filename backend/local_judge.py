"""Provision a dedicated local Ubuntu WSL2 judge. Never take user code here."""
import argparse
import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import time

import code_executor as judge

ROOT = Path(__file__).resolve().parent
SETUP = r"""
set -euo pipefail
. /etc/os-release
[[ "$ID" == ubuntu && "$VERSION_ID" == 24.04 ]] || {
    echo 'Use a dedicated Ubuntu 24.04 distribution.' >&2
    exit 1
}
[[ "$(ps -p 1 -o comm=)" == systemd ]] || {
    echo 'Enable systemd in /etc/wsl.conf and restart the distribution.' >&2
    exit 1
}
if [[ -e /etc/docker/daemon.json && ! -e /etc/docker/interviewiq-managed ]]; then
    echo 'Existing Docker configuration detected. Use a fresh judge distribution.' >&2
    exit 1
fi
if [[ ! -e /etc/docker/interviewiq-managed ]] && command -v docker >/dev/null; then
    echo 'Existing Docker installation detected. Use a dedicated distribution without Desktop integration.' >&2
    exit 1
fi
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl gnupg
curl -fsSL https://gvisor.dev/archive.key | gpg --batch --yes --dearmor -o /usr/share/keyrings/gvisor-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases release main" > /etc/apt/sources.list.d/interviewiq-gvisor.list
apt-get update
install -d /etc/docker
touch /etc/docker/interviewiq-managed
apt-get install -y docker.io docker-buildx runsc
runsc install
systemctl enable docker
systemctl restart docker
"""

def verify_wsl(distro):
    tool = judge.docker_command()[0]
    result = subprocess.run([tool, "--list", "--verbose"], capture_output=True, timeout=30)
    output = result.stdout.replace(b"\0",b"").decode("utf8","replace")
    for line in output.splitlines():
        fields = line.lstrip(" *").split()
        if fields and fields[0] == distro:
            if fields[-1] != "2":
                raise SystemExit("The judge requires WSL version 2. Check wsl --list --verbose.")
            return
    raise SystemExit(f"Missing WSL2 or {distro}. In administrator PowerShell run wsl --install -d {distro}. "
                     "Restart Windows if prompted, then launch Ubuntu once to finish account setup.")

def build_image(docker):
    # A tar stream avoids exposing the project, .env or Windows drives to the build.
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        for src,dest in (("Judge.Dockerfile","Dockerfile"),("judge_worker.py","judge_worker.py")):
            path = ROOT / src
            if path.is_symlink() or not path.is_file():
                raise SystemExit("Unexpected judge build input.")
            archive.add(path, arcname=dest, recursive=False)
    subprocess.run([*docker,"build","--pull","-t","interviewiq-judge:1","-"],
                   input=data.getvalue(), check=True)

def main():
    args=argparse.ArgumentParser()
    args.add_argument("--build",action="store_true")
    args.add_argument("--install",action="store_true")
    args.add_argument("--serve",action="store_true")
    opts=args.parse_args()
    distro=os.environ.get("IQ_WSL_DISTRO")
    if not distro or os.environ.get("IQ_JUDGE")!="runsc":
        raise SystemExit("Use Start-Technical.ps1 -Local.")
    verify_wsl(distro)
    docker=judge.docker_command()
    linux=docker[:-2]
    # Hold a foreground WSL process so the VM cannot idle out between submissions.
    with subprocess.Popen([*linux,"/bin/cat"],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL) as keepalive:
        try:
            check(opts,docker,linux)
            if keepalive.poll() is not None:
                raise SystemExit("WSL stopped during setup.")
            if opts.serve:
                import uvicorn
                uvicorn.run("main:app",host="127.0.0.1",port=8000)
        finally:
            keepalive.stdin.close()

def check(opts,docker,linux):
    if opts.install:
        subprocess.run([*linux,"/bin/bash","-s"],input=SETUP.encode(),check=True)
    subprocess.run([*linux,"/usr/bin/systemctl","start","docker"],check=True,timeout=90)
    for _ in range(15):
        info=subprocess.run([*docker,"info","--format","{{json .Runtimes}}"],capture_output=True,timeout=10)
        if info.returncode==0:
            break
        time.sleep(1)
    import json
    if info.returncode or "runsc" not in json.loads(info.stdout):
        raise SystemExit("Local Docker or runsc unavailable. Check the dedicated Ubuntu judge installation.")
    if opts.install or opts.build:
        build_image(docker)
    tools=judge.capabilities()
    for lang,tool in tools.items():
        print(lang,tool["message"],flush=True)
    if not all(tool["available"] for tool in tools.values()):
        raise SystemExit("Local sandbox probe failed. Check Docker and runsc.")
    # A healthy CLI alone does not prove all four compilers work.
    if opts.install or opts.build:
        for suite in (["--api"],[]):
            subprocess.run([sys.executable,str(ROOT.parent/"research"/"technical_tests.py"),
                            "--isolated",*suite],cwd=ROOT.parent,check=True)
    else:
        from question_bank import CODING_PROBLEM_BANK
        problem=CODING_PROBLEM_BANK[0]
        spec=problem["exec_spec"]
        for lang in tools:
            result=judge._container(lang,judge.unit(problem["starter_templates"][lang],lang,spec,spec["tests"][0]))
            if result.get("status")!="ok":
                raise SystemExit(f"{lang} sandbox execution failed. Run -Local -Build -CheckOnly.")
    print("Local execution checks passed.")

if __name__=="__main__":
    try:
        main()
    except (OSError,subprocess.SubprocessError,ValueError) as exc:
        sys.exit(f"Local setup failed ({type(exc).__name__}). Check Ubuntu, Docker and runsc. No server started.")
