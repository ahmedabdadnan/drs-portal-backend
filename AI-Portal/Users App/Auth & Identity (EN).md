# Auth & Identity (EN)

## Module Boundaries
- Primary apps: `users`, `companies`.
- Related scope apps: `projects`, `departments`.
- Internal service auth: `ai_config/api`.

## Identity Model
- User entity: `apps.users.models.User`.
- Login mechanism: JWT via `PortalTokenObtainPairSerializer`.
- Default API auth: `VersionedJWTAuthentication` + `SessionAuthentication`.
- Global token invalidation: `token_version` claim checked against DB value.

## JWT Claims Contract
- Access + refresh claims include:
  - `token_version`
  - `roles` (active role assignments with scope/context IDs)
  - `department_id`
  - `department_name`
- Authoritative claims:
  - `token_version` for revocation/invalidation.
- Informational claims:
  - `roles`, `department_id`, `department_name` (authorization still validated against DB in `PermissionService`).

## Token Lifecycle
- Login: `/api/v1/users/auth/login/` returns access + refresh.
- Refresh: `/api/v1/users/auth/refresh/`.
- Logout: `/api/v1/users/auth/logout/` (client-side token disposal).
- Logout all: `/api/v1/users/auth/logout-all/` increments `token_version`.

## Identity Hardening Decisions
- Non-superusers cannot create users through API.
- Department mutations are superuser-only.
- User list is tenant-scoped by active company memberships for non-superusers.
- Internal orchestrator bearer auth now supports token rotation list (`ORCHESTRATOR_INTERNAL_TOKENS`) and constant-time comparison.

## Operational Runbook
### Revoke all sessions for a user
1. Call `POST /api/v1/users/auth/logout-all/` as the user, or rotate token version administratively.
2. Verify `token_version` increased in DB.
3. Validate old token rejected.

### Rotate internal service token
1. Set new value in `ORCHESTRATOR_INTERNAL_TOKENS` alongside old token.
2. Restart services.
3. Update orchestrator caller token.
4. Remove old token from env list and restart.

