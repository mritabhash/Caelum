# API reference

All endpoints are JSON under `/api`. Auth uses the `caelum_session` httpOnly cookie. State-changing requests must send `Content-Type: application/json` and come from the app's own origin. Errors look like `{"error": {"code", "message", "details?"}}`.

## Auth
| Method | Path | Body / notes |
|---|---|---|
| POST | `/auth/guest` | Starts a guest session |
| POST | `/auth/register` | `{email, password(≥10), display_name, age_confirmed}`. Upgrades a guest in place |
| POST | `/auth/login` | `{email, password}` (rate-limited 10/min/IP) |
| POST | `/auth/logout` | |
| GET | `/auth/me` | `{user | null}` with preferences |
| GET | `/auth/providers` | Which sign-in methods are configured |
| GET | `/auth/oauth/{google|apple}/start` | Redirect (only if configured) |
| GET/POST | `/auth/oauth/{provider}/callback` | |
| POST | `/auth/phone/request`, `/auth/phone/verify` | `{phone:"+E164"}`, `{phone, code}` |
| PATCH | `/me/preferences` | `{language, tradition, personality, house_system, ayanamsa, interests}` |

## Profiles & astrology
| Method | Path | Notes |
|---|---|---|
| GET/POST | `/profiles` | Body: `BirthProfileInput` (see `packages/shared/src/types.ts`) |
| GET/PUT/DELETE | `/profiles/{id}` | Owner only (other users get 404) |
| GET | `/profiles/{id}/chart?system=western|vedic&house_system=&ayanamsa=` | Full engine chart |
| GET | `/profiles/{id}/insight?system=` | Daily insight |
| GET | `/profiles/{id}/transits?system=&moment=ISO` | |
| POST | `/compatibility` | `{profile_a, profile_b, system}` |
| GET | `/sky?system=` · `/events?system=&days=` | Public sky data |
| GET | `/geo/search?q=` · `/geo/timezones` | |

## Conversations
| Method | Path | Notes |
|---|---|---|
| GET/POST | `/conversations` | `{profile_id?, tradition?, personality?, language?}` |
| GET/PATCH/DELETE | `/conversations/{id}` | GET returns messages |
| POST | `/conversations/{id}/messages` | `{content}` → **SSE** events: `start`, `meta`, `tool`, `delta`, `error`, `done` |
| POST | `/messages/{id}/regenerate` | SSE; the old reply is marked `superseded` |
| POST | `/messages/{id}/cancel` | Stops generation; the reply is saved as `cancelled` |
| POST | `/messages/{id}/feedback` | `{rating: 1|-1, comment?}` |
| GET | `/ai/info` | Provider, `is_mock`, quota, suggestions |

## Account & admin
| Method | Path | Notes |
|---|---|---|
| GET/PUT | `/account/consents` | `{training_data?, marketing?}` |
| GET | `/account/export` | JSON download of all personal data |
| DELETE | `/account` | Permanent; cascades |
| GET/PUT | `/admin/ai-config` | Admin only; audit-logged |
| GET | `/admin/audit-log`, `/admin/stats` | Admin only |

## Engine service (independent)
`POST /v1/{chart|transits|insight|sky|panchang|events|compatibility}`, `GET /v1/geocode?q=`, `GET /health`. Payloads match `services/engine/caelum_engine/api.py`.
