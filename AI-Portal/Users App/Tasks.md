# Developer Task List — Users App + Permission System (What to Code)

This is a **programmer-focused checklist**: concrete coding tasks, in the order you’ll actually implement them **after**finishing DB design for the remaining apps.

Conventions used below:

- “Create” means: model + migrations + admin registration stub.
    
- “Implement” means: code + tests.
    
- “Wire” means: settings + urls + middleware/hooks.
    

---

## Track 1 — Users App Models (Identity + Org + RBAC + JWT)

### 1. Create base primitives used across Users app

1. Add/confirm BaseEntity (UUID PK + created_at/updated_at), abstract.
    
2. Add enums module (scopes/states/effects) used by multiple models.
    
3. Decide where “Domain exceptions” live (users/exceptions.py) and create base exceptions.
    

Output:

- apps/users/models/base.py (or keep in models.py initially)
    
- apps/users/enums.py
    
- apps/users/exceptions.py
    

---

### 2. Implement Custom User model (email-only)

1. Refactor current `User(AbstractUser)` to enterprise spec:
    
    - email unique + USERNAME_FIELD=email
        
    - username not used for auth (optional display only)
        
    - contact fields (phone, first_name, last_name)
        
    - security fields (must_change_password, password_changed_at, token_version)
        
    - optional defaults (primary_company, primary_department)
        
2. Implement UserManager for email-only create_user/create_superuser.
    
3. Update settings:
    
    - AUTH_USER_MODEL
        
    - AUTHENTICATION_BACKENDS (if needed)
        
    - normalize email
        
4. Add model constraints / indexes.
    

Output:

- apps/users/models/user.py
    
- apps/users/managers.py
    
- config/settings.py updates
    
- migration: users 0001 (or next)
    

---

### 3. Implement org taxonomy: Department (company-scoped)

1. Create Department model with FK(company) + unique(company, name) + optional unique(company, code).
    
2. Add indexes (company,is_active) and (company,name).
    
3. Add Domain methods:
    
    - rename
        
    - deactivate
        
    - activate
        
4. Add basic admin registration.
    

Output:

- apps/users/models/department.py
    
- apps/users/admin/department_admin.py
    
- migration
    

---

### 4. Implement profile layer

4.1 Global UserProfile

1. Create UserProfile (OneToOne user) with:
    
    - display_name, secondary_email/phone
        
    - avatar_path, signature_text
        
    - preferences (schema-controlled JSON)
        
2. Implement preference validation helper (allow-list keys).
    
3. Add domain methods:
    
    - update_contact
        
    - set_avatar
        
    - set_signature
        
    - update_preferences
        
4. Register in admin.
    

4.2 CompanyUserProfile (company-scoped)

1. Create CompanyUserProfile (FK user + FK company) unique(user, company).
    
2. Add department FK with rule department.company == company.
    
3. Add employee_code with optional unique(company, employee_code) when not null.
    
4. Add state enum + indexes.
    
5. Add domain methods:
    
    - assign_department
        
    - change_position
        
    - set_employee_code
        
    - activate / suspend / revoke
        
6. Register in admin.
    

Output:

- apps/users/models/profile.py
    
- apps/users/validators/preferences.py
    
- apps/users/admin/profile_admin.py
    
- migration
    

---

## Track 2 — Permission System (RBAC + Catalog + Algorithm)

### 5. Implement RBAC catalog models

5.1 Permission

1. Create Permission model:
    
    - code unique, module, scope, name, description, is_active
        
    - indexes: (scope,is_active), (module,scope)
        
2. Add admin (search by code, filter by module/scope/is_active).
    

5.2 RoleDefinition

1. Create RoleDefinition with scope + optional company (required when scope=COMPANY).
    
2. Add unique(scope, company, code) + indexes.
    
3. Add domain methods:
    
    - activate/deactivate
        
    - add_permission/remove_permission (wrap RolePermission)
        
4. Add admin.
    

5.3 RolePermission

1. Create join model unique(role, permission).
    
2. Admin is optional (usually inline under RoleDefinition).
    

5.4 RoleAssignment

1. Create RoleAssignment:
    
    - FK user, role
        
    - FK company nullable, FK project nullable
        
    - state + audit fields (assigned_by/at, revoked_by/at/reason)
        
    - unique(user, role, company, project)
        
    - indexes (user,state), (company,state), (project,state)
        
2. Add admin:
    
    - filters: state, role.scope, company, project
        
    - raw_id_fields/autocomplete
        

5.5 DirectPermissionGrant

1. Create DirectPermissionGrant:
    
    - FK user, permission
        
    - effect (GRANT/DENY)
        
    - scope context (company/project)
        
    - state + audit fields
        
    - unique(user, permission, effect, company, project)
        
2. Add admin:
    
    - filters: effect, state, permission.scope
        

Output:

- apps/users/models/rbac.py
    
- apps/users/admin/rbac_admin.py
    
- migration
    

---

### 6. Implement Permission naming standard as code

1. Create constant lists:
    
    - MODULES
        
    - ACTIONS
        
2. Implement validator for Permission.code format.
    
3. Implement helper to build codes (optional).
    

Output:

- apps/users/rbac/naming.py
    
- tests for naming validator
    

---

### 7. Seed the canonical permission catalog (migration)

1. Create seed migration that upserts Permission rows (idempotent).
    
2. Do not delete codes; only update name/description/scope/is_active.
    
3. Add a “catalog version” constant for tracking.
    

Output:

- apps/users/migrations/00xx_seed_permission_catalog.py
    

---

### 8. Implement deterministic evaluation algorithm (authorization service)

1. Create `apps/users/services/authorization.py` with:
    
    - has_perm(user, code, company_id=None, project_id=None) -> bool
        
2. Implement precedence exactly:
    
    - permission exists + active
        
    - scope shape validation
        
    - user active
        
    - company gate (SUSPENDED => deny)
        
    - membership gate (CompanyMembership + ProjectMembership)
        
    - archived project allow-list (view/search only)
        
    - DirectPermissionGrant DENY overrides
        
    - role-based allow
        
    - DirectPermissionGrant GRANT fallback
        
    - default deny
        
3. Add “policy constants” file:
    
    - ARCHIVED_PROJECT_ALLOWED
        
4. Add fast-path queries:
    
    - select_related/prefetch to avoid N+1
        

Output:

- apps/users/services/authorization.py
    
- apps/users/rbac/policy.py
    

---

### 9. Implement JWT governance models

9.1 JwtSession

1. Create JwtSession model:
    
    - user, company(optional)
        
    - access_jti, refresh_token_hash
        
    - issued_at, expires fields
        
    - token_version_at_issue
        
    - state + revoke metadata
        
    - ip_address, user_agent
        
    - constraints: unique(access_jti) when present; unique(refresh_token_hash) when present
        
    - indexes: (user,state), (company,state), access_expires_at, refresh_expires_at
        
2. Add domain methods:
    
    - revoke
        
    - mark_expired
        
    - rotate_refresh_token
        
3. Admin:
    
    - filters: state, company
        
    - search: access_jti
        

9.2 RevokedJti (if you keep it)

1. Create model + unique(jti) + index(expires_at).
    
2. Add service helper: revoke_jti(...)
    

Output:

- apps/users/models/jwt.py
    
- apps/users/admin/jwt_admin.py
    
- migration
    

---

## Track 3 — Cross-App Wiring (still developer tasks)

### 10. Wire user lifecycle rules into memberships

1. Decide whether CompanyUserProfile state affects access (recommended yes).
    
2. Implement check inside has_perm:
    
    - if CompanyUserProfile exists and state != ACTIVE => deny
        
3. Implement helper resolvers:
    
    - resolve company from project
        
    - resolve project from document (later)
        

Output:

- apps/users/services/context_resolvers.py
    

---

### 11. Implement token issuance + validation (Django side)

1. Define JWT claims structure:
    
    - sub=user_id
        
    - token_version
        
    - company_id (optional)
        
    - issued_at/exp
        
2. Implement “issue token” service (later for login flow).
    
3. Implement “validate token” endpoint for FastAPI (optional but likely):
    
    - returns user_id, company_id, token_version, is_active
        

Output:

- apps/users/services/jwt_issuer.py
    
- apps/users/api/token_validation.py (DRF or pure Django view)
    

---

## Track 4 — Tests (must-have to keep it bulletproof)

### 12. Unit tests for RBAC algorithm

1. Suspended company => deny everything.
    
2. Archived project => allow search/view only.
    
3. Direct DENY overrides role ALLOW.
    
4. Missing CompanyMembership => deny.
    
5. Missing ProjectMembership => deny.
    
6. RoleAssignment suspended/revoked => deny.
    
7. Permission inactive => deny.
    

Output:

- apps/users/tests/test_authorization.py
    

### 13. Model constraint tests

1. RoleDefinition uniqueness.
    
2. Permission.code uniqueness.
    
3. JwtSession unique JTI behavior.
    

Output:

- apps/users/tests/test_models.py
    

---

## Track 5 — Admin (minimal but functional)

### 14. Admin pages for Users app (Unfold)

1. User admin:
    
    - list_display: email, is_active, is_staff, token_version, primary_company
        
    - search: email
        
    - filters: is_active, is_staff
        
    - actions: rotate_token_version, require_password_change
        
2. Department admin:
    
    - list_display: company, name, is_active
        
    - filters: company, is_active
        
3. RBAC admins:
    
    - Permission admin (search code)
        
    - RoleDefinition admin + inline RolePermission
        
    - RoleAssignment admin
        
    - DirectPermissionGrant admin
        
4. JWT admins:
    
    - JwtSession admin (filters by state/company)
        

Output:

- apps/users/admin/*.py
    

---

# Notes for your current workflow

- You can keep these tasks “ready” while you continue designing Audit + Ingestion.
    
- When you start coding Users/RBAC, implement in the order above to avoid migration dead-ends.