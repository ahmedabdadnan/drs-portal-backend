# Permissions & RBAC (EN)

## Core RBAC Entities
- `Permission(code, module, scope, is_active, description)`
- `Role`
- `RolePermission(role, permission)`
- `RoleAssignment(user, role, scope, company/project/department, is_active)`
- `DirectPermissionGrant(user, permission, scope, is_grant, company/project/department)`

## Scope Rules (Enforced)
- `system`: no company/project/department FK allowed.
- `company`: company FK required; project/department forbidden.
- `project`: project FK required; company/department forbidden.
- `department`: department FK required; company/project forbidden.

Model-level validation is enforced in:
- `RoleAssignment.clean()`
- `DirectPermissionGrant.clean()`

Serializer-level validation calls `full_clean()` to reject invalid payloads early.

## Canonical Role Taxonomy
- Platform/System Admin (system scope)
- Company Admin (company scope)
- Project Admin (project scope)
- Department Lead (department scope where applicable)
- Auditor/Viewer variants (read-focused permissions)

## Permission Catalog Governance
- Naming convention: `<domain>.<resource>.<action>`.
- Seed strategy:
  - `users.0005_seed_ai_config_permissions`
  - `users.0006_seed_core_permissions`
- Integrity command:
  - `python manage.py check_permission_catalog`
  - Fails on permission codes referenced by APIs but missing in catalog.

## Role -> Permission Matrix (Baseline)
- System Admin:
  - `users.*`, `companies.*`, `projects.*`, `documents.*`, status-read permissions.
- Company Admin:
  - company-level operations within owned tenant context.
- Project Admin:
  - `projects.membership.manage`, `projects.access.manage` in project scope.

## Enforcement Path
1. API view uses `HasCodePermission`.
2. Permission code checked in `PermissionService`.
3. Context-based matching:
   - direct deny first
   - role allows with scope constraints
   - membership-state checks for company/project
   - direct allow fallback

## Endpoint Access Matrix (Core)
| Endpoint Group | Required Permission(s) | Intended Roles |
|---|---|---|
| `/api/v1/users/users/*` | `users.manage` | System Admin |
| `/api/v1/users/roles/*` | `users.role.manage` | System Admin |
| `/api/v1/users/permissions/*`, `/role-permissions/*` | `users.permission.manage` | System Admin |
| `/api/v1/users/role-assignments/*` | `users.role.assign` | System Admin, delegated IAM Admin |
| `/api/v1/users/direct-permission-grants/*` | `users.permission.grant` | System Admin, delegated IAM Admin |
| `/api/v1/companies/companies/*` | `companies.manage` | System Admin, Company Admin (tenant-scoped) |
| `/api/v1/companies/company-memberships/*` | `companies.membership.manage` | Company Admin |
| `/api/v1/projects/projects/*` | `projects.manage` | Company Admin, Project Admin (tenant-scoped) |

## Hardening Notes
- View-level permission code is not enough by itself for multi-tenant safety.
- Tenant-scoped querysets and object-level checks are required for non-superusers.
- Sensitive endpoints (`role-assignments`, `direct-permission-grants`) must remain tightly permissioned and audited.

