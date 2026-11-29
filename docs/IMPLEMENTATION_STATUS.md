# Implementation status

Scope of this build: **Phase 1 (functional foundation)** from the spec, using the global direction (Western + Vedic, English first, i18n ready). The other phases are not started, and nothing in the UI pretends otherwise: there are no dead buttons, fake astrologers or simulated payments.

Legend: ✅ working and tested · 🟡 working with stated limits · 🔌 implemented, needs credentials or infrastructure to run · ⬜ not started

## Phase 1: functional foundation

| Feature | Status | Notes |
|---|---|---|
| Monorepo & dev environment | ✅ | `scripts/dev.sh` runs the full stack on :8080 |
| Database schema & migrations | 🟡 | Portable SQL, migration runner. Runs on SQLite; PostgreSQL adapter not written (no driver available in the build sandbox) |
| Email auth, sessions, logout | ✅ | scrypt hashes, hashed session tokens, httpOnly SameSite cookies |
| Guest mode → upgrade keeps data | ✅ | Tested |
| Google / Apple sign-in | 🔌 | OIDC + PKCE code written; buttons appear only when env credentials exist. Untested without real credentials |
| Phone OTP | 🔌 | `PHONE_OTP_PROVIDER=console` works in dev (code printed to log). SMS provider adapter not written |
| Configurable minimum age | ✅ | `MIN_AGE`, confirmed at sign-up |
| Onboarding (4 steps) | ✅ | Name, date/time with accuracy (exact / approximate ± min / unknown), place, tradition / language / interests |
| Geographic lookup | 🟡 | Offline gazetteer of ~150 world cities plus manual lat/lon/timezone entry. Plug in Nominatim/Google via `GeocodingProvider` |
| Historical timezone resolution | ✅ | IANA tz via zoneinfo; DST gaps and overlaps flagged; pre-1970 caution note |
| Multiple birth profiles | ✅ | Self, partner, family and friends; primary profile; max 25 |
| Calculation engine: Western | ✅ | Tropical, Placidus / Whole Sign / Equal, aspects with applying/separating, nodes, retrogrades, element balance, transits, synastry, composite |
| Calculation engine: Vedic | ✅ | Sidereal (Lahiri default; Raman, KP, Fagan-Bradley), Lagna, rashi, nakshatra + pada, Navamsa D9, Vimshottari maha + antar dasha, Panchang (tithi, yoga, karana, vara, sunrise/sunset), Rahu/Ketu mean or true, dignities, Manglik, Ashtakoota, Sade Sati |
| North & South Indian kundli | ✅ | D1 and D9 |
| Engine validation | ✅ | 29 tests: Meeus reference examples, 2020 great conjunction, 2024 equinox, Makar Sankranti 2024, April 2024 full moon timing, Mercury retrograde 2024, Lahiri epoch, India 1943 war time |
| Unknown / approximate birth time | ✅ | Lists unavailable factors; warns when Moon sign/nakshatra or rising sign is ambiguous |
| Ephemeris accuracy | 🟡 | Built-in analytic ephemeris: Moon ~10″, inner planets <1′, Jupiter/Saturn up to ~10′, best 1800–2050. Swiss Ephemeris adapter written but not tested (needs `pyswisseph` and an AGPL/commercial licence decision) |
| Personalised home | ✅ | Daily insight from real transits, sky now, upcoming lunations/ingresses/stations, links |
| AI chatbot (minimal, functional) | ✅ | SSE streaming, threads, persistence, suggestions, chart context, Markdown, stop, regenerate, delete, feedback, personalities, per-thread tradition/profile |
| Model provider abstraction | ✅ | Mock + one OpenAI-compatible provider with presets (openai, openrouter, ollama, vllm, sglang, hf_endpoint, qwen, local). Streaming and tool-call parsing tested against a fake server |
| Tool calling | ✅ | get_transits, get_panchang, get_upcoming_events, get_compatibility, list_profiles, all user-scoped |
| Mock clearly labelled | ✅ | "Development model" badge on the thread and each reply |
| Admin AI switching without redeploy | ✅ (API) | `PUT /api/admin/ai-config`: weighted rollout, fallback chain, prompt version, generation settings; audit-logged. **No admin UI yet** |
| Safety policy | ✅ | Crisis → support resources and no model call; no predictions of death or illness; medical/legal/financial framing |
| Usage limits | ✅ | Daily free-message quota (guest 5, registered configurable) |
| Privacy | ✅ | Training consent (off by default, append-only log), JSON export, full deletion, retention purge |
| Security | ✅ | RBAC (user/astrologer/support/admin), CSRF origin check, rate limits, CSP and security headers, input validation, no body logging |
| i18n | 🟡 | All UI strings in `en.json`. Hindi and Bengali cover core UI (~95 of 257 keys) and need native review. RTL switching built in. The AI prompt honours language. **Daily insight text and engine notes are English-only** |
| Responsive web + accessibility | 🟡 | Tested at 1366 px and 390 px. Labels, focus styles, reduced motion, skip link, ARIA on combobox/radios/dialogs. No formal WCAG 2.2 audit yet |
| E2E tests | ✅ | Playwright journey on desktop and mobile (onboarding → home → both charts → chat + stop → add partner → compatibility → settings) |
| Strict TypeScript | 🟡 | `strict` passes, but against a local React type shim because `@types/react` couldn't be installed here. Replace the shim with `@types/react` |
| Next.js | ⬜ deviation | The sandbox couldn't install Next.js, so the web app is a React SPA bundled by esbuild. Components and the shared client port to Next.js unchanged |
| Expo mobile app | ⬜ | Not started. `packages/shared` (types + API client) is ready for it |
| RAG ingestion | 🟡 | Chunking, metadata (licence, edition, author, language, tradition), tradition-filtered BM25 retriever and DB tables. No pgvector, no admin upload UI, knowledge base empty |
| Redis | ⬜ | Rate limiter is in-memory behind a swappable interface |

## Later phases (not started)

Phase 2 marketplace, Phase 3 wallet/ledger/payments/subscriptions, Phase 4 voice/tarot/reports/notifications, Phase 5 training-data admin, model evaluation and Qwen deployment. The DB and AI interfaces were designed for them; see `QWEN_INTEGRATION.md`.

## Not verified in this environment

- Docker images (no registry access while building)
- Real OAuth, SMS or LLM endpoints (no credentials or network)
- PostgreSQL
- The reference repositories (`ayush-that/tara-app`, `Coder-CHY/Astrotalk`) and the Astrotalk app. GitHub rate-limited the fetch, so nothing was copied or adapted from them. Their licences should be reviewed before any reuse.
