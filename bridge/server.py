#!/usr/bin/env python3
"""NEUROLOCAL Launcher — local control panel for Strata models."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from companion import register_companion_routes

if getattr(sys, "frozen", False):  # PyInstaller
    BUNDLE = Path(getattr(sys, "_MEIPASS"))
    APP_DIR = Path(sys.executable).resolve().parent
else:
    BUNDLE = Path(__file__).resolve().parent
    APP_DIR = BUNDLE

ROOT = BUNDLE
STATE_PATH = APP_DIR / "state.json"
MODELS_PATH = (APP_DIR / "models.json") if (APP_DIR / "models.json").exists() else (ROOT / "models.json")
STATIC = ROOT / "static"

app = Flask(__name__, static_folder=str(STATIC), static_url_path="/static")
_lock = threading.Lock()

# Avoid black console flashes on Windows when polling nvidia-smi / netstat / taskkill.
_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def run_silent(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    kwargs.setdefault("check", False)
    if sys.platform == "win32":
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | _CREATE_NO_WINDOW
    return subprocess.run(cmd, **kwargs)


def load_registry() -> dict:
    return json.loads(MODELS_PATH.read_text(encoding="utf-8"))


def load_state() -> dict:
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"owner_pid": None, "model_id": None, "started_at": None, "port": None}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def model_by_id(mid: str) -> dict | None:
    for m in load_registry()["models"]:
        if m["id"] == mid:
            return m
    return None


def port_pids(port: int) -> list[int]:
    out: list[int] = []
    try:
        r = run_silent(
            ["netstat", "-ano"],
            encoding="utf-8",
            errors="ignore",
        )
    except Exception:
        return out
    needle = f":{port}"
    for line in r.stdout.splitlines():
        if needle not in line or "LISTENING" not in line.upper():
            continue
        parts = line.split()
        if not parts:
            continue
        try:
            out.append(int(parts[-1]))
        except ValueError:
            pass
    return sorted(set(out))


def probe_api(port: int, timeout: float = 1.2) -> dict | None:
    url = f"http://127.0.0.1:{port}/v1/models"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        item = (data.get("data") or [None])[0] or {}
        return {
            "ok": True,
            "id": item.get("id"),
            "context": item.get("context_length") or item.get("max_model_len"),
            "url": f"http://127.0.0.1:{port}/v1",
            "chat": f"http://127.0.0.1:{port}/",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def system_stats() -> dict:
    stats = {"ram_total_gb": None, "ram_free_gb": None, "vram_used_mib": None, "vram_total_mib": None}
    try:
        import ctypes
        from ctypes import wintypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", wintypes.DWORD),
                ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_uint64),
                ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64),
                ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64),
                ("ullAvailVirtual", ctypes.c_uint64),
                ("ullAvailExtendedVirtual", ctypes.c_uint64),
            ]

        m = MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            stats["ram_total_gb"] = round(m.ullTotalPhys / (1024**3), 2)
            stats["ram_free_gb"] = round(m.ullAvailPhys / (1024**3), 2)
    except Exception:
        pass
    try:
        r = run_silent(
            [
                "nvidia-smi",
                "--query-gpu=memory.total,memory.used",
                "--format=csv,noheader,nounits",
            ],
            timeout=3,
        )
        if r.returncode == 0 and r.stdout.strip():
            total, used = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
            stats["vram_total_mib"] = int(float(total))
            stats["vram_used_mib"] = int(float(used))
    except Exception:
        pass
    return stats


def kill_pid_tree(pid: int) -> None:
    if pid <= 0:
        return
    run_silent(["taskkill", "/PID", str(pid), "/T", "/F"])


def stop_port(port: int) -> list[int]:
    killed = []
    for pid in port_pids(port):
        kill_pid_tree(pid)
        killed.append(pid)
    # also sweep known engine names if port still held shortly after
    time.sleep(0.6)
    for name in ("strata-q4-lite.exe", "strata.exe", "strata-vision.exe"):
        run_silent(["taskkill", "/IM", name, "/F"])
    time.sleep(0.4)
    for pid in port_pids(port):
        kill_pid_tree(pid)
        killed.append(pid)
    return sorted(set(killed))


def build_env(reg: dict) -> dict:
    env = os.environ.copy()
    extras = [d for d in reg.get("cuda_path_dirs", []) if Path(d).exists()]
    if extras:
        env["PATH"] = os.pathsep.join(extras + [env.get("PATH", "")])
    return env


def start_model(mid: str) -> dict:
    reg = load_registry()
    model = model_by_id(mid)
    if not model:
        return {"ok": False, "error": "unknown model"}
    terminal = Path(reg["strata_terminal"])
    config = terminal / model["config"]
    if not config.exists():
        return {"ok": False, "error": f"config missing: {config}"}
    py = Path(reg.get("python") or sys.executable)
    if not py.exists():
        py = Path(sys.executable)
    port = int(model["port"])

    with _lock:
        # one server per port
        stop_port(port)
        save_state({"owner_pid": None, "model_id": None, "started_at": None, "port": None})

        cmd = [
            str(py),
            "strata.py",
            "serve",
            "--config",
            model["config"],
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        creation = 0
        if sys.platform == "win32":
            # New group + no console window; keeps serving after the panel closes.
            creation = subprocess.CREATE_NEW_PROCESS_GROUP | 0x08000000  # CREATE_NO_WINDOW
        log_path = terminal / f"launcher-{model['id']}.log"
        logf = open(log_path, "a", encoding="utf-8", errors="replace")
        logf.write(f"\n==== launch {time.strftime('%Y-%m-%d %H:%M:%S')} {mid} ====\n")
        logf.flush()
        proc = subprocess.Popen(
            cmd,
            cwd=str(terminal),
            env=build_env(reg),
            stdout=logf,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=creation,
            close_fds=False,
        )
        state = {
            "owner_pid": proc.pid,
            "model_id": mid,
            "started_at": time.time(),
            "port": port,
            "log": str(log_path),
        }
        save_state(state)
    return {"ok": True, "state": state, "log": str(log_path)}


def match_running_model(api: dict | None) -> str | None:
    if not api or not api.get("ok"):
        return None
    api_id = (api.get("id") or "").lower()
    for m in load_registry()["models"]:
        name = (m.get("model_name") or "").lower()
        if name and name == api_id:
            return m["id"]
    for m in load_registry()["models"]:
        name = (m.get("model_name") or "").lower()
        if name and name in api_id:
            return m["id"]
    state = load_state()
    if state.get("model_id"):
        return state["model_id"]
    return None


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


def build_status_payload() -> dict:
    reg = load_registry()
    state = load_state()
    ports = sorted({int(m["port"]) for m in reg["models"]})
    live = {}
    for port in ports:
        api = probe_api(port)
        live[str(port)] = {
            "listening_pids": port_pids(port),
            "api": api,
        }
    active_id = None
    for port, info in live.items():
        mid = match_running_model(info.get("api"))
        if mid:
            active_id = mid
            break
    models = []
    for m in reg["models"]:
        port = int(m["port"])
        info = live[str(port)]
        api = info["api"] or {}
        running = bool(api.get("ok")) and (
            active_id == m["id"]
            or (state.get("model_id") == m["id"] and bool(info["listening_pids"]))
        )
        # if API up but we can't match, mark the state model or first match only
        if api.get("ok") and active_id is None and state.get("model_id") == m["id"]:
            running = True
            active_id = m["id"]
        models.append(
            {
                **m,
                "running": running and active_id == m["id"],
                "api": api if (api.get("ok") and active_id == m["id"]) else {"ok": False},
                "urls": {
                    "openai": f"http://127.0.0.1:{port}/v1",
                    "chat": f"http://127.0.0.1:{port}/",
                    "models": f"http://127.0.0.1:{port}/v1/models",
                },
            }
        )
    # ensure only one running flag if API id matches one model
    if active_id:
        for m in models:
            m["running"] = m["id"] == active_id and bool(live[str(m["port"])]["api"].get("ok"))
            if m["running"]:
                m["api"] = live[str(m["port"])]["api"]
    return {
        "ok": True,
        "system": system_stats(),
        "state": state,
        "active_id": active_id,
        "models": models,
        "ports": live,
    }


@app.get("/api/status")
def api_status():
    return jsonify(build_status_payload())


@app.post("/api/start")
def api_start():
    body = request.get_json(force=True, silent=True) or {}
    mid = body.get("id")
    if not mid:
        return jsonify({"ok": False, "error": "id required"}), 400
    result = start_model(mid)
    code = 200 if result.get("ok") else 400
    return jsonify(result), code


@app.post("/api/stop")
def api_stop():
    body = request.get_json(force=True, silent=True) or {}
    reg = load_registry()
    ports = sorted({int(m["port"]) for m in reg["models"]})
    if body.get("id"):
        m = model_by_id(body["id"])
        ports = [int(m["port"])] if m else ports
    killed = []
    for p in ports:
        killed.extend(stop_port(p))
    save_state({"owner_pid": None, "model_id": None, "started_at": None, "port": None})
    return jsonify({"ok": True, "killed": sorted(set(killed))})


@app.post("/api/stop-all")
def api_stop_all():
    reg = load_registry()
    killed = []
    for p in sorted({int(m["port"]) for m in reg["models"]}):
        killed.extend(stop_port(p))
    save_state({"owner_pid": None, "model_id": None, "started_at": None, "port": None})
    return jsonify({"ok": True, "killed": sorted(set(killed))})


def stop_models_by_id(mid: str | None) -> dict:
    reg = load_registry()
    ports = sorted({int(m["port"]) for m in reg["models"]})
    if mid:
        m = model_by_id(mid)
        ports = [int(m["port"])] if m else ports
    killed = []
    for p in ports:
        killed.extend(stop_port(p))
    save_state({"owner_pid": None, "model_id": None, "started_at": None, "port": None})
    return {"ok": True, "killed": sorted(set(killed))}


register_companion_routes(
    app,
    app_dir=APP_DIR,
    load_registry=load_registry,
    api_status_payload=build_status_payload,
    start_model=start_model,
    stop_models=stop_models_by_id,
)


def main():
    reg = load_registry()
    port = int(reg.get("launcher_port") or 8765)
    companion = reg.get("companion") or {}
    host = str(companion.get("bind_host") or "0.0.0.0")
    # open browser once
    def _open():
        time.sleep(0.8)
        try:
            import webbrowser

            webbrowser.open(f"http://127.0.0.1:{port}/")
        except Exception:
            pass

    threading.Thread(target=_open, daemon=True).start()
    token_path = APP_DIR / "companion_token.txt"
    print(f"NEUROLOCAL Launcher  http://127.0.0.1:{port}/  (bind {host})")
    print(f"Companion API        /api/companion/*  token file: {token_path}")
    app.run(host=host, port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
