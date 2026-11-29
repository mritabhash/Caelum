"""Tools the model may call. They are read-only calculations scoped to the
requesting user's own profiles. The AI layer never receives database handles,
payment systems or admin APIs: the API service supplies a ToolExecutor that
enforces ownership."""
from __future__ import annotations

from typing import Any, Protocol

from .types import ToolSpec

TOOL_SPECS = [
    ToolSpec("get_transits", "Current or dated planetary transits against the user's active chart.",
             {"type": "object", "properties": {"date": {"type": "string", "description": "ISO date or datetime; default now"}}}),
    ToolSpec("get_panchang", "Vedic panchang (tithi, nakshatra, yoga, karana, vara, sunrise) for a date at the user's birthplace.",
             {"type": "object", "properties": {"date": {"type": "string"}}}),
    ToolSpec("get_upcoming_events", "Lunations, sign ingresses and retrograde stations in the next N days.",
             {"type": "object", "properties": {"days": {"type": "integer", "minimum": 1, "maximum": 90}}}),
    ToolSpec("get_compatibility", "Compatibility between the active profile and another of the user's saved profiles.",
             {"type": "object", "properties": {"other_profile_id": {"type": "string"}}, "required": ["other_profile_id"]}),
    ToolSpec("list_profiles", "List the user's saved birth profiles (names, relation and ids only).",
             {"type": "object", "properties": {}}),
]


class ToolExecutor(Protocol):
    async def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]: ...


MAX_TOOL_RESULT_CHARS = 6000
