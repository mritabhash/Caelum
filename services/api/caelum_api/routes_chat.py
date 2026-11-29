"""Conversation API: threads, streamed responses (SSE), cancellation,
regeneration, deletion and feedback. The browser talks only to this API;
model providers are reached exclusively through the orchestrator."""
from __future__ import annotations

import asyncio
import json
from typing import Any, Literal

from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

from caelum_ai.orchestrator import Orchestrator, TurnInput, TurnResult
from caelum_ai.prompt_store import PERSONALITIES
from caelum_ai.registry import AIConfig, build_provider, select_models
from caelum_ai.types import ChatMessage

from .config import settings
from .db import new_id, now_iso
from .engine_client import EngineError, birth_payload, engine
from .http import ApiError, db, endpoint, parse, rate_limit, require_user, today_utc_prefix

GENERATIONS: dict[str, asyncio.Event] = {}


def load_ai_config(request: Request) -> AIConfig:
    row = db(request).one("SELECT value FROM app_settings WHERE key = 'ai_config'")
    if row:
        return AIConfig.from_dict(json.loads(row["value"]))
    return AIConfig.from_env()


class ConversationIn(BaseModel):
    profile_id: str | None = None
    tradition: Literal["western", "vedic"] | None = None
    personality: Literal["reflective", "analytical", "philosophical", "compassionate", "traditional"] | None = None
    language: str | None = Field(default=None, max_length=8)
    title: str | None = Field(default=None, max_length=120)


class MessageIn(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class FeedbackIn(BaseModel):
    rating: Literal[-1, 1]
    comment: str | None = Field(default=None, max_length=1000)


def _owned_convo(request: Request, user: dict, cid: str) -> dict:
    c = db(request).one("SELECT * FROM conversations WHERE id = ? AND user_id = ?", (cid, user["id"]))
    if not c:
        raise ApiError(404, "not_found", "Conversation not found.")
    return c


def _owned_message(request: Request, user: dict, mid: str) -> tuple[dict, dict]:
    m = db(request).one("SELECT m.* FROM messages m JOIN conversations c ON c.id = m.conversation_id "
                        "WHERE m.id = ? AND c.user_id = ?", (mid, user["id"]))
    if not m:
        raise ApiError(404, "not_found", "Message not found.")
    return m, _owned_convo(request, user, m["conversation_id"])


def _public_message(m: dict) -> dict:
    out = {k: m[k] for k in ("id", "role", "content", "status", "created_at", "provider", "model", "prompt_version",
                             "safety_category", "reply_to")}
    out["is_mock"] = bool(m["is_mock"])
    out["tools_used"] = json.loads(m["tools_used"]) if m["tools_used"] else []
    return out


@endpoint
async def list_conversations(request: Request) -> Response:
    user = require_user(request)
    rows = db(request).all("SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id AND m.status != 'superseded') AS message_count "
                           "FROM conversations c WHERE c.user_id = ? ORDER BY c.updated_at DESC LIMIT 100", (user["id"],))
    for r in rows:
        r.pop("user_id")
    return JSONResponse({"conversations": rows})


@endpoint
async def create_conversation(request: Request) -> Response:
    user = require_user(request)
    body = await parse(request, ConversationIn)
    d = db(request)
    prefs = d.one("SELECT * FROM user_preferences WHERE user_id = ?", (user["id"],)) or {}
    profile_id = body.profile_id
    if profile_id:
        if not d.one("SELECT id FROM birth_profiles WHERE id = ? AND user_id = ?", (profile_id, user["id"])):
            raise ApiError(404, "not_found", "Profile not found.")
    else:
        primary = d.one("SELECT id FROM birth_profiles WHERE user_id = ? ORDER BY is_primary DESC, created_at LIMIT 1", (user["id"],))
        profile_id = primary["id"] if primary else None
    cid = new_id()
    d.insert("conversations", {"id": cid, "user_id": user["id"], "profile_id": profile_id,
                               "title": body.title or "New conversation",
                               "tradition": body.tradition or prefs.get("tradition", "western"),
                               "personality": body.personality or prefs.get("personality", "reflective"),
                               "language": body.language or prefs.get("language", "en"),
                               "created_at": now_iso(), "updated_at": now_iso()})
    c = _owned_convo(request, user, cid)
    c.pop("user_id")
    return JSONResponse({"conversation": c}, status_code=201)


@endpoint
async def conversation_detail(request: Request) -> Response:
    user = require_user(request)
    cid = request.path_params["id"]
    c = _owned_convo(request, user, cid)
    d = db(request)
    if request.method == "DELETE":
        d.execute("DELETE FROM conversations WHERE id = ?", (cid,))
        return JSONResponse({"deleted": True})
    if request.method == "PATCH":
        body = await parse(request, ConversationIn)
        changes = body.model_dump(exclude_none=True)
        if "profile_id" in changes and not d.one("SELECT id FROM birth_profiles WHERE id = ? AND user_id = ?", (changes["profile_id"], user["id"])):
            raise ApiError(404, "not_found", "Profile not found.")
        if changes:
            sets = ", ".join(f"{k} = ?" for k in changes)
            d.execute(f"UPDATE conversations SET {sets}, updated_at = ? WHERE id = ?", [*changes.values(), now_iso(), cid])
        c = _owned_convo(request, user, cid)
    msgs = d.all("SELECT * FROM messages WHERE conversation_id = ? AND status != 'superseded' ORDER BY created_at, rowid", (cid,))
    c.pop("user_id")
    return JSONResponse({"conversation": c, "messages": [_public_message(m) for m in msgs]})


class ApiToolExecutor:
    """Executes model tool calls with the user's own permissions only."""

    def __init__(self, request: Request, user: dict, profile: dict | None, tradition: str, prefs: dict) -> None:
        self.request, self.user, self.profile, self.tradition, self.prefs = request, user, profile, tradition, prefs

    def _opts(self) -> dict:
        return {"house_system": self.prefs.get("house_system", "placidus"), "ayanamsa": self.prefs.get("ayanamsa", "lahiri")}

    async def execute(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        d = db(self.request)
        if name == "list_profiles":
            rows = d.all("SELECT id, name, relation FROM birth_profiles WHERE user_id = ?", (self.user["id"],))
            return {"profiles": rows}
        if name == "get_upcoming_events":
            return await engine.call("events", {"days": int(args.get("days", 14)), "system": self.tradition,
                                                "ayanamsa": self._opts()["ayanamsa"]})
        if not self.profile:
            return {"error": "no birth profile selected"}
        moment = args.get("date")
        if name == "get_transits":
            out = await engine.call("transits", {"system": self.tradition, "birth": birth_payload(self.profile),
                                                 "options": self._opts(), "moment": moment})
            out.pop("positions_raw", None)
            return out
        if name == "get_panchang":
            p = self.profile
            return await engine.call("panchang", {"latitude": p["latitude"], "longitude": p["longitude"],
                                                  "timezone": p["timezone"], "moment": moment, "ayanamsa": self._opts()["ayanamsa"]})
        if name == "get_compatibility":
            other = d.one("SELECT * FROM birth_profiles WHERE id = ? AND user_id = ?", (args.get("other_profile_id"), self.user["id"]))
            if not other:
                return {"error": "profile not found among the user's saved profiles"}
            return await engine.call("compatibility", {"system": self.tradition, "person_a": birth_payload(self.profile),
                                                       "person_b": birth_payload(other), "options": self._opts()})
        return {"error": f"unknown tool {name}"}


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event, separators=(',', ':'))}\n\n"


def _quota(request: Request, user: dict, cfg: AIConfig) -> tuple[int, int]:
    limit = settings.guest_messages_per_day if user["is_guest"] else cfg.free_messages_per_day
    used = db(request).one("SELECT COUNT(*) AS n FROM messages m JOIN conversations c ON c.id = m.conversation_id "
                           "WHERE c.user_id = ? AND m.role = 'user' AND m.created_at >= ?", (user["id"], today_utc_prefix()))
    return limit, (used or {"n": 0})["n"]


async def _stream(request: Request, user: dict, convo: dict, user_text: str, user_msg_id: str, history: list[ChatMessage]) -> StreamingResponse:
    d = db(request)
    cfg = load_ai_config(request)
    prefs = d.one("SELECT * FROM user_preferences WHERE user_id = ?", (user["id"],)) or {}
    profile = d.one("SELECT * FROM birth_profiles WHERE id = ? AND user_id = ?", (convo["profile_id"], user["id"])) if convo["profile_id"] else None
    chart = None
    if profile:
        try:
            chart = await engine.call("chart", {"system": convo["tradition"], "birth": birth_payload(profile),
                                                "options": {"house_system": prefs.get("house_system", "placidus"),
                                                            "ayanamsa": prefs.get("ayanamsa", "lahiri")}})
        except EngineError:
            chart = None

    assistant_id = new_id()
    d.insert("messages", {"id": assistant_id, "conversation_id": convo["id"], "role": "assistant", "content": "",
                          "status": "streaming", "reply_to": user_msg_id, "created_at": now_iso()})
    turn = TurnInput(user_key=user["id"], user_message=user_text, history=history, language=convo["language"],
                     personality=convo["personality"], tradition=convo["tradition"], chart=chart,
                     profile={"id": profile["id"], "name": profile["name"], "relation": profile["relation"]} if profile else None,
                     tools=ApiToolExecutor(request, user, profile, convo["tradition"], prefs),
                     user_name=(profile["name"] if profile and profile["relation"] == "self" else user.get("display_name")) or "")
    result = TurnResult()
    cancel = asyncio.Event()
    GENERATIONS[assistant_id] = cancel
    queue: asyncio.Queue = asyncio.Queue()
    orch = Orchestrator(cfg, transport=getattr(request.app.state, "ai_transport", None))

    async def worker() -> None:
        try:
            async for ev in orch.run(turn, result):
                if cancel.is_set():
                    break
                await queue.put(ev)
        except Exception as exc:  # noqa: BLE001
            result.error = str(exc)
            await queue.put({"type": "error", "message": "The response was interrupted."})
        finally:
            await queue.put(None)

    task = asyncio.create_task(worker())

    def persist(status: str) -> None:
        d.execute("UPDATE messages SET content = ?, status = ?, provider = ?, model = ?, is_mock = ?, prompt_version = ?, "
                  "usage = ?, tools_used = ?, safety_category = ? WHERE id = ?",
                  (result.text, status, result.provider, result.model, int(result.is_mock), result.prompt_version,
                   json.dumps(result.usage), json.dumps(result.tools_used), result.safety_category, assistant_id))
        d.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now_iso(), convo["id"]))

    async def gen():
        finished = False
        yield _sse({"type": "start", "message_id": assistant_id, "user_message_id": user_msg_id})
        try:
            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if ev is None:
                    break
                yield _sse(ev)
            finished = True
        finally:
            if not task.done():
                task.cancel()
            GENERATIONS.pop(assistant_id, None)
            if cancel.is_set() or not finished:
                status = "cancelled"
            elif result.error and not result.text:
                status = "error"
            else:
                status = "complete"
            persist(status)
        yield _sse({"type": "done", "message_id": assistant_id, "status": status, "is_mock": result.is_mock,
                    "provider": result.provider, "model": result.model, "tools_used": result.tools_used})

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _history(request: Request, cid: str, before_id: str | None = None) -> list[ChatMessage]:
    rows = db(request).all("SELECT id, role, content, status FROM messages WHERE conversation_id = ? AND status IN ('complete', 'cancelled') "
                           "AND content != '' ORDER BY created_at, rowid", (cid,))
    out = []
    for r in rows:
        if r["id"] == before_id:
            break
        out.append(ChatMessage(r["role"], r["content"]))
    return out


@endpoint
async def send_message(request: Request) -> Response:
    user = require_user(request)
    convo = _owned_convo(request, user, request.path_params["id"])
    rate_limit(request, "chat", 12, 60, key=user["id"])
    body = await parse(request, MessageIn)
    cfg = load_ai_config(request)
    limit, used = _quota(request, user, cfg)
    if used >= limit:
        raise ApiError(429, "quota_exceeded",
                       "You've used today's free messages." + (" Create a free account for more." if user["is_guest"] else " They reset at midnight UTC."),
                       {"limit": limit, "used": used})
    d = db(request)
    history = _history(request, convo["id"])
    mid = new_id()
    d.insert("messages", {"id": mid, "conversation_id": convo["id"], "role": "user", "content": body.content.strip(),
                          "status": "complete", "created_at": now_iso()})
    if convo["title"] == "New conversation":
        words = body.content.strip().split()
        d.execute("UPDATE conversations SET title = ? WHERE id = ?", (" ".join(words[:7])[:80] + ("…" if len(words) > 7 else ""), convo["id"]))
    return await _stream(request, user, convo, body.content.strip(), mid, history)


@endpoint
async def regenerate(request: Request) -> Response:
    user = require_user(request)
    msg, convo = _owned_message(request, user, request.path_params["id"])
    if msg["role"] != "assistant" or not msg["reply_to"]:
        raise ApiError(422, "invalid_target", "Only assistant replies can be regenerated.")
    if msg["status"] == "streaming":
        raise ApiError(409, "in_progress", "This reply is still being written.")
    rate_limit(request, "chat", 12, 60, key=user["id"])
    d = db(request)
    user_msg = d.one("SELECT * FROM messages WHERE id = ?", (msg["reply_to"],))
    if not user_msg:
        raise ApiError(404, "not_found", "Original question not found.")
    d.execute("UPDATE messages SET status = 'superseded' WHERE id = ?", (msg["id"],))
    history = _history(request, convo["id"], before_id=user_msg["id"])
    return await _stream(request, user, convo, user_msg["content"], user_msg["id"], history)


@endpoint
async def cancel(request: Request) -> Response:
    user = require_user(request)
    msg, _ = _owned_message(request, user, request.path_params["id"])
    ev = GENERATIONS.get(msg["id"])
    if ev:
        ev.set()
    return JSONResponse({"cancelled": bool(ev)})


@endpoint
async def feedback(request: Request) -> Response:
    user = require_user(request)
    msg, _ = _owned_message(request, user, request.path_params["id"])
    if msg["role"] != "assistant":
        raise ApiError(422, "invalid_target", "Feedback applies to assistant replies.")
    body = await parse(request, FeedbackIn)
    d = db(request)
    d.execute("DELETE FROM message_feedback WHERE message_id = ? AND user_id = ?", (msg["id"], user["id"]))
    d.insert("message_feedback", {"id": new_id(), "message_id": msg["id"], "user_id": user["id"], "rating": body.rating,
                                  "comment": body.comment, "created_at": now_iso()})
    return JSONResponse({"ok": True})


SUGGESTIONS = {
    "western": ["What does my Sun, Moon and rising combination say about me?", "What are today's transits highlighting for me?",
                "How might my chart describe my approach to work?", "What does my Venus placement say about relationships?",
                "Which aspects in my chart are the tightest?"],
    "vedic": ["Explain my Lagna and Moon sign", "Which dasha am I in and what themes does it bring?",
              "What does my janma nakshatra describe?", "What is today's panchang for me?",
              "How is my 10th house read for career?"],
    "none": ["How do birth charts work?", "What is the difference between Western and Vedic astrology?",
             "What is a nakshatra?", "How are transits interpreted?"],
}


@endpoint
async def ai_info(request: Request) -> Response:
    user = require_user(request)
    cfg = load_ai_config(request)
    entry = select_models(cfg, user["id"])[0]
    caps = build_provider(entry).get_capabilities()
    limit, used = _quota(request, user, cfg)
    has_profile = db(request).one("SELECT id FROM birth_profiles WHERE user_id = ? LIMIT 1", (user["id"],))
    prefs = db(request).one("SELECT tradition FROM user_preferences WHERE user_id = ?", (user["id"],)) or {}
    return JSONResponse({"provider": caps.provider, "model": caps.model, "is_mock": caps.is_mock,
                         "streaming": caps.streaming, "tool_calling": caps.tool_calling, "languages": caps.languages,
                         "personalities": list(PERSONALITIES), "quota": {"limit": limit, "used": used},
                         "suggestions": SUGGESTIONS[prefs.get("tradition", "western") if has_profile else "none"],
                         "suggestions_by_tradition": SUGGESTIONS})


routes = [
    Route("/api/conversations", list_conversations, methods=["GET"]),
    Route("/api/conversations", create_conversation, methods=["POST"]),
    Route("/api/conversations/{id}", conversation_detail, methods=["GET", "PATCH", "DELETE"]),
    Route("/api/conversations/{id}/messages", send_message, methods=["POST"]),
    Route("/api/messages/{id}/regenerate", regenerate, methods=["POST"]),
    Route("/api/messages/{id}/cancel", cancel, methods=["POST"]),
    Route("/api/messages/{id}/feedback", feedback, methods=["POST"]),
    Route("/api/ai/info", ai_info),
]

