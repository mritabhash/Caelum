# Architecture

![System architecture](architecture.svg)

## Services

| Service | Path | Deploys as | Responsibility |
|---|---|---|---|
| Web app | `apps/web` | Static files (served by the API or any CDN) | React + strict TypeScript UI. Talks only to the Conversation/REST API. |
| API | `services/api` | `uvicorn caelum_api.app:app` | Auth, sessions, profiles, conversations (SSE), privacy, admin, audit log, rate limits. |
| Calculation engine | `services/engine` | In-process **or** `uvicorn caelum_engine.service:app` (`ENGINE_MODE=http`) | Deterministic astronomy and astrology. No network, no model. |
| AI orchestration | `services/ai` | Library used by the API (can be split out behind the same interface) | Safety → retrieval → prompt → provider → tool loop → stream. |
| Shared contract | `packages/shared` | TS source imported by web (and future Expo app) | Types, API client, AI provider interface. |
| Locales | `packages/i18n/locales` | Static JSON at `/locales/*.json` | Translation files, independent of logic. |

## AI request flow

```
User Interface
      |  POST /api/conversations/{id}/messages  (SSE back)
Conversation API            services/api/caelum_api/routes_chat.py
      |
AI Orchestration Service    services/ai/caelum_ai/orchestrator.py
      |  safety.assess -> retrieval -> prompt_store -> chart context
Context and Tool Management context.py, tools.py (+ ApiToolExecutor, user-scoped)
      |
Model Provider Interface    types.AstrologyAIProvider
      |
Mock | OpenAI-compatible (OpenAI, OpenRouter, Ollama, vLLM, SGLang, HF endpoints, fine-tuned Qwen)
```

Key rules enforced in code:

- Positions are never model-generated. The orchestrator injects engine output as `<chart_data>`; time-dependent data comes from tools that call the engine.
- Tools are read-only and scoped to the requesting user's own profiles (`ApiToolExecutor`). The AI layer never receives database handles, payment systems or admin APIs.
- Crisis messages bypass the model entirely (`safety.py`).
- Each assistant message records provider, model, `is_mock`, prompt version, tools used, usage and safety category.
- Providers are chosen per user by deterministic weighted rollout, with a fallback chain (`registry.select_models`).

## Data

Schema: `db/migrations/001_init.sql`, written in portable SQL. Development uses SQLite (stdlib, zero setup). Production target is PostgreSQL. See "Known gaps" in `IMPLEMENTATION_STATUS.md`.

Birth data and conversations are treated as sensitive. They are never logged: request logs record method, path, status and duration only. Account deletion cascades to all personal rows. Phone numbers are stored only as HMAC hashes.

## Traditions are never mixed

`chart.western_chart` (tropical, chosen house system) and `chart.vedic_chart` (sidereal with a configurable ayanamsa, whole-sign bhavas) are separate code paths. Compatibility is also split: Ashtakoota for Vedic, synastry/composite for Western. Retrieval is filtered by tradition.
