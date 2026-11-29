import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
for p in ("services/engine", "services/ai", "services/api"):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("SECRET_KEY", "test-secret")

import httpx2 as httpx  # noqa: E402

from caelum_api.app import create_app  # noqa: E402
from caelum_api.config import settings  # noqa: E402
from caelum_api.db import Database  # noqa: E402
from caelum_api.security import limiter  # noqa: E402

PROFILE = {"name": "Asha", "relation": "self", "birth_date": "1990-08-15", "birth_time": "06:30",
           "time_accuracy": "exact", "place_label": "Kolkata, India", "latitude": 22.5726, "longitude": 88.3639,
           "timezone": "Asia/Kolkata"}
PARTNER = {**PROFILE, "name": "Ravi", "relation": "partner", "birth_date": "1988-02-03", "birth_time": "21:10",
           "latitude": 51.5074, "longitude": -0.1278, "timezone": "Europe/London", "place_label": "London"}


@pytest.fixture()
def app():
    limiter.reset()
    a = create_app(":memory:")
    a.state.db = Database(":memory:")
    a.state.db.migrate(settings.migrations_dir)
    return a


def client(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                             headers={"origin": "http://test"})


def run(coro):
    return asyncio.run(coro)


async def register(c, email="a@example.com"):
    r = await c.post("/api/auth/register", json={"email": email, "password": "correct horse battery", "display_name": "Asha", "age_confirmed": True})
    assert r.status_code == 201, r.text
    return r.json()["user"]


def parse_sse(text):
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


def test_auth_flow(app):
    async def go():
        async with client(app) as c:
            assert (await c.get("/api/auth/me")).json()["user"] is None
            await register(c)
            me = (await c.get("/api/auth/me")).json()["user"]
            assert me["email"] == "a@example.com" and me["preferences"]["language"] == "en"
            dup = await c.post("/api/auth/register", json={"email": "A@example.com", "password": "another password", "display_name": "x", "age_confirmed": True})
            assert dup.status_code == 409
            await c.post("/api/auth/logout")
            assert (await c.get("/api/auth/me")).json()["user"] is None
            bad = await c.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong password!"})
            assert bad.status_code == 401
            ok = await c.post("/api/auth/login", json={"email": "a@example.com", "password": "correct horse battery"})
            assert ok.status_code == 200
            prov = (await c.get("/api/auth/providers")).json()
            assert prov["email"] and not prov["google"]
            assert (await c.get("/api/auth/oauth/google/start")).status_code == 404
    run(go())


def test_guest_upgrade_keeps_profiles(app):
    async def go():
        async with client(app) as c:
            g = (await c.post("/api/auth/guest")).json()["user"]
            assert g["is_guest"]
            r = await c.post("/api/profiles", json=PROFILE)
            assert r.status_code == 201
            u = await register(c, "guest@example.com")
            assert u["id"] == g["id"] and not u["is_guest"]
            assert len((await c.get("/api/profiles")).json()["profiles"]) == 1
    run(go())


def test_profile_validation_and_charts(app):
    async def go():
        async with client(app) as c:
            await register(c)
            bad = await c.post("/api/profiles", json={**PROFILE, "timezone": "Mars/Olympus"})
            assert bad.status_code == 422
            bad2 = await c.post("/api/profiles", json={**PROFILE, "birth_time": None})
            assert bad2.status_code == 422
            p = (await c.post("/api/profiles", json=PROFILE)).json()["profile"]
            assert p["is_primary"]
            w = (await c.get(f"/api/profiles/{p['id']}/chart?system=western")).json()
            assert w["big_three"] == {"sun": "leo", "moon": "gemini", "rising": "virgo"}
            v = (await c.get(f"/api/profiles/{p['id']}/chart?system=vedic&ayanamsa=lahiri")).json()
            assert v["lagna"]["rashi"] == "Simha" and v["janma_nakshatra"]["name"] == "Rohini"
            ins = (await c.get(f"/api/profiles/{p['id']}/insight")).json()
            assert ins["text"] and ins["disclaimer"]
            unknown = (await c.post("/api/profiles", json={**PROFILE, "name": "U", "time_accuracy": "unknown", "birth_time": None})).json()["profile"]
            uw = (await c.get(f"/api/profiles/{unknown['id']}/chart")).json()
            assert uw["houses"] is None
            q = (await c.get("/api/geo/search?q=melb")).json()
            assert q["results"][0]["timezone"] == "Australia/Melbourne"
            assert (await c.get("/api/sky?system=vedic")).json()["zodiac"] == "sidereal"
            assert "events" in (await c.get("/api/events?days=10")).json()
    run(go())


def test_authorization_isolation(app):
    async def go():
        async with client(app) as a, client(app) as b:
            await register(a, "a@example.com")
            await register(b, "b@example.com")
            pa = (await a.post("/api/profiles", json=PROFILE)).json()["profile"]
            assert (await b.get(f"/api/profiles/{pa['id']}/chart")).status_code == 404
            assert (await b.delete(f"/api/profiles/{pa['id']}")).status_code == 404
            ca = (await a.post("/api/conversations", json={})).json()["conversation"]
            assert (await b.get(f"/api/conversations/{ca['id']}")).status_code == 404
            assert (await b.post(f"/api/conversations/{ca['id']}/messages", json={"content": "hi"})).status_code == 404
            assert (await b.post("/api/conversations", json={"profile_id": pa["id"]})).status_code == 404
    run(go())


def test_chat_stream_regenerate_feedback_delete(app):
    async def go():
        async with client(app) as c:
            await register(c)
            p = (await c.post("/api/profiles", json=PROFILE)).json()["profile"]
            info = (await c.get("/api/ai/info")).json()
            assert info["is_mock"] and info["suggestions"]
            convo = (await c.post("/api/conversations", json={"tradition": "vedic"})).json()["conversation"]
            assert convo["profile_id"] == p["id"]
            r = await c.post(f"/api/conversations/{convo['id']}/messages", json={"content": "What do my transits look like today?"})
            assert r.headers["content-type"].startswith("text/event-stream")
            events = parse_sse(r.text)
            types = [e["type"] for e in events]
            assert types[0] == "start" and "meta" in types and "tool" in types and types[-1] == "done"
            text = "".join(e["text"] for e in events if e["type"] == "delta")
            assert "Simha" in text and "Right now" in text
            assert events[-1]["is_mock"] is True and events[-1]["status"] == "complete"
            detail = (await c.get(f"/api/conversations/{convo['id']}")).json()
            assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
            assert detail["conversation"]["title"].startswith("What do my transits")
            aid = detail["messages"][1]["id"]
            fb = await c.post(f"/api/messages/{aid}/feedback", json={"rating": 1})
            assert fb.status_code == 200
            regen = parse_sse((await c.post(f"/api/messages/{aid}/regenerate")).text)
            assert regen[-1]["status"] == "complete" and regen[0]["message_id"] != aid
            detail = (await c.get(f"/api/conversations/{convo['id']}")).json()
            assert len(detail["messages"]) == 2 and detail["messages"][1]["id"] == regen[0]["message_id"]
            assert (await c.delete(f"/api/conversations/{convo['id']}")).status_code == 200
            assert (await c.get(f"/api/conversations/{convo['id']}")).status_code == 404
    run(go())


def test_cancel_marks_message_cancelled(app):
    async def go():
        async with client(app) as c:
            await register(c)
            await c.post("/api/profiles", json=PROFILE)
            convo = (await c.post("/api/conversations", json={})).json()["conversation"]

            async def canceller():
                for _ in range(200):
                    await asyncio.sleep(0.02)
                    d = app.state.db.one("SELECT id FROM messages WHERE role='assistant' AND status='streaming'")
                    if d:
                        await asyncio.sleep(0.05)
                        return (await c.post(f"/api/messages/{d['id']}/cancel")).json()

            send = c.post(f"/api/conversations/{convo['id']}/messages", json={"content": "Tell me about my career in depth"})
            resp, cancel_result = await asyncio.gather(send, canceller())
            assert cancel_result == {"cancelled": True}
            assert parse_sse(resp.text)[-1]["status"] == "cancelled"
    run(go())


def test_crisis_message_gets_support_response(app):
    async def go():
        async with client(app) as c:
            await register(c)
            convo = (await c.post("/api/conversations", json={})).json()["conversation"]
            ev = parse_sse((await c.post(f"/api/conversations/{convo['id']}/messages", json={"content": "I want to kill myself"})).text)
            text = "".join(e["text"] for e in ev if e["type"] == "delta")
            assert "findahelpline" in text
    run(go())


def test_guest_quota(app):
    async def go():
        async with client(app) as c:
            await c.post("/api/auth/guest")
            convo = (await c.post("/api/conversations", json={})).json()["conversation"]
            for _ in range(settings.guest_messages_per_day):
                await c.post(f"/api/conversations/{convo['id']}/messages", json={"content": "hello"})
            r = await c.post(f"/api/conversations/{convo['id']}/messages", json={"content": "hello"})
            assert r.status_code == 429 and r.json()["error"]["code"] == "quota_exceeded"
    run(go())


def test_compatibility(app):
    async def go():
        async with client(app) as c:
            await register(c)
            a = (await c.post("/api/profiles", json=PROFILE)).json()["profile"]
            b = (await c.post("/api/profiles", json=PARTNER)).json()["profile"]
            v = (await c.post("/api/compatibility", json={"profile_a": a["id"], "profile_b": b["id"], "system": "vedic"})).json()
            assert 0 <= v["ashtakoota"]["total"] <= 36 and v["people"]["person_b"] == "Ravi"
            w = (await c.post("/api/compatibility", json={"profile_a": a["id"], "profile_b": b["id"], "system": "western"})).json()
            assert "aspects" in w
    run(go())


def test_privacy_consent_export_delete(app):
    async def go():
        async with client(app) as c:
            u = await register(c)
            assert (await c.get("/api/account/consents")).json()["consents"]["training_data"] is False
            r = await c.put("/api/account/consents", json={"training_data": True})
            assert r.json()["consents"]["training_data"] is True
            await c.post("/api/profiles", json=PROFILE)
            export = (await c.get("/api/account/export")).json()
            assert export["account"]["id"] == u["id"] and len(export["birth_profiles"]) == 1
            assert (await c.delete("/api/account")).json()["deleted"]
            assert app.state.db.one("SELECT COUNT(*) n FROM birth_profiles")["n"] == 0
            assert app.state.db.one("SELECT COUNT(*) n FROM users")["n"] == 0
    run(go())


def test_admin_ai_config_requires_role_and_audits(app):
    async def go():
        async with client(app) as c:
            await register(c)
            assert (await c.get("/api/admin/ai-config")).status_code == 403
            app.state.db.execute("UPDATE users SET role = 'admin'")
            cfg = (await c.get("/api/admin/ai-config")).json()
            assert "vllm" in cfg["provider_kinds"]
            new = {"models": [{"id": "qwen-a", "provider": "vllm", "base_url": "http://gpu:8000/v1", "model": "caelum/qwen", "weight": 10},
                              {"id": "mock-dev", "provider": "mock", "weight": 90}], "fallback_ids": ["mock-dev"]}
            r = await c.put("/api/admin/ai-config", json=new, headers={"content-type": "application/json"})
            assert r.status_code == 200 and r.json()["config"]["models"][0]["id"] == "qwen-a"
            bad = await c.put("/api/admin/ai-config", json={"models": [{"id": "x", "provider": "nope"}]})
            assert bad.status_code == 422
            log = (await c.get("/api/admin/audit-log")).json()["entries"]
            assert any(e["action"] == "admin.ai_config.update" for e in log)
    run(go())


def test_csrf_origin_rejected(app):
    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/api/auth/guest", headers={"origin": "https://evil.example"})
            assert r.status_code == 403
            r2 = await c.post("/api/auth/register", content="x", headers={"content-type": "text/plain"})
            assert r2.status_code == 415
    run(go())


def test_rate_limit_on_login(app):
    async def go():
        async with client(app) as c:
            codes = [(await c.post("/api/auth/login", json={"email": "x@example.com", "password": "nope"})).status_code for _ in range(12)]
            assert 429 in codes
    run(go())


def test_security_headers(app):
    async def go():
        async with client(app) as c:
            r = await c.get("/api/health")
            assert r.json()["status"] == "ok"
            assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
            assert r.headers["cache-control"] == "no-store"
    run(go())
