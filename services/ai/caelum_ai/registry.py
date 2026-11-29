"""Provider registry, model versions, controlled rollout and fallback.

AI configuration is data (stored by the API in `app_settings`, editable by
admins and audit-logged), so switching providers needs no redeploy. API keys
are never stored in configuration: entries reference an environment
variable name (`api_key_env`).
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from typing import Any

from .providers.mock import MockProvider
from .providers.openai_compat import PRESETS, OpenAICompatibleConfig, OpenAICompatibleProvider
from .types import AstrologyAIProvider, GenerationSettings

PROVIDER_KINDS = ("mock", *PRESETS.keys())


@dataclass
class ModelEntry:
    id: str
    provider: str
    model: str = ""
    base_url: str = ""
    api_key_env: str | None = None
    weight: int = 100
    supports_tools: bool = True
    max_context_tokens: int = 32768
    enabled: bool = True


@dataclass
class AIConfig:
    models: list[ModelEntry] = field(default_factory=lambda: [ModelEntry(id="mock-dev", provider="mock")])
    fallback_ids: list[str] = field(default_factory=list)
    settings: GenerationSettings = field(default_factory=GenerationSettings)
    prompt_version: str = "astrologer_v1"
    retrieval_enabled: bool = False
    free_messages_per_day: int = 20

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AIConfig":
        models = [ModelEntry(**m) for m in d.get("models", [])] or [ModelEntry(id="mock-dev", provider="mock")]
        for m in models:
            if m.provider not in PROVIDER_KINDS:
                raise ValueError(f"unknown provider kind {m.provider}")
        s = GenerationSettings(**d.get("settings", {}))
        return cls(models=models, fallback_ids=list(d.get("fallback_ids", [])), settings=s,
                   prompt_version=d.get("prompt_version", "astrologer_v1"),
                   retrieval_enabled=bool(d.get("retrieval_enabled", False)),
                   free_messages_per_day=int(d.get("free_messages_per_day", 20)))

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    @classmethod
    def from_env(cls) -> "AIConfig":
        kind = os.environ.get("AI_PROVIDER", "mock")
        if kind == "mock":
            return cls()
        preset = PRESETS.get(kind, {})
        entry = ModelEntry(id=f"{kind}-env", provider=kind, model=os.environ.get("AI_MODEL", preset.get("model", "")),
                           base_url=os.environ.get("AI_BASE_URL", preset.get("base_url", "")),
                           api_key_env="AI_API_KEY", supports_tools=os.environ.get("AI_TOOL_CALLING", "true") == "true")
        settings = GenerationSettings(
            temperature=float(os.environ.get("AI_TEMPERATURE", 0.7)),
            max_output_tokens=int(os.environ.get("AI_MAX_OUTPUT_TOKENS", 900)),
            context_window=int(os.environ.get("AI_CONTEXT_WINDOW", 16000)),
            timeout_seconds=float(os.environ.get("AI_TIMEOUT_SECONDS", 60)),
        )
        return cls(models=[entry], fallback_ids=["mock-dev"] if os.environ.get("AI_FALLBACK_TO_MOCK") == "true" else [],
                   settings=settings, prompt_version=os.environ.get("AI_PROMPT_VERSION", "astrologer_v1"))


def build_provider(entry: ModelEntry, transport: Any = None) -> AstrologyAIProvider:
    if entry.provider == "mock":
        return MockProvider()
    preset = PRESETS[entry.provider]
    key = os.environ.get(entry.api_key_env) if entry.api_key_env else None
    cfg = OpenAICompatibleConfig(provider_id=entry.provider, base_url=entry.base_url or preset["base_url"],
                                 model=entry.model or preset["model"], api_key=key, supports_tools=entry.supports_tools,
                                 max_context_tokens=entry.max_context_tokens)
    return OpenAICompatibleProvider(cfg, transport=transport)


def select_models(config: AIConfig, user_key: str) -> list[ModelEntry]:
    """Deterministic weighted rollout by user, followed by configured fallbacks."""
    active = [m for m in config.models if m.enabled and m.weight > 0]
    if not active:
        active = [ModelEntry(id="mock-dev", provider="mock")]
    total = sum(m.weight for m in active)
    bucket = int(hashlib.sha256(user_key.encode()).hexdigest(), 16) % total
    chosen = active[-1]
    acc = 0
    for m in active:
        acc += m.weight
        if bucket < acc:
            chosen = m
            break
    chain = [chosen]
    by_id = {m.id: m for m in config.models}
    for fid in config.fallback_ids:
        if fid in by_id and by_id[fid] is not chosen:
            chain.append(by_id[fid])
        elif fid == "mock-dev" and all(m.id != "mock-dev" for m in chain):
            chain.append(ModelEntry(id="mock-dev", provider="mock"))
    return chain
