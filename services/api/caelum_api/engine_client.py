"""Client for the calculation engine, in-process or over HTTP (independent deployment)."""
from __future__ import annotations

from typing import Any

import anyio

from caelum_engine.api import compute
from caelum_engine.timeplace import geocoder

from .config import settings


class EngineError(Exception):
    pass


class EngineClient:
    def __init__(self, mode: str, url: str) -> None:
        self.mode = mode
        self.url = url.rstrip("/")

    async def call(self, op: str, payload: dict[str, Any]) -> Any:
        if self.mode == "http":
            import httpx2 as httpx

            async with httpx.AsyncClient(timeout=20) as client:
                r = await client.post(f"{self.url}/v1/{op}", json=payload)
                if r.status_code != 200:
                    raise EngineError(r.json().get("detail", "engine error"))
                return r.json()
        try:
            return await anyio.to_thread.run_sync(compute, op, payload)
        except (ValueError, KeyError) as exc:
            raise EngineError(str(exc)) from exc
        except Exception as exc:  # pydantic ValidationError etc.
            raise EngineError(str(exc).splitlines()[0]) from exc

    def geocode(self, q: str) -> list[dict]:
        return [p.__dict__ | {"label": p.label} for p in geocoder().search(q)]


engine = EngineClient(settings.engine_mode, settings.engine_url)


def birth_payload(profile: dict) -> dict:
    return {"date": profile["birth_date"], "time": profile["birth_time"], "latitude": profile["latitude"],
            "longitude": profile["longitude"], "timezone": profile["timezone"],
            "time_accuracy": profile["time_accuracy"], "uncertainty_minutes": profile["uncertainty_minutes"],
            "place_label": profile["place_label"]}
