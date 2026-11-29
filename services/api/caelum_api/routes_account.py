"""Privacy controls: consent, data export (portability) and account deletion,
plus admin-only AI configuration and audit log."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from pydantic import BaseModel
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from caelum_ai.prompt_store import available_versions
from caelum_ai.registry import PROVIDER_KINDS, AIConfig

from .config import settings
from .db import Database, new_id, now_iso
from .http import SESSION_COOKIE, ApiError, audit, db, endpoint, parse, require_role, require_user
from .routes_chat import load_ai_config

CONSENT_TYPES = ("training_data", "marketing")


def latest_consents(d: Database, user_id: str) -> dict[str, bool]:
    out = {t: False for t in CONSENT_TYPES}
    for r in d.all("SELECT consent_type, granted FROM consents WHERE user_id = ? ORDER BY created_at, rowid", (user_id,)):
        out[r["consent_type"]] = bool(r["granted"])
    return out


class ConsentIn(BaseModel):
    training_data: bool | None = None
    marketing: bool | None = None


@endpoint
async def consents(request: Request) -> Response:
    user = require_user(request)
    d = db(request)
    if request.method == "PUT":
        body = await parse(request, ConsentIn)
        for k, v in body.model_dump(exclude_none=True).items():
            d.insert("consents", {"id": new_id(), "user_id": user["id"], "consent_type": k, "granted": v,
                                  "policy_version": settings.policy_version, "created_at": now_iso()})
            audit(request, "consent.update", user["id"], {"type": k, "granted": v})
    return JSONResponse({"consents": latest_consents(d, user["id"]), "policy_version": settings.policy_version})


@endpoint
async def export_data(request: Request) -> Response:
    user = require_user(request)
    d = db(request)
    uid = user["id"]
    convos = d.all("SELECT * FROM conversations WHERE user_id = ?", (uid,))
    for c in convos:
        c["messages"] = d.all("SELECT id, role, content, status, model, created_at FROM messages WHERE conversation_id = ? ORDER BY created_at", (c["id"],))
    data = {
        "exported_at": now_iso(),
        "format": "caelum-export-v1",
        "account": {k: user[k] for k in ("id", "email", "display_name", "created_at", "is_guest")},
        "preferences": d.one("SELECT * FROM user_preferences WHERE user_id = ?", (uid,)),
        "birth_profiles": d.all("SELECT * FROM birth_profiles WHERE user_id = ?", (uid,)),
        "conversations": convos,
        "feedback": d.all("SELECT message_id, rating, comment, created_at FROM message_feedback WHERE user_id = ?", (uid,)),
        "consent_history": d.all("SELECT consent_type, granted, policy_version, created_at FROM consents WHERE user_id = ?", (uid,)),
    }
    audit(request, "account.export", uid)
    return JSONResponse(data, headers={"Content-Disposition": 'attachment; filename="caelum-data-export.json"'})


@endpoint
async def delete_account(request: Request) -> Response:
    user = require_user(request)
    if user["role"] == "admin":
        raise ApiError(409, "admin_account", "Admin accounts must be removed by another administrator.")
    audit(request, "account.delete", None, {"user_ref": user["id"][:8]})
    db(request).execute("DELETE FROM users WHERE id = ?", (user["id"],))  # cascades to all personal data
    resp = JSONResponse({"deleted": True})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp


def purge_expired(d: Database) -> int:
    """Retention policy: remove conversations older than the configured window
    and expired sessions/OTPs. Run at startup and via `manage purge`."""
    n = d.execute("DELETE FROM sessions WHERE expires_at < ?", (now_iso(),))
    n += d.execute("DELETE FROM phone_otps WHERE expires_at < ?", (now_iso(),))
    if settings.retention_days_conversations > 0:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=settings.retention_days_conversations)).isoformat(timespec="seconds")
        n += d.execute("DELETE FROM conversations WHERE updated_at < ?", (cutoff,))
    return n


# --------------------------------------------------------------------------- admin

def _redact(cfg: dict) -> dict:
    return cfg  # api keys are never stored in config (env var names only)


@endpoint
async def admin_ai_config(request: Request) -> Response:
    user = require_role(request, "admin")
    d = db(request)
    if request.method == "PUT":
        raw = await request.json()
        try:
            cfg = AIConfig.from_dict(raw)
        except (TypeError, ValueError) as exc:
            raise ApiError(422, "validation_error", str(exc)) from exc
        if cfg.prompt_version not in available_versions():
            raise ApiError(422, "validation_error", "unknown prompt version")
        before = load_ai_config(request).to_dict()
        value = json.dumps(cfg.to_dict())
        d.execute("DELETE FROM app_settings WHERE key = 'ai_config'")
        d.insert("app_settings", {"key": "ai_config", "value": value, "updated_at": now_iso(), "updated_by": user["id"]})
        audit(request, "admin.ai_config.update", "ai_config", {"before": before, "after": cfg.to_dict()})
    return JSONResponse({"config": _redact(load_ai_config(request).to_dict()), "provider_kinds": list(PROVIDER_KINDS),
                         "prompt_versions": available_versions()})


@endpoint
async def admin_audit(request: Request) -> Response:
    require_role(request, "admin")
    rows = db(request).all("SELECT * FROM audit_log ORDER BY created_at DESC LIMIT 200")
    for r in rows:
        r["details"] = json.loads(r["details"]) if r["details"] else None
    return JSONResponse({"entries": rows})


@endpoint
async def admin_stats(request: Request) -> Response:
    require_role(request, "admin")
    d = db(request)
    q = lambda sql: (d.one(sql) or {"n": 0})["n"]  # noqa: E731
    return JSONResponse({
        "users": q("SELECT COUNT(*) n FROM users WHERE is_guest = 0"),
        "guests": q("SELECT COUNT(*) n FROM users WHERE is_guest = 1"),
        "profiles": q("SELECT COUNT(*) n FROM birth_profiles"),
        "ai_messages": q("SELECT COUNT(*) n FROM messages WHERE role = 'assistant'"),
        "mock_messages": q("SELECT COUNT(*) n FROM messages WHERE role = 'assistant' AND is_mock = 1"),
        "feedback_positive": q("SELECT COUNT(*) n FROM message_feedback WHERE rating = 1"),
        "feedback_negative": q("SELECT COUNT(*) n FROM message_feedback WHERE rating = -1"),
        "training_consents": q("SELECT COUNT(DISTINCT user_id) n FROM consents c WHERE consent_type = 'training_data' AND granted = 1 "
                               "AND created_at = (SELECT MAX(created_at) FROM consents c2 WHERE c2.user_id = c.user_id AND c2.consent_type = 'training_data')"),
    })


routes = [
    Route("/api/account/consents", consents, methods=["GET", "PUT"]),
    Route("/api/account/export", export_data),
    Route("/api/account", delete_account, methods=["DELETE"]),
    Route("/api/admin/ai-config", admin_ai_config, methods=["GET", "PUT"]),
    Route("/api/admin/audit-log", admin_audit),
    Route("/api/admin/stats", admin_stats),
]
