# Role Permission Matrix (EN)

## Canonical Roles
| Role | Scope | Purpose |
|---|---|---|
| `system_admin` | system | Full platform administration and IAM governance |
| `company_admin` | company | Tenant administration inside owned company |
| `project_admin` | project | Project-level operations and membership management |
| `department_lead` | department | Department-scoped operations where enabled |
| `auditor_viewer` | company/project | Read-only access for governance and audit |
| `service_orchestrator` | internal | Service-to-service caller for ai_config internal APIs |

## Permission Families By Role
| Role | Key Permission Families |
|---|---|
| `system_admin` | `users.*`, `companies.*`, `projects.*`, `documents.*`, status-read permissions |
| `company_admin` | `companies.membership.manage`, `companies.certification.manage`, `projects.manage`, `projects.membership.manage`, `documents.*`, `ingestion.*` (company scope only) |
| `project_admin` | `projects.membership.manage`, `projects.access.manage`, selected `documents.*` + ingestion read/manage in project context |
| `department_lead` | department-scoped permission set assigned through `RoleAssignment(scope=department)` |
| `auditor_viewer` | read/status permissions only (`*.view`, `*.read`) |
| `service_orchestrator` | bearer-token internal endpoints only (no user RBAC) |

## Final Endpoint Policy Table (Core APIs)
| Endpoint Group | Methods | Required Permission | Scope Context | Allowed Roles |
|---|---|---|---|---|
| `/api/v1/schema/` | GET | authenticated | system | authenticated internal users |
| `/api/v1/docs/` | GET | authenticated | system | authenticated internal users |
| `/api/v1/users/auth/login` | POST | public login | none | public |
| `/api/v1/users/auth/refresh` | POST | refresh token valid | none | authenticated token holder |
| `/api/v1/users/auth/me` | GET | authenticated | self | all authenticated users |
| `/api/v1/users/auth/logout` | POST | authenticated | self | all authenticated users |
| `/api/v1/users/auth/logout-all` | POST | authenticated + token rotation | self | all authenticated users |
| `/api/v1/departments/departments/*` | CRUD | `users.department.manage` | system | `system_admin` |
| `/api/v1/users/users/*` | CRUD | `users.manage` | company-scoped queryset for non-superuser | `system_admin` |
| `/api/v1/users/roles/*` | CRUD | `users.role.manage` | global | `system_admin` |
| `/api/v1/users/user-project-roles/*` | CRUD | `users.project_role.manage` | project | `system_admin` |
| `/api/v1/users/permissions/*` | CRUD | `users.permission.manage` | global | `system_admin` |
| `/api/v1/users/role-permissions/*` | CRUD | `users.permission.manage` | global | `system_admin` |
| `/api/v1/users/role-assignments/*` | CRUD | `users.role.assign` | system/company/project/department validated | `system_admin`, delegated IAM admin |
| `/api/v1/users/direct-permission-grants/*` | CRUD | `users.permission.grant` | system/company/project/department validated | `system_admin`, delegated IAM admin |
| `/api/v1/companies/companies/*` | CRUD | `companies.manage` | company-scoped queryset for non-superuser | `system_admin`, `company_admin` (tenant) |
| `/api/v1/companies/company-memberships/*` | CRUD | `companies.membership.manage` | company | `company_admin` |
| `/api/v1/companies/certification-types/*` | CRUD | `companies.certification.manage` | global create restricted to superuser | `system_admin`, delegated compliance admin |
| `/api/v1/companies/company-certifications/*` | CRUD | `companies.certification.manage` | company | `company_admin`, compliance admin |
| `/api/v1/documents/*` | API group root (router) | inherited by child routes below | n/a | n/a |
| `/api/v1/projects/projects/*` | CRUD + activate/suspend/archive | `projects.manage` | company | `company_admin`, `project_admin` |
| `/api/v1/projects/project-memberships/*` | CRUD | `projects.membership.manage` | project->company | `project_admin`, `company_admin` |
| `/api/v1/projects/project-company-access/*` | CRUD | `projects.access.manage` | project->company | `project_admin`, `company_admin` |
| `/api/v1/documents/categories/*` | CRUD | `documents.category.manage` | system taxonomy (create restricted to superuser) | `system_admin`, delegated content admin |
| `/api/v1/documents/tags/*` | CRUD | `documents.tag.manage` | system taxonomy (create restricted to superuser) | `system_admin`, delegated content admin |
| `/api/v1/documents/documents/*` | CRUD | `documents.manage` | company/project (tenant-scoped queryset) | content-admin roles |
| `/api/v1/documents/document-versions/*` | CRUD | `documents.version.manage` | company/project (tenant-scoped queryset) | content-admin roles |
| `/api/v1/documents/document-chunks/*` | CRUD | `documents.chunk.manage` | company/project (tenant-scoped queryset) | content-admin roles |
| `/api/v1/ingestion/*` groups | mixed | `ingestion.*` per endpoint | company/project | ingestion-admin/operator roles |
| `/api/v1/ingestion/status/` | GET | `ingestion.status.read` | platform (global health; not tenant-differentiated) | roles granted the permission |
| `/api/v1/audit/status/` | GET | `audit.status.read` | platform (global health; not tenant-differentiated) | audit/admin roles |
| `/api/v1/ai-config/orchestrator-bundle/*` | GET | internal bearer token | company id param | `service_orchestrator` |
| `/api/v1/ai-config/telemetry*` | POST | internal bearer token | service payload | `service_orchestrator` |
| `/api/v1/ai-config/token-version/*` | GET | internal bearer token | user id param | `service_orchestrator` |

## Deny-Default Rules
- `HasCodePermission` now denies access when `permission_code` is missing.
- Any endpoint protected by `HasCodePermission` must define an explicit `permission_code`.
- Internal API endpoints are denied unless valid internal bearer token is provided.

## Governance Notes
- `ingestion/status` and `audit/status` are intentionally **platform-global**: RBAC gates who may call them, but responses are not filtered by `company_id` or project. Add query parameters or per-tenant payloads only when real tenant-scoped health logic exists.
- Keep role assignment scope and FK context aligned (validated in models/serializers).
- Keep permission catalog complete via migration seeds + `check_permission_catalog`.
- Avoid granting system-level permissions to tenant admins unless formally approved.

