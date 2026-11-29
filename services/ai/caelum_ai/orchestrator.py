"""AI orchestration: safety -> retrieval -> prompt -> model -> tools -> stream.

    User Interface -> Conversation API -> AI Orchestration Service
      -> Context and Tool Management -> Model Provider Interface -> model

The orchestrator is the only component that talks to providers. The frontend
never does.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from . import safety as safety_mod
from .context import compact_chart
from .prompt_store import render_system_prompt
from .registry import AIConfig, build_provider, select_models
from .retrieval import KnowledgeRetriever, NullRetriever
from .tools import MAX_TOOL_RESULT_CHARS, TOOL_SPECS, ToolExecutor
from .types import AstrologyChatRequest, ChatMessage

MAX_TOOL_ROUNDS = 3


@dataclass
class TurnInput:
    user_key: str
    user_message: str
    history: list[ChatMessage]
    language: str = "en"
    personality: str = "reflective"
    tradition: str = "western"
    chart: dict | None = None
    profile: dict | None = None
    tools: ToolExecutor | None = None
    user_name: str = ""


@dataclass
class TurnResult:
    text: str = ""
    provider: str = ""
    model: str = ""
    is_mock: bool = False
    prompt_version: str = ""
    usage: dict[str, int] = field(default_factory=dict)
    tools_used: list[str] = field(default_factory=list)
    safety_category: str | None = None
    error: str | None = None


def _trim_history(history: list[ChatMessage], budget_chars: int) -> list[ChatMessage]:
    out: list[ChatMessage] = []
    used = 0
    for m in reversed(history):
        used += len(m.content) + 20
        if used > budget_chars:
            break
        out.append(m)
    return list(reversed(out))


class Orchestrator:
    def __init__(self, config: AIConfig, retriever: KnowledgeRetriever | None = None, transport: Any = None) -> None:
        self.config = config
        self.retriever = retriever or NullRetriever()
        self._transport = transport

    async def run(self, turn: TurnInput, result: TurnResult) -> AsyncIterator[dict[str, Any]]:
        cfg = self.config
        result.prompt_version = cfg.prompt_version
        assessment = safety_mod.assess(turn.user_message)
        result.safety_category = assessment.category

        compact = compact_chart(turn.chart)
        knowledge = ""
        if cfg.retrieval_enabled:
            passages = self.retriever.retrieve(turn.user_message, turn.tradition, turn.language)
            if passages:
                knowledge = "\n## Reference passages (cite by source when used)\n" + "\n\n".join(
                    f"[{p.source}] {p.text}" for p in passages)

        system = render_system_prompt(cfg.prompt_version, personality=turn.personality, language=turn.language,
                                      tradition=turn.tradition, today=datetime.now(timezone.utc).date().isoformat(),
                                      user_name=turn.user_name, knowledge=knowledge)
        if assessment.system_addendum:
            system += f"\n\n## Safety note for this turn\n{assessment.system_addendum}"
        if compact:
            system += "\n\n<chart_data>\n" + json.dumps(compact, separators=(",", ":")) + "\n</chart_data>"
        else:
            system += "\n\n<chart_data>none: the user has no birth profile selected</chart_data>"

        budget = max(2000, cfg.settings.context_window * 4 - len(system) - cfg.settings.max_output_tokens * 4)
        messages = [ChatMessage("system", system), *_trim_history(turn.history, budget),
                    ChatMessage("user", turn.user_message)]

        context = {"chart": compact, "profile": turn.profile, "safety": assessment.to_context()}

        if assessment.category == "crisis":
            result.provider, result.model = "safety-policy", "none"
            for part in assessment.response.split(" "):
                result.text += part + " "
                yield {"type": "delta", "text": part + " "}
            result.text = result.text.rstrip()
            return

        chain = select_models(cfg, turn.user_key)
        last_error = None
        for entry in chain:
            provider = build_provider(entry, self._transport)
            caps = provider.get_capabilities()
            result.provider, result.model, result.is_mock = caps.provider, caps.model, caps.is_mock
            yield {"type": "meta", "provider": caps.provider, "model": caps.model, "is_mock": caps.is_mock,
                   "prompt_version": cfg.prompt_version}
            convo = list(messages)
            emitted_text = False
            try:
                for _round in range(MAX_TOOL_ROUNDS + 1):
                    tools = TOOL_SPECS if (turn.tools and caps.tool_calling and _round < MAX_TOOL_ROUNDS) else []
                    req = AstrologyChatRequest(messages=convo, tools=tools, settings=cfg.settings,
                                               language=turn.language, context=context)
                    calls = []
                    round_text = ""
                    async for chunk in provider.generate_response(req):
                        if chunk.type == "text":
                            emitted_text = True
                            round_text += chunk.text
                            result.text += chunk.text
                            yield {"type": "delta", "text": chunk.text}
                        elif chunk.type == "tool_call" and chunk.tool_call:
                            calls.append(chunk.tool_call)
                        elif chunk.type == "usage" and chunk.usage:
                            for k, v in chunk.usage.items():
                                result.usage[k] = result.usage.get(k, 0) + v
                        elif chunk.type == "error":
                            raise RuntimeError(chunk.error or "provider error")
                    if not calls:
                        break
                    convo.append(ChatMessage("assistant", round_text, tool_calls=calls))
                    for call in calls:
                        yield {"type": "tool", "name": call.name}
                        result.tools_used.append(call.name)
                        try:
                            output = await turn.tools.execute(call.name, call.arguments) if turn.tools else {"error": "tools unavailable"}
                        except Exception as exc:  # noqa: BLE001 - tool errors are returned to the model
                            output = {"error": str(exc)[:300]}
                        payload = json.dumps(output, default=str)[:MAX_TOOL_RESULT_CHARS]
                        convo.append(ChatMessage("tool", payload, tool_call_id=call.id, name=call.name))
                return
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                if emitted_text:
                    result.error = last_error
                    yield {"type": "error", "message": "The response was interrupted."}
                    return
                continue
        result.error = last_error or "no provider available"
        yield {"type": "error", "message": "The astrologer is unavailable right now. Please try again shortly."}
