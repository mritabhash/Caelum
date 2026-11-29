"""Deterministic mock provider for local development and tests.

It needs no network or API key. It exercises the same paths as a live model:
streaming, tool calls (it requests `get_transits` for time-based questions)
and grounded answers composed only from engine-computed context. Responses
are always flagged `is_mock` so the UI can label them.
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import AsyncIterator

from ..types import AstrologyChatChunk, AstrologyChatRequest, ModelCapabilities, ToolCall

SIGN = {s: s.title() for s in ("aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio",
                                 "sagittarius", "capricorn", "aquarius", "pisces")}
P = {"sun": "Sun", "moon": "Moon", "mercury": "Mercury", "venus": "Venus", "mars": "Mars", "jupiter": "Jupiter",
     "saturn": "Saturn", "uranus": "Uranus", "neptune": "Neptune", "pluto": "Pluto", "rahu": "Rahu", "ketu": "Ketu",
     "north_node": "North Node", "ascendant": "Ascendant", "midheaven": "Midheaven"}

TOPICS = {
    "career": (r"career|job|work|profession|promotion|business|vocation", (10, 6, 2)),
    "relationships": (r"love|relationship|partner|marriage|marry|spouse|dating|compatib", (7, 5, 11)),
    "finance": (r"money|financ|wealth|income|invest|savings", (2, 11, 8)),
    "growth": (r"growth|purpose|self|spiritual|meaning|develop", (1, 9, 12)),
    "chart": (r"chart|big three|rising|ascendant|placement|kundli|lagna", (1, 4, 7, 10)),
}
TIME_WORDS = r"today|tonight|this week|this month|now|current|transit|tomorrow|upcoming"


class MockProvider:
    def __init__(self, delay: float = 0.012) -> None:
        self._delay = delay

    def get_capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(provider="mock", model="caelum-mock-1", streaming=True, tool_calling=True,
                                 max_context_tokens=32000, languages=["en"], is_mock=True)

    async def generate_response(self, request: AstrologyChatRequest) -> AsyncIterator[AstrologyChatChunk]:
        last_user = next((m for m in reversed(request.messages) if m.role == "user"), None)
        question = (last_user.content if last_user else "").lower()
        tool_results = [m for m in request.messages if m.role == "tool"]
        has_fresh_tool = bool(tool_results) and request.messages[-1].role == "tool"

        wants_time = re.search(TIME_WORDS, question) is not None
        tool_names = {t.name for t in request.tools}
        if wants_time and "get_transits" in tool_names and not has_fresh_tool and request.context.get("profile"):
            yield AstrologyChatChunk(type="tool_call", tool_call=ToolCall(id="mock-call-1", name="get_transits", arguments={}))
            yield AstrologyChatChunk(type="done", finish_reason="tool_calls")
            return

        transit_data = None
        if has_fresh_tool:
            try:
                transit_data = json.loads(request.messages[-1].content)
            except json.JSONDecodeError:
                transit_data = None

        text = self._compose(question, request.context, transit_data, request.language)
        for token in re.findall(r"\S+\s*", text):
            await asyncio.sleep(self._delay)
            yield AstrologyChatChunk(type="text", text=token)
        yield AstrologyChatChunk(type="usage", usage={"input_tokens": 0, "output_tokens": len(text.split())})
        yield AstrologyChatChunk(type="done", finish_reason="stop")

    # ------------------------------------------------------------------ composition
    def _compose(self, q: str, ctx: dict, transits: dict | None, language: str) -> str:
        safety = ctx.get("safety", {})
        if safety.get("category") == "crisis":
            return safety["response"]
        chart = ctx.get("chart")
        lines: list[str] = []
        if language != "en":
            lines.append("_(The development mock replies in English only. A live model replies in your chosen language.)_\n")
        if not chart:
            lines.append("I don't have a birth profile to work from yet. Add your date, time and place of birth and I can "
                         "read your actual chart rather than speaking in generalities.")
            lines.append("\nIn the meantime, ask me how a placement works, what a nakshatra is, or how transits are read.")
            return "\n".join(lines)

        topic = next((k for k, (pat, _) in TOPICS.items() if re.search(pat, q)), "overview")
        system = chart.get("system")
        name = (ctx.get("profile") or {}).get("name") or "you"
        if safety.get("category") in ("medical", "legal", "financial_decision", "fatalistic"):
            lines.append(safety["preface"] + "\n")

        if system == "vedic":
            lines += self._vedic(topic, chart, name)
        else:
            lines += self._western(topic, chart, name)

        if transits:
            lines.append("\n**Right now**")
            moon = next((p for p in transits.get("positions", []) if p["key"] == "moon"), None)
            if moon:
                h = moon.get("natal_house") or moon.get("house_from_lagna") or moon.get("house_from_moon")
                where = f", moving through your {self._ord(h)} house" if h else ""
                lines.append(f"- The Moon is in {SIGN[moon['sign']]}{where}.")
            for a in (transits.get("aspects_to_natal") or [])[:3]:
                lines.append(f"- Transiting {P.get(a['transiting'], a['transiting'])} {a['aspect']} your natal "
                             f"{P.get(a['natal'], a['natal'])} (orb {a['orb']:.1f}°).")
            ss = transits.get("sade_sati")
            if ss and ss.get("active"):
                lines.append(f"- Saturn is in the {ss['phase']} phase of Sade Sati relative to your Moon.")

        rel = chart.get("reliability", {})
        if rel.get("unavailable"):
            lines.append("\n_Your birth time is unknown, so house-based statements are left out._")
        lines.append("\nWould you like to go deeper into one of these placements?")
        return "\n".join(lines)

    def _western(self, topic: str, c: dict, name: str) -> list[str]:
        bt = c.get("big_three", {})
        pl = {p["key"]: p for p in c.get("planets", [])}
        out = []
        rising = f", {SIGN[bt['rising']]} rising" if bt.get("rising") else ""
        out.append(f"Looking at the Western (tropical) chart for {name}: Sun in {SIGN[bt['sun']]}, Moon in {SIGN[bt['moon']]}{rising}.")
        houses = TOPICS.get(topic, ("", (1, 7, 10)))[1] if topic in TOPICS else (1, 7, 10)
        cusp = {h["house"]: h for h in c.get("houses_brief", [])}
        if cusp:
            out.append("")
            for h in houses:
                if h in cusp:
                    occ = [P[k] for k, p in pl.items() if p.get("house") == h and k in P]
                    occ_txt = f", holding {', '.join(occ)}" if occ else ""
                    out.append(f"- Your {self._ord(h)} house begins in {SIGN[cusp[h]['sign']]}{occ_txt}.")
        focus = {"career": ("saturn", "jupiter", "sun"), "relationships": ("venus", "moon", "mars"),
                 "finance": ("venus", "jupiter", "saturn"), "growth": ("sun", "moon", "jupiter")}.get(topic, ("sun", "moon", "mercury"))
        out.append("")
        for k in focus:
            p = pl.get(k)
            if p:
                retro = " (retrograde)" if p.get("retrograde") else ""
                house = f" in the {self._ord(p['house'])} house" if p.get("house") else ""
                out.append(f"- {P[k]} sits in {SIGN[p['sign']]}{house}{retro}.")
        asp = c.get("aspects", [])[:2]
        if asp:
            out.append("")
            out.append("The tightest aspects are " + "; ".join(
                f"{P.get(a['a'], a['a'])} {a['aspect']} {P.get(a['b'], a['b'])} ({a['orb']:.1f}°)" for a in asp) + ".")
        out.append("")
        out.append(self._reflection(topic))
        return out

    def _vedic(self, topic: str, c: dict, name: str) -> list[str]:
        g = {x["key"]: x for x in c.get("grahas", [])}
        out = []
        lagna = c.get("lagna")
        nak = c.get("janma_nakshatra", {})
        lag = f"{lagna['rashi']} Lagna, " if lagna else ""
        out.append(f"In the Vedic (sidereal, {c.get('ayanamsa', 'Lahiri').title()}) chart for {name}: {lag}Moon in "
                   f"{c['moon_sign']['rashi']}, janma nakshatra {nak.get('name')} pada {nak.get('pada')}.")
        cd = c.get("current_dasha")
        if cd:
            out.append(f"You are in {P[cd['mahadasha']]} mahadasha with {P[cd['antardasha']]} antardasha.")
        houses = TOPICS[topic][1] if topic in TOPICS else (1, 7, 10)
        bh = {b["house"]: b for b in c.get("bhavas") or []}
        if bh:
            out.append("")
            for h in houses:
                b = bh.get(h)
                if b:
                    occ = ", ".join(P[o] for o in b["occupants"]) or "no grahas"
                    out.append(f"- Bhava {h} is {SIGN[b['sign']]}, ruled by {P[b['lord']]}, with {occ}.")
        out.append("")
        for k in {"career": ("saturn", "sun", "mercury"), "relationships": ("venus", "jupiter", "moon"),
                  "finance": ("jupiter", "venus", "mercury")}.get(topic, ("moon", "jupiter", "saturn")):
            x = g.get(k)
            if x:
                dig = f", {x['dignity'].replace('_', ' ')}" if x.get("dignity") else ""
                out.append(f"- {P[k]} in {x['rashi']} ({x['nakshatra']}){dig}.")
        if topic == "relationships" and c.get("manglik"):
            m = c["manglik"]
            out.append(f"- Traditional Manglik check from the {m['reference']}: {'present' if m['is_manglik'] else 'not present'}.")
        out.append("")
        out.append(self._reflection(topic))
        return out

    @staticmethod
    def _reflection(topic: str) -> str:
        return {
            "career": "Read together, these placements describe how you tend to approach effort and recognition, not a fixed outcome. Which part of your work feels most alive at the moment?",
            "relationships": "These are themes in how you connect and what you need to feel met. Relationships are shaped by both people's choices.",
            "finance": "Astrology can describe your relationship with resources, but it can't forecast markets or replace a qualified financial adviser.",
            "growth": "Think of these as invitations for reflection rather than instructions.",
            "chart": "Each placement is one thread; the chart is read as a whole.",
        }.get(topic, "Treat this as a starting point for reflection. Ask about any placement to go deeper.")

    @staticmethod
    def _ord(n: int | None) -> str:
        if not n:
            return ""
        return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
