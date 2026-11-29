"""OpenAI-compatible chat completions provider.

One implementation covers every server that speaks the OpenAI
`/v1/chat/completions` streaming protocol: hosted APIs, vLLM, SGLang,
Ollama, Hugging Face TGI/Inference Endpoints, LM Studio and a future
fine-tuned Qwen deployment. Presets only change defaults.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

try:
    import httpx2 as httpx  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    import httpx  # type: ignore[no-redef]

from ..types import AstrologyChatChunk, AstrologyChatRequest, ChatMessage, ModelCapabilities, ToolCall


@dataclass
class OpenAICompatibleConfig:
    provider_id: str
    base_url: str
    model: str
    api_key: str | None = None
    supports_tools: bool = True
    max_context_tokens: int = 32768
    languages: list[str] = field(default_factory=lambda: ["en", "hi", "bn", "es", "fr", "de", "pt", "zh", "ja", "ko", "ar", "id"])
    extra_headers: dict[str, str] = field(default_factory=dict)
    extra_body: dict[str, Any] = field(default_factory=dict)


def _wire_message(m: ChatMessage) -> dict[str, Any]:
    out: dict[str, Any] = {"role": m.role, "content": m.content}
    if m.tool_calls:
        out["tool_calls"] = [{"id": tc.id, "type": "function",
                              "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)}} for tc in m.tool_calls]
        if not m.content:
            out["content"] = None
    if m.role == "tool":
        out["tool_call_id"] = m.tool_call_id
    return out


class OpenAICompatibleProvider:
    def __init__(self, config: OpenAICompatibleConfig, transport: Any = None) -> None:
        self.config = config
        self._transport = transport  # injectable for tests

    def get_capabilities(self) -> ModelCapabilities:
        c = self.config
        return ModelCapabilities(provider=c.provider_id, model=c.model, streaming=True, tool_calling=c.supports_tools,
                                 max_context_tokens=c.max_context_tokens, languages=c.languages, is_mock=False)

    def _payload(self, request: AstrologyChatRequest) -> dict[str, Any]:
        s = request.settings
        body: dict[str, Any] = {
            "model": s.model or self.config.model,
            "messages": [_wire_message(m) for m in request.messages],
            "temperature": s.temperature,
            "max_tokens": s.max_output_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if request.tools and s.tool_calling and self.config.supports_tools:
            body["tools"] = [{"type": "function", "function": {"name": t.name, "description": t.description,
                                                               "parameters": t.parameters}} for t in request.tools]
            body["tool_choice"] = "auto"
        body.update(self.config.extra_body)
        return body

    async def generate_response(self, request: AstrologyChatRequest) -> AsyncIterator[AstrologyChatChunk]:
        headers = {"Content-Type": "application/json", **self.config.extra_headers}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        url = self.config.base_url.rstrip("/") + "/chat/completions"
        pending: dict[int, dict[str, Any]] = {}
        finish = None
        kwargs: dict[str, Any] = {"timeout": request.settings.timeout_seconds}
        if self._transport is not None:
            kwargs["transport"] = self._transport
        try:
            async with httpx.AsyncClient(**kwargs) as client:
                async with client.stream("POST", url, headers=headers, json=self._payload(request)) as resp:
                    if resp.status_code >= 400:
                        body = (await resp.aread()).decode(errors="replace")[:500]
                        yield AstrologyChatChunk(type="error", error=f"provider HTTP {resp.status_code}: {body}")
                        return
                    async for line in resp.aiter_lines():
                        line = line.strip()
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            evt = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        if evt.get("usage"):
                            u = evt["usage"]
                            yield AstrologyChatChunk(type="usage", usage={"input_tokens": u.get("prompt_tokens", 0),
                                                                          "output_tokens": u.get("completion_tokens", 0)})
                        for choice in evt.get("choices") or []:
                            delta = choice.get("delta") or {}
                            if delta.get("content"):
                                yield AstrologyChatChunk(type="text", text=delta["content"])
                            for tc in delta.get("tool_calls") or []:
                                slot = pending.setdefault(tc.get("index", 0), {"id": "", "name": "", "args": ""})
                                slot["id"] = tc.get("id") or slot["id"]
                                fn = tc.get("function") or {}
                                slot["name"] = fn.get("name") or slot["name"]
                                slot["args"] += fn.get("arguments") or ""
                            if choice.get("finish_reason"):
                                finish = choice["finish_reason"]
        except httpx.TimeoutException:
            yield AstrologyChatChunk(type="error", error="provider timeout")
            return
        except httpx.HTTPError as exc:
            yield AstrologyChatChunk(type="error", error=f"provider connection error: {exc.__class__.__name__}")
            return
        for i in sorted(pending):
            slot = pending[i]
            try:
                args = json.loads(slot["args"] or "{}")
            except json.JSONDecodeError:
                args = {}
            yield AstrologyChatChunk(type="tool_call", tool_call=ToolCall(id=slot["id"] or f"call_{i}", name=slot["name"], arguments=args))
        yield AstrologyChatChunk(type="done", finish_reason="tool_calls" if pending else (finish or "stop"))


PRESETS: dict[str, dict[str, Any]] = {
    "openai": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "model": "qwen/qwen-2.5-72b-instruct"},
    "ollama": {"base_url": "http://localhost:11434/v1", "model": "qwen2.5:7b-instruct"},
    "vllm": {"base_url": "http://localhost:8000/v1", "model": "Qwen/Qwen2.5-7B-Instruct"},
    "sglang": {"base_url": "http://localhost:30000/v1", "model": "Qwen/Qwen2.5-7B-Instruct"},
    "hf_endpoint": {"base_url": "https://YOUR-ENDPOINT.endpoints.huggingface.cloud/v1", "model": "tgi"},
    "qwen": {"base_url": "http://localhost:8000/v1", "model": "caelum/qwen-astrologer"},
    "local": {"base_url": "http://localhost:1234/v1", "model": "local-model"},
}
