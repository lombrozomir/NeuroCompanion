import os
from pathlib import Path

import paramiko

TOKEN = Path(r"E:\NEUROLOCAL\Launcher\companion_token.txt").read_text(encoding="utf-8").strip()
PASS = os.environ["NEURO_VPS_PASS"]

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("150.241.70.83", username="root", password=PASS, timeout=30)
cmd = (
    f"ss -tlnp | grep 18765; "
    f"curl -s -H 'Authorization: Bearer {TOKEN}' http://127.0.0.1:18765/api/companion/ping; echo; "
    f"curl -s -H 'Authorization: Bearer {TOKEN}' http://127.0.0.1:8787/api/companion/ping; echo; "
    f"curl -s -H 'Authorization: Bearer {TOKEN}' http://127.0.0.1:8787/api/companion/overview | head -c 400; echo"
)
_i, o, e = ssh.exec_command(cmd)
print(o.read().decode("utf-8", errors="replace"))
err = e.read().decode("utf-8", errors="replace")
if err.strip():
    print(err)
ssh.close()
