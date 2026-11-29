from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import urlencode

from pydantic import BaseModel, Field, field_validator
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse, Response
from starlette.routing import Route

from .config import settings
from .db import new_id, now_iso
from .http import SESSION_COOKIE, ApiError, audit, current_user, db, endpoint, parse, rate_limit, require_user
from .security import hash_password, new_token, token_hash, verify_password

log = logging.getLogger("caelum.auth")

LANGS = ("en", "hi", "bn", "es", "fr", "de", "pt", "zh", "ja", "ko", "ar", "id")


EMAIL = r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$"


class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=320)
    password: str = Field(min_length=10, max_length=200)
    display_name: str = Field(min_length=1, max_length=80)
    age_confirmed: bool


class LoginIn(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=200)


class PreferencesIn(BaseModel):
    language: str | None = None
    tradition: Literal["western", "vedic"] | None = None
    personality: Literal["reflective", "analytical", "philosophical", "compassionate", "traditional"] | None = None
    house_system: Literal["placidus", "whole_sign", "equal"] | None = None
    ayanamsa: Literal["lahiri", "raman", "krishnamurti", "fagan_bradley"] | None = None
    interests: list[str] | None = Field(default=None, max_length=12)

    @field_validator("language")
    @classmethod
    def _lang(cls, v: str | None) -> str | None:
        if v is not None and v not in LANGS:
            raise ValueError("unsupported language")
        return v


def _ensure_prefs(request: Request, user_id: str) -> dict:
    d = db(request)
    row = d.one("SELECT * FROM user_preferences WHERE user_id = ?", (user_id,))
    if not row:
        d.insert("user_preferences", {"user_id": user_id, "updated_at": now_iso()})
        row = d.one("SELECT * FROM user_preferences WHERE user_id = ?", (user_id,))
    assert row
    import json
    row["interests"] = json.loads(row["interests"])
    return row


def public_user(request: Request, u: dict) -> dict:
    return {"id": u["id"], "email": u["email"], "display_name": u["display_name"], "role": u["role"],
            "is_guest": bool(u["is_guest"]), "preferences": _ensure_prefs(request, u["id"])}


def _start_session(request: Request, response: Response, user_id: str) -> None:
    token = new_token()
    d = db(request)
    d.insert("sessions", {"id": new_id(), "user_id": user_id, "token_hash": token_hash(token, settings.secret_key),
                          "created_at": now_iso(),
                          "expires_at": (datetime.now(timezone.utc) + timedelta(days=settings.session_days)).isoformat(timespec="seconds"),
                          "user_agent": (request.headers.get("user-agent") or "")[:200]})
    d.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (now_iso(), user_id))
    response.set_cookie(SESSION_COOKIE, token, max_age=settings.session_days * 86400, httponly=True,
                        secure=settings.cookie_secure, samesite="lax", path="/")


@endpoint
async def register(request: Request) -> Response:
    rate_limit(request, "auth", 10, 60)
    body = await parse(request, RegisterIn)
    if not body.age_confirmed:
        raise ApiError(422, "age_required", f"You must be at least {settings.min_age} to create an account.")
    d = db(request)
    email = body.email.lower()
    if d.one("SELECT id FROM users WHERE email = ?", (email,)):
        raise ApiError(409, "email_taken", "An account with this email already exists.")
    existing = current_user(request)
    if existing and existing["is_guest"]:
        d.execute("UPDATE users SET email = ?, password_hash = ?, display_name = ?, is_guest = 0 WHERE id = ?",
                  (email, hash_password(body.password), body.display_name, existing["id"]))
        user_id = existing["id"]
    else:
        user_id = new_id()
        d.insert("users", {"id": user_id, "email": email, "password_hash": hash_password(body.password),
                           "display_name": body.display_name, "is_guest": 0, "created_at": now_iso()})
    d.insert("consents", {"id": new_id(), "user_id": user_id, "consent_type": "training_data", "granted": 0,
                          "policy_version": settings.policy_version, "created_at": now_iso()})
    audit(request, "user.register", user_id, actor=user_id)
    user = d.one("SELECT * FROM users WHERE id = ?", (user_id,))
    resp = JSONResponse({"user": public_user(request, user)}, status_code=201)  # type: ignore[arg-type]
    _start_session(request, resp, user_id)
    return resp


@endpoint
async def login(request: Request) -> Response:
    rate_limit(request, "auth", 10, 60)
    body = await parse(request, LoginIn)
    user = db(request).one("SELECT * FROM users WHERE email = ?", (body.email.lower(),))
    if not verify_password(body.password, user["password_hash"] if user else None) or not user:
        raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")
    resp = JSONResponse({"user": public_user(request, user)})
    _start_session(request, resp, user["id"])
    return resp


@endpoint
async def guest(request: Request) -> Response:
    rate_limit(request, "guest", 20, 3600)
    existing = current_user(request)
    if existing:
        return JSONResponse({"user": public_user(request, existing)})
    uid = new_id()
    db(request).insert("users", {"id": uid, "display_name": None, "is_guest": 1, "created_at": now_iso()})
    resp = JSONResponse({"user": public_user(request, db(request).one("SELECT * FROM users WHERE id = ?", (uid,)))}, status_code=201)  # type: ignore[arg-type]
    _start_session(request, resp, uid)
    return resp


@endpoint
async def logout(request: Request) -> Response:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        db(request).execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token, settings.secret_key),))
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE, path="/")
    return resp


@endpoint
async def me(request: Request) -> Response:
    user = current_user(request)
    return JSONResponse({"user": public_user(request, user) if user else None})


@endpoint
async def update_preferences(request: Request) -> Response:
    import json
    user = require_user(request)
    body = await parse(request, PreferencesIn)
    _ensure_prefs(request, user["id"])
    changes = body.model_dump(exclude_none=True)
    if changes:
        if "interests" in changes:
            changes["interests"] = json.dumps([i[:40] for i in changes["interests"]])
        sets = ", ".join(f"{k} = ?" for k in changes)
        db(request).execute(f"UPDATE user_preferences SET {sets}, updated_at = ? WHERE user_id = ?",
                            [*changes.values(), now_iso(), user["id"]])
    return JSONResponse({"preferences": _ensure_prefs(request, user["id"])})


# --------------------------------------------------------------------------- OAuth (Google, Apple)

OIDC = {
    "google": {"authorize": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token",
               "jwks": "https://www.googleapis.com/oauth2/v3/certs", "issuer": ("https://accounts.google.com", "accounts.google.com"),
               "scope": "openid email profile"},
    "apple": {"authorize": "https://appleid.apple.com/auth/authorize", "token": "https://appleid.apple.com/auth/token",
              "jwks": "https://appleid.apple.com/auth/keys", "issuer": ("https://appleid.apple.com",), "scope": "name email"},
}


def provider_status() -> dict:
    return {
        "email": True,
        "google": bool(settings.google_client_id and settings.google_client_secret),
        "apple": bool(settings.apple_client_id and settings.apple_team_id and settings.apple_key_id and settings.apple_private_key),
        "phone": settings.phone_provider != "disabled",
    }


@endpoint
async def providers(request: Request) -> Response:
    return JSONResponse(provider_status())


def _sign(value: str) -> str:
    mac = hmac.new(settings.secret_key.encode(), value.encode(), hashlib.sha256).hexdigest()
    return f"{value}.{mac}"


def _unsign(signed: str) -> str | None:
    value, _, mac = signed.rpartition(".")
    good = hmac.new(settings.secret_key.encode(), value.encode(), hashlib.sha256).hexdigest()
    return value if hmac.compare_digest(mac, good) else None


def _client_id(provider: str) -> str:
    return (settings.google_client_id if provider == "google" else settings.apple_client_id) or ""


def _client_secret(provider: str) -> str:
    if provider == "google":
        return settings.google_client_secret or ""
    import jwt  # PyJWT
    now = int(time.time())
    return jwt.encode({"iss": settings.apple_team_id, "iat": now, "exp": now + 3000, "aud": "https://appleid.apple.com",
                       "sub": settings.apple_client_id}, (settings.apple_private_key or "").replace("\\n", "\n"),
                      algorithm="ES256", headers={"kid": settings.apple_key_id})


@endpoint
async def oauth_start(request: Request) -> Response:
    provider = request.path_params["provider"]
    if provider not in OIDC or not provider_status().get(provider):
        raise ApiError(404, "provider_not_configured", f"{provider.title()} sign-in is not configured on this server.")
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    params = {"client_id": _client_id(provider), "redirect_uri": f"{settings.public_origin}/api/auth/oauth/{provider}/callback",
              "response_type": "code", "scope": OIDC[provider]["scope"], "state": state,
              "code_challenge": challenge, "code_challenge_method": "S256"}
    if provider == "apple":
        params["response_mode"] = "form_post"
    resp = RedirectResponse(OIDC[provider]["authorize"] + "?" + urlencode(params), status_code=302)
    resp.set_cookie("caelum_oauth", _sign(f"{provider}|{state}|{verifier}"), max_age=600, httponly=True,
                    secure=settings.cookie_secure or provider == "apple", samesite="none" if provider == "apple" else "lax", path="/api/auth/oauth")
    return resp


@endpoint
async def oauth_callback(request: Request) -> Response:
    provider = request.path_params["provider"]
    if provider not in OIDC or not provider_status().get(provider):
        raise ApiError(404, "provider_not_configured", "Sign-in provider is not configured.")
    params = dict(request.query_params)
    if request.method == "POST":
        params.update({k: str(v) for k, v in (await request.form()).items()})
    raw = _unsign(request.cookies.get("caelum_oauth", ""))
    if not raw:
        raise ApiError(400, "oauth_state", "Sign-in session expired. Please try again.")
    cookie_provider, state, verifier = raw.split("|")
    if cookie_provider != provider or not hmac.compare_digest(state, params.get("state", "")):
        raise ApiError(400, "oauth_state", "Sign-in state did not match. Please try again.")

    import httpx2 as httpx
    import jwt

    async with httpx.AsyncClient(timeout=15) as client:
        tok = await client.post(OIDC[provider]["token"], data={
            "grant_type": "authorization_code", "code": params.get("code", ""), "code_verifier": verifier,
            "client_id": _client_id(provider), "client_secret": _client_secret(provider),
            "redirect_uri": f"{settings.public_origin}/api/auth/oauth/{provider}/callback"})
    if tok.status_code != 200:
        raise ApiError(401, "oauth_failed", "Sign-in could not be completed.")
    id_token = tok.json().get("id_token", "")
    key = jwt.PyJWKClient(OIDC[provider]["jwks"]).get_signing_key_from_jwt(id_token)
    claims = jwt.decode(id_token, key.key, algorithms=["RS256", "ES256"], audience=_client_id(provider),
                        issuer=list(OIDC[provider]["issuer"]))
    subject = claims["sub"]
    email = (claims.get("email") or "").lower() if claims.get("email_verified") in (True, "true") else None

    d = db(request)
    ident = d.one("SELECT user_id FROM auth_identities WHERE provider = ? AND provider_subject = ?", (provider, subject))
    if ident:
        user_id = ident["user_id"]
    else:
        existing = d.one("SELECT id FROM users WHERE email = ?", (email,)) if email else None
        user_id = existing["id"] if existing else new_id()
        if not existing:
            d.insert("users", {"id": user_id, "email": email, "display_name": claims.get("name"), "is_guest": 0, "created_at": now_iso()})
        d.insert("auth_identities", {"id": new_id(), "user_id": user_id, "provider": provider, "provider_subject": subject, "created_at": now_iso()})
    resp = RedirectResponse("/#/home", status_code=303)
    resp.delete_cookie("caelum_oauth", path="/api/auth/oauth")
    _start_session(request, resp, user_id)
    audit(request, "user.oauth_login", user_id, {"provider": provider}, actor=user_id)
    return resp


# --------------------------------------------------------------------------- Phone OTP

class PhoneIn(BaseModel):
    phone: str = Field(pattern=r"^\+[1-9]\d{6,14}$")


class PhoneVerifyIn(PhoneIn):
    code: str = Field(pattern=r"^\d{6}$")


def _phone_hash(phone: str) -> str:
    return hmac.new(settings.secret_key.encode(), phone.encode(), hashlib.sha256).hexdigest()


async def _send_sms(phone: str, code: str) -> None:
    if settings.phone_provider == "console":
        log.warning("DEV ONLY phone OTP for %s***: %s", phone[:4], code)
        return
    raise ApiError(501, "sms_provider_unavailable", "SMS delivery is not configured.")


@endpoint
async def phone_request(request: Request) -> Response:
    if settings.phone_provider == "disabled":
        raise ApiError(404, "provider_not_configured", "Phone sign-in is not configured on this server.")
    body = await parse(request, PhoneIn)
    rate_limit(request, "otp", 3, 600, key=_phone_hash(body.phone))
    code = f"{secrets.randbelow(10**6):06d}"
    db(request).insert("phone_otps", {"id": new_id(), "phone_hash": _phone_hash(body.phone), "code_hash": token_hash(code, settings.secret_key),
                                      "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(timespec="seconds"),
                                      "created_at": now_iso()})
    await _send_sms(body.phone, code)
    return JSONResponse({"sent": True})


@endpoint
async def phone_verify(request: Request) -> Response:
    if settings.phone_provider == "disabled":
        raise ApiError(404, "provider_not_configured", "Phone sign-in is not configured on this server.")
    body = await parse(request, PhoneVerifyIn)
    d = db(request)
    ph = _phone_hash(body.phone)
    otp = d.one("SELECT * FROM phone_otps WHERE phone_hash = ? AND expires_at > ? ORDER BY created_at DESC LIMIT 1", (ph, now_iso()))
    if not otp or otp["attempts"] >= 5:
        raise ApiError(401, "otp_invalid", "That code has expired. Request a new one.")
    d.execute("UPDATE phone_otps SET attempts = attempts + 1 WHERE id = ?", (otp["id"],))
    if not hmac.compare_digest(otp["code_hash"], token_hash(body.code, settings.secret_key)):
        raise ApiError(401, "otp_invalid", "That code is not correct.")
    d.execute("DELETE FROM phone_otps WHERE phone_hash = ?", (ph,))
    ident = d.one("SELECT user_id FROM auth_identities WHERE provider = 'phone' AND provider_subject = ?", (ph,))
    if ident:
        user_id = ident["user_id"]
    else:
        user_id = new_id()
        d.insert("users", {"id": user_id, "is_guest": 0, "created_at": now_iso()})
        d.insert("auth_identities", {"id": new_id(), "user_id": user_id, "provider": "phone", "provider_subject": ph, "created_at": now_iso()})
    resp = JSONResponse({"user": public_user(request, d.one("SELECT * FROM users WHERE id = ?", (user_id,)))})  # type: ignore[arg-type]
    _start_session(request, resp, user_id)
    return resp


routes = [
    Route("/api/auth/register", register, methods=["POST"]),
    Route("/api/auth/login", login, methods=["POST"]),
    Route("/api/auth/guest", guest, methods=["POST"]),
    Route("/api/auth/logout", logout, methods=["POST"]),
    Route("/api/auth/me", me),
    Route("/api/auth/providers", providers),
    Route("/api/auth/oauth/{provider}/start", oauth_start),
    Route("/api/auth/oauth/{provider}/callback", oauth_callback, methods=["GET", "POST"]),
    Route("/api/auth/phone/request", phone_request, methods=["POST"]),
    Route("/api/auth/phone/verify", phone_verify, methods=["POST"]),
    Route("/api/me/preferences", update_preferences, methods=["PATCH"]),
]
