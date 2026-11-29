# Caelum

A global astrology platform: calculated Western and Vedic charts, daily insights from real transits, and an AI astrologer that answers from engine-computed chart data and never invents positions. This is **Phase 1**. See [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) for exactly what works.

## Run it (no API keys needed)

Requirements: Python 3.11+, Node 20+.

```bash
pip install -r requirements.txt
(cd apps/web && npm install && node build.mjs)
cp .env.example .env            # optional
./scripts/dev.sh                # http://localhost:8080
```

The AI astrologer starts on the **mock provider**. It builds real answers from your chart, but they're templated and labelled "Development model". To use a real model:

```bash
AI_PROVIDER=openai AI_API_KEY=sk-... ./scripts/dev.sh          # any OpenAI-compatible host
AI_PROVIDER=ollama AI_MODEL=qwen2.5:7b-instruct ./scripts/dev.sh
```

Create an admin (for live AI switching and the audit log):

```bash
PYTHONPATH=services/engine:services/ai:services/api python3 -m caelum_api.manage create-admin you@example.com 'a-long-password'
```

## Test

```bash
./scripts/test.sh                                   # 53 Python tests + typecheck + build
./scripts/dev.sh & node tests/e2e/flow.mjs          # Playwright: desktop + mobile journeys
```

## Layout

```
apps/web            React + strict TypeScript SPA (esbuild)
apps/mobile         Expo app (not started)
packages/shared     API client, types, AI provider contract (web + mobile)
packages/i18n       Locale JSON (en complete; hi, bn partial)
services/engine     Deterministic astronomy/astrology; in-process or standalone HTTP
services/ai         Orchestrator, providers, safety, prompts, tools, retrieval
services/api        Starlette API: auth, profiles, chat (SSE), privacy, admin
db/migrations       Portable SQL schema
docs/               Architecture, API, status, Qwen guide, art slots
```

## Docs
- [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Implementation status](docs/IMPLEMENTATION_STATUS.md)
- [Qwen integration](docs/QWEN_INTEGRATION.md) · [Art slots](docs/ART_SLOTS.md)

## External dependencies and licences
- Crimson Text font: SIL OFL (bundled, licence in `apps/web/public/fonts`).
- Built-in ephemeris: own implementation of published algorithms (Meeus; JPL approximate elements). Swiss Ephemeris is optional and AGPL/commercial.
- Needs credentials: Google/Apple sign-in, SMS OTP, hosted LLMs. Needs infrastructure: PostgreSQL adapter, Redis, GPU inference for Qwen.
- Astrology is presented as an interpretive tradition throughout; the AI refuses predictions of death, illness or guaranteed outcomes.
