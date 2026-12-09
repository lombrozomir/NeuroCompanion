#!/usr/bin/env python3
"""Reverse tunnel: home 127.0.0.1:8765 -> VPS 127.0.0.1:18765 via Paramiko.

Env:
  NEURO_VPS_HOST (default 150.241.70.83)
  NEURO_VPS_USER (default root)
  NEURO_VPS_PASS required for password auth
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time

import paramiko

HOST = os.environ.get("NEURO_VPS_HOST", "150.241.70.83")
USER = os.environ.get("NEURO_VPS_USER", "root")
PASS = os.environ.get("NEURO_VPS_PASS")
REMOTE_PORT = int(os.environ.get("NEURO_TUNNEL_REMOTE_PORT", "18765"))
LOCAL_HOST = "127.0.0.1"
LOCAL_PORT = int(os.environ.get("NEURO_TUNNEL_LOCAL_PORT", "8766"))


def forward(src: socket.socket, dst: socket.socket) -> None:
    try:
        while True:
            data = src.recv(65535)
            if not data:
                break
            dst.sendall(data)
    except Exception:
        pass
    finally:
        try:
            src.close()
        except Exception:
            pass
        try:
            dst.close()
        except Exception:
            pass


def handler(channel: paramiko.Channel) -> None:
    try:
        sock = socket.create_connection((LOCAL_HOST, LOCAL_PORT), timeout=10)
    except Exception as exc:
        print(f"local connect failed: {exc}")
        channel.close()
        return
    t1 = threading.Thread(target=forward, args=(channel, sock), daemon=True)
    t2 = threading.Thread(target=forward, args=(sock, channel), daemon=True)
    t1.start()
    t2.start()
    t1.join()
    t2.join()


def main() -> int:
    if not PASS:
        print("Set NEURO_VPS_PASS", file=sys.stderr)
        return 2
    print(f"tunnel {LOCAL_HOST}:{LOCAL_PORT} <- {HOST}:{REMOTE_PORT}")
    while True:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(HOST, username=USER, password=PASS, timeout=30, allow_agent=False, look_for_keys=False)
            transport = client.get_transport()
            assert transport is not None
            transport.request_port_forward("127.0.0.1", REMOTE_PORT)
            print("forward ready")
            while True:
                channel = transport.accept(timeout=60)
                if channel is None:
                    if not transport.is_active():
                        raise RuntimeError("transport dead")
                    continue
                threading.Thread(target=handler, args=(channel,), daemon=True).start()
        except Exception as exc:
            print(f"tunnel error: {exc}; retry in 3s")
            try:
                client.close()
            except Exception:
                pass
            time.sleep(3)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
