import os
import sys

import paramiko
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASS = os.environ.get("NEURO_VPS_PASS")
if not PASS:
    sys.exit("NEURO_VPS_PASS required")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect("150.241.70.83", username="root", password=PASS, timeout=30)
sftp = ssh.open_sftp()
for local, remote in [
    (ROOT / "deploy" / "nginx-neurolocal.conf", "/etc/nginx/sites-available/neurolocal"),
    (ROOT / "deploy" / "nginx-neurolocal.conf", "/opt/neurolocal/deploy/nginx-neurolocal.conf"),
    (ROOT / "deploy" / "setup-vps.sh", "/opt/neurolocal/deploy/setup-vps.sh"),
    (ROOT / "web" / "index.html", "/var/www/neurolocal/index.html"),
    (ROOT / "web" / "styles.css", "/var/www/neurolocal/styles.css"),
    (ROOT / "web" / "app.js", "/var/www/neurolocal/app.js"),
    (ROOT / "web" / "manifest.webmanifest", "/var/www/neurolocal/manifest.webmanifest"),
]:
    print("put", remote)
    sftp.put(str(local), remote)
sftp.close()

cmd = """
set -e
ln -sfn /etc/nginx/sites-available/neurolocal /etc/nginx/sites-enabled/neurolocal
rm -f /etc/nginx/sites-enabled/default
ufw allow 8787/tcp || true
nginx -t
systemctl restart nginx
ss -tlnp | grep 8787 || true
curl -sI http://127.0.0.1:8787/ | head -12
"""
_stdin, stdout, stderr = ssh.exec_command(cmd, get_pty=True)
print(stdout.read().decode())
err = stderr.read().decode()
if err.strip():
    print(err)
print("exit", stdout.channel.recv_exit_status())
ssh.close()
