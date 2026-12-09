import os
import subprocess
import sys
import time
from pathlib import Path

import paramiko
import urllib.request

ROOT = Path(r"E:\NEUROLOCAL")
LAUNCHER = ROOT / "Launcher"
TOKEN = (LAUNCHER / "companion_token.txt").read_text(encoding="utf-8").strip()


def kill_port(port: int) -> None:
    try:
        out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
    except Exception:
        return
    pids = set()
    for line in out.splitlines():
        if f":{port}" in line and "LISTENING" in line.upper():
            parts = line.split()
            if parts and parts[-1].isdigit():
                pids.add(parts[-1])
    for pid in pids:
        subprocess.run(["taskkill", "/PID", pid, "/F"], capture_output=True)


def http_json(url: str) -> str:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        return resp.read().decode("utf-8", errors="replace")


def main() -> int:
    print("restarting launcher on 8765")
    kill_port(8765)
    time.sleep(1)
    py = LAUNCHER / ".venv" / "Scripts" / "python.exe"
    if not py.exists():
        py = Path(sys.executable)
    subprocess.Popen(
        [str(py), str(LAUNCHER / "server.py")],
        cwd=str(LAUNCHER),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(3)
    print("local ping:", http_json("http://127.0.0.1:8765/api/companion/ping"))

    passwd = os.environ.get("NEURO_VPS_PASS")
    if not passwd:
        print("skip remote check: no NEURO_VPS_PASS")
        return 0

    # ensure tunnel process exists
    subprocess.Popen(
        [sys.executable, str(ROOT / "NeuroCompanion" / "scripts" / "tunnel_to_vps.py")],
        env={**os.environ, "NEURO_VPS_PASS": passwd},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(4)

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect("150.241.70.83", username="root", password=passwd, timeout=30)
    cmd = (
        f"curl -s -H 'Authorization: Bearer {TOKEN}' http://127.0.0.1:18765/api/companion/ping; echo; "
        f"curl -s -H 'Authorization: Bearer {TOKEN}' http://127.0.0.1:8787/api/companion/ping; echo"
    )
    _i, o, _e = ssh.exec_command(cmd)
    print("remote:", o.read().decode("utf-8", errors="replace"))
    ssh.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
