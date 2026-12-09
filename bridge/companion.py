"""NEUROLOCAL companion bridge — phone API over OpenCode + Strata launcher."""
from __future__ import annotations

import base64
import json
import secrets
import urllib.error
import urllib.parse
import urllib.request
from functools import wraps
from pathlib import Path
from typing import Any, Callable

from flask import Flask, jsonify, request

TOKEN_NAME = "companion_token.txt"


def ensure_token(app_dir: Path) -> str:
    path = app_dir / TOKEN_NAME
    if path.exists():
        token = path.read_text(encoding="utf-8").strip()
        if token:
            return token
    token = secrets.token_urlsafe(32)
    path.write_text(token + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except Exception:
        pass
    return token


def load_opencode_password(reg: dict, app_dir: Path) -> str | None:
    """Password for OpenCode Basic auth (username always 'opencode')."""
    import os

    env = os.environ.get("OPENCODE_PASSWORD") or os.environ.get("OPENCODE_SERVER_PASSWORD")
    if env:
        return env
    explicit = (reg.get("companion") or {}).get("opencode_password")
    if explicit:
        return str(explicit)
    for candidate in (
        (reg.get("companion") or {}).get("opencode_password_file"),
        str(Path.home() / ".config" / "opencode" / "service.json"),
    ):
        if not candidate:
            continue
        p = Path(candidate)
        if not p.is_absolute():
            p = app_dir / p
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("password"):
                return str(data["password"])
            # plain text file
            text = p.read_text(encoding="utf-8").strip()
            if text and not text.startswith("{"):
                return text
        except Exception:
            try:
                text = p.read_text(encoding="utf-8").strip()
                if text:
                    return text
            except Exception:
                pass
    return None


def opencode_base(reg: dict) -> str:
    url = (reg.get("companion") or {}).get("opencode_url") or "http://127.0.0.1:28894"
    return url.rstrip("/")


def _opencode_candidate_urls(reg: dict) -> list[str]:
    """Prefer configured URL, then common defaults, then ports owned by OpenCode.exe."""
    seen: set[str] = set()
    out: list[str] = []

    def add(url: str) -> None:
        u = url.rstrip("/")
        if u and u not in seen:
            seen.add(u)
            out.append(u)

    add(opencode_base(reg))
    for port in (28894, 28962, 4096, 49374):
        add(f"http://127.0.0.1:{port}")

    try:
        import subprocess
        import sys

        creation = 0x08000000 if sys.platform == "win32" else 0
        # Map OpenCode process ids
        task = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq OpenCode.exe", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            check=False,
            creationflags=creation,
        )
        pids: set[str] = set()
        for line in task.stdout.splitlines():
            # "OpenCode.exe","1234","Session Name","0","12,345 K"
            parts = [p.strip().strip('"') for p in line.split(",")]
            if len(parts) >= 2 and parts[1].isdigit():
                pids.add(parts[1])
        if pids:
            net = subprocess.run(
                ["netstat", "-ano"],
                capture_output=True,
                text=True,
                check=False,
                creationflags=creation,
                encoding="utf-8",
                errors="ignore",
            )
            for line in net.stdout.splitlines():
                if "LISTENING" not in line.upper():
                    continue
                parts = line.split()
                if len(parts) < 5:
                    continue
                pid = parts[-1]
                if pid not in pids:
                    continue
                addr = parts[1]  # 127.0.0.1:28962
                if ":" not in addr:
                    continue
                port = addr.rsplit(":", 1)[-1]
                if port.isdigit():
                    add(f"http://127.0.0.1:{port}")
    except Exception:
        pass
    return out


def resolve_opencode(reg: dict, password: str | None) -> tuple[str, int, Any]:
    """Return (base_url, http_code, payload) for the first reachable OpenCode API."""
    last: tuple[str, int, Any] = (opencode_base(reg), 0, {"error": "opencode unreachable"})
    for base in _opencode_candidate_urls(reg):
        code, info = http_json("GET", f"{base}/api/info", password=password, timeout=1.5)
        if code in (404, 0):
            code, info = http_json("GET", f"{base}/api/session?limit=1", password=password, timeout=1.5)
        last = (base, code, info)
        if code == 401 or 200 <= code < 300:
            return base, code, info
    return last


def opencode_db_path(reg: dict) -> Path:
    custom = (reg.get("companion") or {}).get("opencode_db")
    if custom:
        return Path(custom)
    return Path.home() / ".local" / "share" / "opencode" / "opencode.db"


def sessions_from_db(db_path: Path, limit: int = 50) -> list[dict]:
    import sqlite3

    if not db_path.exists():
        return []
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        # Prefer session_v2 when present
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        table = "session_v2" if "session_v2" in tables else "session"
        cols = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        order = "time_updated DESC" if "time_updated" in cols else "rowid DESC"
        rows = con.execute(
            f"SELECT * FROM {table} ORDER BY {order} LIMIT ?",
            (int(limit),),
        ).fetchall()
        out: list[dict] = []
        for row in rows:
            d = dict(row)
            tokens = {
                "input": int(d.get("tokens_input") or 0),
                "output": int(d.get("tokens_output") or 0),
                "reasoning": int(d.get("tokens_reasoning") or 0),
                "cache": int(d.get("tokens_cache_read") or 0),
                "total": 0,
            }
            tokens["total"] = tokens["input"] + tokens["output"] + tokens["reasoning"]
            meta = d.get("metadata")
            model = None
            agent = None
            if isinstance(meta, str) and meta.strip().startswith("{"):
                try:
                    md = json.loads(meta)
                    model = md.get("model") or md.get("modelID")
                    agent = md.get("agent")
                except Exception:
                    pass
            out.append(
                {
                    "id": d.get("id"),
                    "title": d.get("title") or d.get("slug") or d.get("id"),
                    "projectID": d.get("project_id"),
                    "agent": agent,
                    "model": model if isinstance(model, str) else None,
                    "outcome": None,
                    "cost": d.get("cost"),
                    "tokens": tokens,
                    "updated": d.get("time_updated") or d.get("updated"),
                    "created": d.get("time_created") or d.get("created"),
                    "source": "db",
                }
            )
        return out
    finally:
        con.close()


def estimate_tokens_per_sec(db_path: Path, session_id: str | None = None) -> float | None:
    """Rough output tok/s from recent session_message timestamps in OpenCode DB."""
    import sqlite3

    if not db_path.exists():
        return None
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        table = "session_v2" if "session_v2" in tables else "session"
        if session_id is None:
            row = con.execute(
                f"SELECT id FROM {table} ORDER BY time_updated DESC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            session_id = row[0]
        row = con.execute(
            f"SELECT tokens_output, time_created, time_updated FROM {table} WHERE id = ?",
            (session_id,),
        ).fetchone()
        if not row:
            return None
        out_tok, created, updated = row
        out_tok = float(out_tok or 0)
        # timestamps appear to be ms epoch in current OpenCode DB
        created = float(created or 0)
        updated = float(updated or 0)
        if updated > 1e12:
            created /= 1000.0
            updated /= 1000.0
        dt = max(updated - created, 1.0)
        if out_tok <= 0:
            return 0.0
        return round(out_tok / dt, 3)
    except Exception:
        return None
    finally:
        con.close()


def session_detail_from_db(db_path: Path, session_id: str) -> dict | None:
    import sqlite3

    if not db_path.exists():
        return None
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        table = "session_v2" if "session_v2" in tables else "session"
        row = con.execute(f"SELECT * FROM {table} WHERE id = ?", (session_id,)).fetchone()
        if not row:
            return None
        sessions = sessions_from_db(db_path, limit=500)
        session = next((s for s in sessions if s.get("id") == session_id), None)
        if session is None:
            # rebuild single
            session = sessions_from_db(db_path, limit=1)
            session = session[0] if session else {"id": session_id}
            session["id"] = session_id

        messages: list[dict] = []
        if "session_message" in tables:
            msgs = con.execute(
                "SELECT id, type, data, time_created FROM session_message WHERE session_id = ? ORDER BY seq ASC LIMIT 80",
                (session_id,),
            ).fetchall()
            for m in msgs:
                data = m["data"]
                text = ""
                role = m["type"] or "unknown"
                if isinstance(data, str) and data.startswith("{"):
                    try:
                        parsed = json.loads(data)
                        role = parsed.get("role") or role
                        parts = parsed.get("parts") or parsed.get("content") or []
                        if isinstance(parts, list):
                            bits = []
                            for p in parts:
                                if isinstance(p, dict) and p.get("text"):
                                    bits.append(str(p["text"])[:500])
                                elif isinstance(p, dict) and (p.get("tool") or p.get("type") == "tool"):
                                    bits.append(f"[tool:{p.get('tool') or p.get('name') or '?'}]")
                            text = "\n".join(bits)
                        elif parsed.get("text"):
                            text = str(parsed["text"])
                    except Exception:
                        text = data[:400]
                messages.append({"id": m["id"], "role": role, "text": text[:1200], "tokens": normalize_tokens({})})
        elif "message" in tables:
            msgs = con.execute(
                "SELECT id, data, time_created FROM message WHERE session_id = ? ORDER BY time_created ASC LIMIT 80",
                (session_id,),
            ).fetchall()
            for m in msgs:
                data = m["data"]
                text = data[:1200] if isinstance(data, str) else ""
                messages.append({"id": m["id"], "role": "message", "text": text, "tokens": normalize_tokens({})})

        return {"session": session, "messages": messages, "context": None, "source": "db"}
    finally:
        con.close()


def http_json(
    method: str,
    url: str,
    *,
    password: str | None,
    body: dict | None = None,
    timeout: float = 12.0,
) -> tuple[int, Any]:
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if password:
        raw = f"opencode:{password}".encode("utf-8")
        headers["Authorization"] = "Basic " + base64.b64encode(raw).decode("ascii")
    req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            if not raw.strip():
                return resp.status, None
            try:
                return resp.status, json.loads(raw)
            except json.JSONDecodeError:
                return resp.status, {"raw": raw}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw) if raw.strip() else {"error": exc.reason}
        except json.JSONDecodeError:
            payload = {"error": raw or str(exc.reason)}
        return exc.code, payload
    except Exception as exc:
        return 0, {"error": str(exc)}


def normalize_tokens(tokens: Any) -> dict:
    if not isinstance(tokens, dict):
        return {"input": 0, "output": 0, "reasoning": 0, "cache": 0, "total": 0}
    inp = int(tokens.get("input") or tokens.get("prompt") or 0)
    out = int(tokens.get("output") or tokens.get("completion") or 0)
    reason = int(tokens.get("reasoning") or tokens.get("thinking") or 0)
    cache = int(
        tokens.get("cache")
        or tokens.get("cacheRead")
        or tokens.get("cache_read")
        or 0
    )
    total = int(tokens.get("total") or (inp + out + reason))
    return {"input": inp, "output": out, "reasoning": reason, "cache": cache, "total": total}


def normalize_session(item: dict) -> dict:
    tokens = normalize_tokens(item.get("tokens"))
    time_info = item.get("time") if isinstance(item.get("time"), dict) else {}
    model = item.get("model")
    model_name = None
    if isinstance(model, dict):
        model_name = model.get("modelID") or model.get("id") or model.get("model")
    elif isinstance(model, str):
        model_name = model
    return {
        "id": item.get("id"),
        "title": item.get("title") or item.get("id") or "session",
        "projectID": item.get("projectID"),
        "agent": item.get("agent"),
        "model": model_name,
        "outcome": item.get("outcome"),
        "cost": item.get("cost"),
        "tokens": tokens,
        "updated": time_info.get("updated") or time_info.get("created") or item.get("updated"),
        "created": time_info.get("created"),
    }


def extract_session_list(payload: Any) -> list[dict]:
    if isinstance(payload, list):
        return [normalize_session(x) for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in ("data", "sessions", "items"):
            if isinstance(payload.get(key), list):
                return [normalize_session(x) for x in payload[key] if isinstance(x, dict)]
    return []


def summarize_messages(payload: Any, limit: int = 40) -> list[dict]:
    rows: list[Any]
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("data"), list):
        rows = payload["data"]
    else:
        rows = []
    out: list[dict] = []
    for msg in rows[-limit:]:
        if not isinstance(msg, dict):
            continue
        role = msg.get("role") or msg.get("type") or "unknown"
        text = ""
        parts = msg.get("parts") or msg.get("content") or []
        if isinstance(parts, str):
            text = parts
        elif isinstance(parts, list):
            chunks = []
            for p in parts:
                if isinstance(p, str):
                    chunks.append(p)
                elif isinstance(p, dict):
                    if p.get("type") in ("text", "reasoning") and p.get("text"):
                        chunks.append(str(p["text"])[:500])
                    elif p.get("type") == "tool" or p.get("tool"):
                        name = p.get("tool") or p.get("name") or "tool"
                        chunks.append(f"[tool:{name}]")
            text = "\n".join(chunks)
        elif msg.get("text"):
            text = str(msg["text"])
        out.append(
            {
                "id": msg.get("id"),
                "role": role,
                "text": (text or "")[:1200],
                "tokens": normalize_tokens(msg.get("tokens") or {}),
            }
        )
    return out


def register_companion_routes(
    app: Flask,
    *,
    app_dir: Path,
    load_registry: Callable[[], dict],
    api_status_payload: Callable[[], dict],
    start_model: Callable[[str], dict],
    stop_models: Callable[[str | None], dict],
) -> None:
    token = ensure_token(app_dir)

    def require_bearer(fn: Callable):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            auth = request.headers.get("Authorization") or ""
            expected = f"Bearer {token}"
            if auth.strip() != expected:
                return jsonify({"ok": False, "error": "unauthorized"}), 401
            return fn(*args, **kwargs)

        return wrapper

    @app.after_request
    def companion_cors(resp):
        if request.path.startswith("/api/companion"):
            resp.headers["Access-Control-Allow-Origin"] = "*"
            resp.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        return resp

    @app.route("/api/companion/<path:_any>", methods=["OPTIONS"])
    def companion_options(_any: str):
        return ("", 204)

    @app.get("/api/companion/ping")
    @require_bearer
    def companion_ping():
        return jsonify({"ok": True, "service": "neurolocal-companion", "version": 1})

    @app.get("/api/companion/overview")
    @require_bearer
    def companion_overview():
        reg = load_registry()
        status = api_status_payload()
        password = load_opencode_password(reg, app_dir)
        base, code, info = resolve_opencode(reg, password)
        db_ok = opencode_db_path(reg).exists()
        if code == 401:
            oc = {
                "online": True,
                "url": base,
                "error": "auth_failed",
                "db": db_ok,
                "note": "sessions readable via local DB; steer needs opencode serve password",
            }
        elif 200 <= code < 300:
            oc = {"online": True, "url": base, "info": info if isinstance(info, dict) else None, "db": db_ok}
        else:
            err = None
            if isinstance(info, dict):
                err = info.get("error")
            oc = {
                "online": db_ok,
                "url": base,
                "error": err or f"http_{code}",
                "db": db_ok,
            }

        active = None
        for m in status.get("models") or []:
            if m.get("running"):
                active = {
                    "id": m.get("id"),
                    "title": m.get("title"),
                    "model_name": m.get("model_name"),
                    "context": m.get("context"),
                    "badge": m.get("badge"),
                }
                break

        tps = estimate_tokens_per_sec(opencode_db_path(reg))
        return jsonify(
            {
                "ok": True,
                "system": status.get("system") or {},
                "active_id": status.get("active_id"),
                "active_model": active,
                "strata_available": bool(active),
                "tokens_per_sec": tps,
                "models": [
                    {
                        "id": m.get("id"),
                        "title": m.get("title"),
                        "subtitle": m.get("subtitle"),
                        "badge": m.get("badge"),
                        "running": bool(m.get("running")),
                        "context": m.get("context"),
                        "note": m.get("note"),
                    }
                    for m in (status.get("models") or [])
                ],
                "opencode": oc,
                "state": status.get("state") or {},
            }
        )

    @app.get("/api/companion/sessions")
    @require_bearer
    def companion_sessions():
        reg = load_registry()
        password = load_opencode_password(reg, app_dir)
        base, probe_code, probe = resolve_opencode(reg, password)
        limit = request.args.get("limit") or "50"
        code, payload = 0, {"error": "skipped"}
        if 200 <= probe_code < 300:
            code, payload = http_json(
                "GET",
                f"{base}/api/session?limit={urllib.parse.quote(str(limit))}",
                password=password,
                timeout=15.0,
            )
        if code == 200:
            sessions = extract_session_list(payload)
            return jsonify({"ok": True, "sessions": sessions, "count": len(sessions), "source": "api"})

        # Desktop OpenCode often rejects Basic auth; fall back to local DB (read-only).
        db_sessions = sessions_from_db(opencode_db_path(reg), limit=int(limit))
        if db_sessions:
            return jsonify(
                {
                    "ok": True,
                    "sessions": db_sessions,
                    "count": len(db_sessions),
                    "source": "db",
                    "api_error": (payload or {}).get("error")
                    if code
                    else ((probe or {}).get("error") if probe_code == 401 else "unreachable"),
                }
            )
        if probe_code == 401 or code == 401:
            return jsonify(
                {
                    "ok": False,
                    "error": "opencode auth failed — set OPENCODE_PASSWORD / companion password file, or keep desktop DB readable",
                    "sessions": [],
                }
            ), 502
        return jsonify(
            {"ok": False, "error": (payload or {}).get("error") or (probe or {}).get("error") or f"http_{code}", "sessions": []}
        ), 502

    @app.get("/api/companion/sessions/<session_id>")
    @require_bearer
    def companion_session_detail(session_id: str):
        reg = load_registry()
        password = load_opencode_password(reg, app_dir)
        base, probe_code, probe = resolve_opencode(reg, password)
        sid = urllib.parse.quote(session_id, safe="")
        code, session = 0, {"error": "skipped"}
        if 200 <= probe_code < 300:
            code, session = http_json("GET", f"{base}/api/session/{sid}", password=password, timeout=15.0)
        if code not in (200,):
            detail = session_detail_from_db(opencode_db_path(reg), session_id)
            if detail:
                detail["tokens_per_sec"] = estimate_tokens_per_sec(opencode_db_path(reg), session_id)
                return jsonify({"ok": True, **detail})
            if probe_code == 401:
                return jsonify({"ok": False, "error": "opencode auth failed and session not in local DB"}), 502
            if code == 0:
                return jsonify({"ok": False, "error": (session or {}).get("error") or "opencode unreachable"}), 502
            if code == 404:
                return jsonify({"ok": False, "error": "session not found"}), 404
            return jsonify({"ok": False, "error": (session or {}).get("error") or f"http_{code}"}), 502

        mcode, messages = http_json(
            "GET",
            f"{base}/api/session/{sid}/message",
            password=password,
            timeout=20.0,
        )
        msg_list = summarize_messages(messages if mcode == 200 else [])

        ccode, context = http_json(
            "GET",
            f"{base}/api/session/{sid}/context",
            password=password,
            timeout=10.0,
        )
        ctx = context if ccode == 200 and isinstance(context, dict) else None

        return jsonify(
            {
                "ok": True,
                "session": normalize_session(session if isinstance(session, dict) else {}),
                "raw_session": session if isinstance(session, dict) else {},
                "messages": msg_list,
                "context": ctx,
                "source": "api",
                "tokens_per_sec": estimate_tokens_per_sec(opencode_db_path(reg), session_id),
            }
        )

    @app.post("/api/companion/steer")
    @require_bearer
    def companion_steer():
        body = request.get_json(force=True, silent=True) or {}
        session_id = body.get("session_id") or body.get("sessionID")
        text = (body.get("text") or body.get("prompt") or "").strip()
        if not session_id:
            return jsonify({"ok": False, "error": "session_id required"}), 400
        if not text:
            return jsonify({"ok": False, "error": "text required"}), 400
        reg = load_registry()
        password = load_opencode_password(reg, app_dir)
        base, probe_code, probe = resolve_opencode(reg, password)
        if not (200 <= probe_code < 300):
            return jsonify({"ok": False, "error": (probe or {}).get("error") or "opencode unreachable"}), 502
        sid = urllib.parse.quote(str(session_id), safe="")
        # OpenCode 2 prompt body shapes vary; send both common forms.
        payload = {
            "text": text,
            "parts": [{"type": "text", "text": text}],
            "delivery": body.get("delivery") or "steer",
        }
        code, result = http_json(
            "POST",
            f"{base}/api/session/{sid}/prompt",
            password=password,
            body=payload,
            timeout=30.0,
        )
        if code == 0:
            return jsonify({"ok": False, "error": (result or {}).get("error") or "opencode unreachable"}), 502
        if code not in (200, 201, 202):
            return jsonify({"ok": False, "error": (result or {}).get("error") or f"http_{code}", "detail": result}), 502
        return jsonify({"ok": True, "result": result})

    @app.post("/api/companion/interrupt")
    @require_bearer
    def companion_interrupt():
        body = request.get_json(force=True, silent=True) or {}
        session_id = body.get("session_id") or body.get("sessionID")
        if not session_id:
            return jsonify({"ok": False, "error": "session_id required"}), 400
        reg = load_registry()
        password = load_opencode_password(reg, app_dir)
        base, probe_code, probe = resolve_opencode(reg, password)
        if not (200 <= probe_code < 300):
            return jsonify({"ok": False, "error": (probe or {}).get("error") or "opencode unreachable"}), 502
        sid = urllib.parse.quote(str(session_id), safe="")
        resume = "true" if body.get("resume") else "false"
        code, result = http_json(
            "POST",
            f"{base}/api/session/{sid}/interrupt?resume={resume}",
            password=password,
            body={},
            timeout=15.0,
        )
        if code == 0:
            return jsonify({"ok": False, "error": (result or {}).get("error") or "opencode unreachable"}), 502
        if code not in (200, 201):
            return jsonify({"ok": False, "error": (result or {}).get("error") or f"http_{code}", "detail": result}), 502
        return jsonify({"ok": True, "result": result})

    @app.post("/api/companion/models/start")
    @require_bearer
    def companion_model_start():
        body = request.get_json(force=True, silent=True) or {}
        mid = body.get("id")
        if not mid:
            return jsonify({"ok": False, "error": "id required"}), 400
        result = start_model(mid)
        code = 200 if result.get("ok") else 400
        return jsonify(result), code

    @app.post("/api/companion/models/stop")
    @require_bearer
    def companion_model_stop():
        body = request.get_json(force=True, silent=True) or {}
        result = stop_models(body.get("id"))
        return jsonify(result)

    # Expose token path hint only on localhost (for setup).
    @app.get("/api/companion/setup-hint")
    def companion_setup_hint():
        if request.remote_addr not in ("127.0.0.1", "::1"):
            return jsonify({"ok": False, "error": "localhost only"}), 403
        reg = load_registry()
        return jsonify(
            {
                "ok": True,
                "token_file": str(app_dir / TOKEN_NAME),
                "token_preview": token[:4] + "…" + token[-4:],
                "bind_host": (reg.get("companion") or {}).get("bind_host") or "0.0.0.0",
                "opencode_url": opencode_base(reg),
            }
        )
