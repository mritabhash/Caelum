"""Model-independent request/response types.

Python mirror of the TypeScript contract in packages/shared/src/ai.ts:

    interface AstrologyAIProvider {
      generateResponse(request: AstrologyChatRequest): AsyncIterable<AstrologyChatChunk>;
      getCapabilities(): ModelCapabilities;
    }
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Literal, Protocol, runtime_checkable

Role = Literal["system", "user", "assistant", "tool"]


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class ChatMessage:
    role: Role
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    name: str | None = None


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]


@dataclass
class GenerationSettings:
    model: str = ""
    temperature: float = 0.7
    max_output_tokens: int = 900
    context_window: int = 16000
    timeout_seconds: float = 60.0
    stream: bool = True
    tool_calling: bool = True


@dataclass
class AstrologyChatRequest:
    messages: list[ChatMessage]
    tools: list[ToolSpec] = field(default_factory=list)
    settings: GenerationSettings = field(default_factory=GenerationSettings)
    language: str = "en"
    # Structured, engine-computed context (never model-generated). Providers
    # that cannot call tools may read it directly; the mock provider does.
    context: dict[str, Any] = field(default_factory=dict)


ChunkType = Literal["text", "tool_call", "usage", "done", "error"]


@dataclass
class AstrologyChatChunk:
    type: ChunkType
    text: str = ""
    tool_call: ToolCall | None = None
    usage: dict[str, int] | None = None
    finish_reason: str | None = None
    error: str | None = None


@dataclass
class ModelCapabilities:
    provider: str
    model: str
    streaming: bool
    tool_calling: bool
    max_context_tokens: int
    languages: list[str]
    is_mock: bool = False


@runtime_checkable
class AstrologyAIProvider(Protocol):
    def generate_response(self, request: AstrologyChatRequest) -> AsyncIterator[AstrologyChatChunk]: ...

    def get_capabilities(self) -> ModelCapabilities: ...
