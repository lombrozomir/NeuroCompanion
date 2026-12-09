#!/usr/bin/env python3
"""Upload NeuroCompanion web+deploy to VPS and run setup.

Env:
  NEURO_VPS_HOST (default 150.241.70.83)
  NEURO_VPS_USER (default root)
  NEURO_VPS_PASS  REQUIRED unless key auth works
"""
from __future__ import annotations

import os
import sys
import tarfile
import tempfile
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[1]
HOST = os.environ.get("NEURO_VPS_HOST", "150.241.70.83")
USER = os.environ.get("NEURO_VPS_USER", "root")
PASS = os.environ.get("NEURO_VPS_PASS")


def main() -> int:
    if not PASS:
        print("Set NEURO_VPS_PASS (do not commit it).", file=sys.stderr)
        return 2

    buf = tempfile.NamedTemporaryFile(suffix=".tgz", delete=False)
    buf.close()
    archive = Path(buf.name)
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(ROOT / "web", arcname="web")
        tar.add(ROOT / "deploy", arcname="deploy")
        tar.add(ROOT / "README.md", arcname="README.md")

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    print(f"Connecting {USER}@{HOST} ...")
    ssh.connect(HOST, username=USER, password=PASS, timeout=30)

    sftp = ssh.open_sftp()
    remote_tar = "/tmp/neurolocal-companion.tgz"
    print("Uploading archive...")
    sftp.put(str(archive), remote_tar)
    sftp.close()

    cmds = f"""
set -e
mkdir -p /opt/neurolocal
tar -xzf {remote_tar} -C /opt/neurolocal
chmod +x /opt/neurolocal/deploy/setup-vps.sh
bash /opt/neurolocal/deploy/setup-vps.sh
rm -f {remote_tar}
"""
    print("Running setup on VPS...")
    _stdin, stdout, stderr = ssh.exec_command(cmds, get_pty=True)
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    code = stdout.channel.recv_exit_status()
    print(out)
    if err.strip():
        print(err, file=sys.stderr)
    ssh.close()
    archive.unlink(missing_ok=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
