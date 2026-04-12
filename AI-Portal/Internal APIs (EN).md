# Internal APIs (EN)

## Purpose
Internal orchestrator endpoints are consumed service-to-service and do not use end-user JWT.

## Authentication Mechanism
- Class: `InternalServiceTokenAuthentication`
- Header: `Authorization: Bearer <token>`
- Accepted token sources:
  - `ORCHESTRATOR_INTERNAL_TOKENS` (comma-separated active tokens)
  - `ORCHESTRATOR_INTERNAL_TOKEN` (legacy fallback)
- Token matching uses constant-time comparison.
- `ORCHESTRATOR_INTERNAL_TOKEN_MIN_LENGTH` (default `12`, set `0` to disable): rejects bearer secrets shorter than this length to reduce weak static tokens in production.
- Failed authentication attempts are logged at **WARNING** with structured fields (`reason`, `path`, `remote_addr`, optional `forwarded_for`). **Never** log the raw token or Authorization header.
- `authenticate_header` is defined so DRF returns **401 Unauthorized** (with `WWW-Authenticate: Bearer realm="orchestrator-internal"`) on failure; omitting it would make DRF respond with **403** for unauthenticated calls.

## Endpoints
| Endpoint | Method | Purpose | Intended Caller |
|---|---|---|---|
| `/api/v1/ai-config/orchestrator-bundle/<company_id>/` | GET | Fetch bundle (providers/models/config/agents) | Orchestrator service |
| `/api/v1/ai-config/telemetry/` | POST | Ingest single request telemetry | Orchestrator service |
| `/api/v1/ai-config/telemetry/batch/` | POST | Ingest batched telemetry | Orchestrator service |
| `/api/v1/ai-config/token-version/<user_id>/` | GET | Check token version for revocation sync | Orchestrator service |

## Access Policy
- Only trusted internal services with valid bearer token.
- No browser/client usage.
- Token should be rotated regularly.

## Application Rate Limiting (DRF)
- All internal `ai-config` routes use `InternalAiConfigThrottle` (scoped by caller IP; no user principal on these views).
- Configure via `INTERNAL_AI_CONFIG_THROTTLE_RATE` (default `3000/min`). Set to `0`, `off`, `none`, or empty to disable throttling for that environment.

## Hardening Checklist
- Keep separate internal token(s) from user JWT secrets.
- Rotate tokens with overlap window (`ORCHESTRATOR_INTERNAL_TOKENS`).
- Add ingress-level rate limiting (complements DRF throttling above).
- Restrict endpoint exposure to private network paths only.
- Log all authentication failures (implemented in `InternalServiceTokenAuthentication`).

