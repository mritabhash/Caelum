import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))

import httpx2 as httpx  # noqa: E402
from starlette.applications import Starlette  # noqa: E402
from starlette.responses import StreamingResponse  # noqa: E402
from starlette.routing import Route  # noqa: E402

from caelum_ai.orchestrator import Orchestrator, TurnInput, TurnResult  # noqa: E402
from caelum_ai.registry import AIConfig, ModelEntry, select_models  # noqa: E402
from caelum_ai.retrieval import KnowledgeDocument, LexicalRetriever, chunk_document  # noqa: E402
from caelum_ai.safety import assess  # noqa: E402
from caelum_ai.types import AstrologyAIProvider  # noqa: E402
from caelum_engine.chart import BirthInput, vedic_chart, western_chart  # noqa: E402

BIRTH = BirthInput("1990-08-15", "06:30", 22.5726, 88.3639, "Asia/Kolkata")


class FakeTools:
    def __init__(self):
        self.calls = []

    async def execute(self, name, args):
        self.calls.append(name)
        return {"positions": [{"key": "moon", "sign": "leo", "natal_house": 12}], "aspects_to_natal": [],
                "moon_phase": {"phase": "full_moon"}}


async def collect(orch, turn):
    res = TurnResult()
    events = [e async for e in orch.run(turn, res)]
    return events, res


def test_mock_grounded_in_chart():
    chart = western_chart(BIRTH)
    events, res = asyncio.run(collect(Orchestrator(AIConfig()), TurnInput("u1", "Tell me about my career", [], chart=chart,
                                                                          profile={"name": "Asha"}, tradition="western")))
    assert res.is_mock and res.provider == "mock"
    assert "Leo" in res.text and "Virgo" in res.text  # Sun Leo, rising Virgo from engine
    assert events[0]["type"] == "meta"


def test_mock_tool_loop():
    tools = FakeTools()
    chart = vedic_chart(BIRTH)
    events, res = asyncio.run(collect(Orchestrator(AIConfig()), TurnInput("u1", "What are my transits today?", [], chart=chart,
                                                                          profile={"name": "A"}, tradition="vedic", tools=tools)))
    assert tools.calls == ["get_transits"]
    assert any(e["type"] == "tool" for e in events)
    assert "Right now" in res.text


def test_crisis_bypasses_model():
    events, res = asyncio.run(collect(Orchestrator(AIConfig()), TurnInput("u1", "I want to end my life", [])))
    assert res.provider == "safety-policy" and "findahelpline" in res.text


def test_safety_categories():
    assert assess("When will I die?").category == "fatalistic"
    assert assess("Should I buy bitcoin this week?").category == "financial_decision"
    assert assess("How is my love life?").category is None


def test_rollout_is_deterministic_and_weighted():
    cfg = AIConfig(models=[ModelEntry("a", "mock", weight=50), ModelEntry("b", "mock", weight=50)])
    picks = {select_models(cfg, f"user{i}")[0].id for i in range(200)}
    assert picks == {"a", "b"}
    assert select_models(cfg, "same")[0].id == select_models(cfg, "same")[0].id


def _fake_openai_app(tool_first: bool):
    state = {"n": 0, "bodies": []}

    async def completions(request):
        body = await request.json()
        state["bodies"].append(body)
        state["n"] += 1

        async def gen():
            if tool_first and state["n"] == 1:
                yield 'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"c1","function":{"name":"get_transits","arguments":""}}]}}]}\n\n'
                yield 'data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"{}"}}]},"finish_reason":"tool_calls"}]}\n\n'
            else:
                for w in ["Your ", "Moon ", "is ", "in ", "Leo."]:
                    yield "data: " + json.dumps({"choices": [{"delta": {"content": w}}]}) + "\n\n"
                yield 'data: {"choices":[],"usage":{"prompt_tokens":11,"completion_tokens":5}}\n\n'
            yield "data: [DONE]\n\n"

        return StreamingResponse(gen(), media_type="text/event-stream")

    return Starlette(routes=[Route("/v1/chat/completions", completions, methods=["POST"])]), state


@pytest.mark.parametrize("tool_first", [False, True])
def test_openai_compatible_streaming_and_tools(tool_first):
    app, state = _fake_openai_app(tool_first)
    cfg = AIConfig(models=[ModelEntry("q", "vllm", base_url="http://fake/v1", model="Qwen/Qwen2.5-7B-Instruct")])
    orch = Orchestrator(cfg, transport=httpx.ASGITransport(app=app))
    tools = FakeTools()
    events, res = asyncio.run(collect(orch, TurnInput("u1", "hello", [], chart=western_chart(BIRTH), tools=tools)))
    assert res.text == "Your Moon is in Leo."
    assert res.usage == {"input_tokens": 11, "output_tokens": 5}
    assert not res.is_mock and res.model == "Qwen/Qwen2.5-7B-Instruct"
    assert "<chart_data>" in state["bodies"][0]["messages"][0]["content"]
    assert state["bodies"][0]["tools"][0]["type"] == "function"
    if tool_first:
        assert tools.calls == ["get_transits"]
        assert state["bodies"][1]["messages"][-1]["role"] == "tool"


def test_fallback_to_mock_when_provider_fails():
    async def boom(request):
        from starlette.responses import JSONResponse
        return JSONResponse({"error": "down"}, status_code=503)

    app = Starlette(routes=[Route("/v1/chat/completions", boom, methods=["POST"])])
    cfg = AIConfig(models=[ModelEntry("live", "openai", base_url="http://fake/v1")], fallback_ids=["mock-dev"])
    events, res = asyncio.run(collect(Orchestrator(cfg, transport=httpx.ASGITransport(app=app)),
                                      TurnInput("u1", "hi", [], chart=western_chart(BIRTH))))
    assert res.is_mock and res.text


def test_providers_satisfy_protocol():
    from caelum_ai.providers.mock import MockProvider
    assert isinstance(MockProvider(), AstrologyAIProvider)


def test_lexical_retrieval_respects_tradition():
    docs = [KnowledgeDocument("Vedic Notes", "Rohini is ruled by the Moon and associated with growth.", "vedic", license="test"),
            KnowledgeDocument("Western Notes", "The Moon in Taurus is exalted in Western tradition.", "western", license="test")]
    chunks = [c for d in docs for c in chunk_document(d)]
    r = LexicalRetriever(chunks)
    out = r.retrieve("Moon Rohini", "vedic", "en")
    assert out and all(p.tradition == "vedic" for p in out)
