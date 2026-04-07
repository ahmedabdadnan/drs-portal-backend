Below is the **final, comprehensive design** of the permission system for your project, including:

1. Naming standard (codes/modules/scopes)
    
2. Canonical permission catalog (minimum v1)
    
3. Deterministic evaluation algorithm (with your policy choices)
    
4. Data model (RBAC entities + constraints + indexes)
    
5. Implementation guidance in Django (best practice, enterprise-friendly)
    

  

This is the “reference spec” you can treat as authoritative.

---

# **1. Permission Naming Standard (final)**

  

## **1.1 Code format**

  

<module>.<resource>.<action>[.<qualifier>]

  

Examples:

- documents.document.upload
    
- documents.version.revert
    
- ingestion.job.retry
    
- audit.log.export
    
- companies.membership.assign_role
    

  

## **1.2 Allowed values**

  

### **Modules (fixed vocabulary)**

- companies
    
- projects
    
- documents
    
- ingestion
    
- audit
    
- users
    
- rbac
    
- auth
    

  

### **Actions (fixed verb set)**

  

Use a controlled set; avoid inventing new verbs unless necessary:

- view, create, update, delete
    
- archive, restore, activate, suspend
    
- upload, download, export, import
    
- assign, revoke
    
- run, retry, cancel, reindex, sync
    
- verify, approve, reject
    

  

### **Qualifiers (rare; only when needed)**

  

Used only when the action must be split by semantics:

- documents.document.view vs documents.document.view_sensitive (if you add later)
    
- audit.log.export vs audit.log.export_sensitive (if you add later)
    

  

## **1.3 Scope is not encoded in the string**

  

Scope is metadata on the permission record:

- SYSTEM
    
- COMPANY
    
- PROJECT
    

  

This avoids strings like company.documents.view (brittle) and keeps policy flexible.

  

## **1.4 Immutability rule**

  

**Permission codes are immutable.**

If a permission becomes obsolete: set is_active = False, never rename.

---

# **2. Canonical Permission Catalog (Minimum v1)**

  

This is “minimum complete” for your current architecture and will remain valid even as models evolve.

  

## **2.1 Companies (Scope: COMPANY unless stated)**

- companies.company.view
    
- companies.company.update
    
- companies.company.suspend
    
- companies.company.activate
    
- companies.company.archive
    
- companies.membership.view
    
- companies.membership.invite
    
- companies.membership.remove
    
- companies.membership.suspend
    
- companies.membership.assign_role
    
- companies.certification.view
    
- companies.certification.add
    
- companies.certification.update
    
- companies.certification.archive
    
- companies.certification.document.upload
    
- companies.certification.document.ocr_run
    
- companies.certification.document.verify
    

  

## **2.2 Projects**

- projects.project.view (PROJECT)
    
- projects.project.create (COMPANY)
    
- projects.project.update (PROJECT)
    
- projects.project.archive (PROJECT)
    
- projects.project.activate (PROJECT)
    
- projects.project.budget.view (PROJECT)
    
- projects.project.budget.update (PROJECT)
    
- projects.membership.view (PROJECT)
    
- projects.membership.invite (PROJECT)
    
- projects.membership.remove (PROJECT)
    
- projects.membership.assign_role (PROJECT)
    
- projects.collaboration.grant_company_access (PROJECT)
    

  

## **2.3 Documents (DMS)**

- documents.document.view (PROJECT)
    
- documents.document.download (PROJECT)
    
- documents.document.upload (PROJECT)
    
- documents.document.update_metadata (PROJECT)
    
- documents.document.archive (PROJECT)
    
- documents.document.restore (PROJECT)
    
- documents.version.add (PROJECT)
    
- documents.version.view (PROJECT)
    
- documents.version.revert (PROJECT)
    
- documents.version.delete (PROJECT) _(rare; internal)_
    
- documents.category.manage (COMPANY)
    
- documents.tag.manage (COMPANY)
    
- documents.search.query (PROJECT)
    
- documents.search.export (PROJECT)
    
- documents.security.scan_bypass (PROJECT) _(owner-only)_
    

  

## **2.4 Ingestion**

- ingestion.job.view (PROJECT)
    
- ingestion.job.run (PROJECT)
    
- ingestion.job.retry (PROJECT)
    
- ingestion.job.cancel (PROJECT)
    
- ingestion.job.force_reindex (PROJECT)
    
- ingestion.pipeline.configure (COMPANY)
    
- ingestion.metrics.view (COMPANY)
    
- ingestion.vector.sync_status (COMPANY)
    

  

## **2.5 Audit**

- audit.log.view (COMPANY)
    
- audit.log.search (COMPANY)
    
- audit.log.export (COMPANY)
    
- audit.config.view (COMPANY)
    
- audit.config.update (COMPANY)
    

  

## **2.6 Users/RBAC/Auth (mostly internal)**

- users.user.view (COMPANY)
    
- users.user.update (COMPANY)
    
- users.user.suspend (COMPANY)
    
- users.user.activate (COMPANY)
    
- users.department.manage (COMPANY)
    
- rbac.permission.view (SYSTEM)
    
- rbac.permission.manage (SYSTEM)
    
- rbac.role.view (COMPANY)
    
- rbac.role.manage (COMPANY)
    
- rbac.assignment.manage (COMPANY)
    
- auth.token.issue (COMPANY)
    
- auth.token.revoke (COMPANY)
    

  

**Catalog governance rule:** extending is allowed; renaming/removing is not.

---

# **3. Deterministic Permission Evaluation Algorithm (final)**

  

You defined two key policies:

1. **Company SUSPENDED → deny**
    
2. **Project ARCHIVED → allow search & view only**
    

  

This is incorporated below.

  

## **3.1 Inputs**

- user U
    
- permission P (by code)
    
- context: company_id and/or project_id
    
- request time now
    

  

## **3.2 Algorithm (fail-closed)**

  

### **Step 0 — Permission validity**

- If permission not found → DENY
    
- If permission.is_active == False → DENY
    

  

### **Step 1 — Context shape must match permission scope**

- SYSTEM: no company_id and no project_id
    
- COMPANY: company_id required; project_id must be null
    
- PROJECT: project_id required (company optional; derive from project if needed)
    

  

If mismatch → DENY

  

### **Step 2 — User-level blocks**

- If U.is_active == False → DENY
    

  

### **Step 3 — Company-level gate (mandatory for COMPANY and PROJECT)**

  

Resolve company:

- COMPANY scope: company = provided company_id
    
- PROJECT scope: company = project.company
    

  

Then:

- If company.state == SUSPENDED → DENY (your rule)
    
- If CompanyMembership(U, company) missing or not ACTIVE → DENY
    
- If CompanyUserProfile(U, company) exists and not ACTIVE → DENY (recommended)
    

  

### **Step 4 — Project-level gate (PROJECT scope only)**

- If ProjectMembership(U, project) missing or not ACTIVE → DENY
    

  

### **Step 5 — Archived project policy (PROJECT scope only)**

  

If project.state == ARCHIVED then:

- Allow ONLY these permission families:
    
    - documents.document.view
        
    - documents.document.download _(optional; you decide)_
        
    - documents.version.view
        
    - documents.search.query
        
    - documents.search.export _(optional; export may be sensitive)_
        
    - audit.log.view/search if you permit within archived context
        
    
- Everything else → DENY
    

  

This is enforced before role evaluation so it’s consistent.

  

### **Step 6 — Explicit DENY overrides**

  

If there exists an ACTIVE DirectPermissionGrant with:

- user=U
    
- permission=P
    
- effect=DENY
    
- scope context matches (company/project)
    
    → DENY
    

  

### **Step 7 — Role-based allow**

  

Collect active RoleAssignments matching scope/context:

- SYSTEM: role.scope=SYSTEM
    
- COMPANY: role.scope=COMPANY and company matches
    
- PROJECT: role.scope=PROJECT and project matches
    

  

If any assigned role includes permission P (via RolePermission) → ALLOW

  

### **Step 8 — Explicit GRANT exceptions**

  

If there exists an ACTIVE DirectPermissionGrant with effect=GRANT matching the context → ALLOW

  

### **Step 9 — Default deny**

  

Else DENY

  

## **3.3 Determinism guarantee**

  

Two different services (Django, FastAPI) evaluating the same inputs must return the same result if:

- they use the same precedence order
    
- the same membership/project/company state rules
    
- and permission catalog is synchronized
    

---

# **4. Data Model for RBAC (enterprise-grade)**

  

This is the minimal structure you should implement in Django.

  

## **4.1 Permission**

- code (unique)
    
- module
    
- scope (SYSTEM/COMPANY/PROJECT)
    
- name, description
    
- is_active
    

  

Constraints:

- unique(code)
    

  

Indexes:

- (scope, is_active)
    
- (module, scope)
    

  

## **4.2 RoleDefinition**

- scope
    
- company (nullable; required if scope=COMPANY)
    
- code (unique within scope+company)
    
- name, description
    
- is_active
    

  

Constraints:

- unique(scope, company, code)
    

  

Indexes:

- (scope, company, is_active)
    
- (scope, company, code)
    

  

## **4.3 RolePermission**

- role FK
    
- permission FK
    

  

Constraints:

- unique(role, permission)
    

  

Indexes:

- (role)
    
- (permission)
    

  

## **4.4 RoleAssignment**

- user FK
    
- role FK
    
- company FK (nullable)
    
- project FK (nullable)
    
- state (ACTIVE/SUSPENDED/REVOKED)
    
- audit fields: assigned_by, revoked_by, timestamps, reason
    

  

Constraints:

- unique(user, role, company, project)
    
- scope shape rule (enforced at service/domain level)
    

  

Indexes:

- (user, state)
    
- (company, state)
    
- (project, state)
    

  

## **4.5 DirectPermissionGrant**

- user FK
    
- permission FK
    
- effect (GRANT/DENY)
    
- scope context (company/project)
    
- state
    
- audit fields
    

  

Constraints:

- unique(user, permission, effect, company, project)
    
- scope shape rule (service/domain level)
    

  

Indexes:

- (user, state)
    
- (company, state)
    
- (project, state)
    

  

## **4.6 JWT governance entities (recommended)**

  

### **JwtSession**

- user, company (optional), jti, refresh hash
    
- state ACTIVE/REVOKED/EXPIRED
    
- expiry timestamps
    
- token_version_at_issue
    

  

### **RevokedJti (optional)**

- jti unique
    
- expires_at for pruning
    

---

# **5. How this fits with CompanyMembership / ProjectMembership (your question)**

  

Membership entities become **eligibility gates**, not permission storage.

- CompanyMembership answers: “User belongs to tenant?”
    
- ProjectMembership answers: “User belongs to project?”
    

  

RBAC answers: “What can the user do in that tenant/project?”

  

This separation is what makes the system enterprise-grade:

- membership is organizational truth
    
- permissions are enforceable policy
    
- the algorithm is deterministic and auditable
    

---

# **6. How to implement this in Django (best practice)**

  

## **6.1 Recommended implementation pattern**

  

### **A. Keep RBAC evaluation in a single service**

  

Create a dedicated module:

- apps/users/services/authorization.py
    

  

Expose one function as the single authority:

- has_perm(user, code, company_id=None, project_id=None) -> bool
    

  

Everything else calls this:

- views (user portal)
    
- DRF endpoints (if you add them)
    
- admin actions
    
- token issuance logic (claims building)
    
- FastAPI validation endpoint (later)
    

  

### **B. Add a permission resolver for object-scoped requests**

  

Often you’ll have:

- Document → project
    
- IngestionJob → project
    
    So you can use helpers:
    
- resolve_company_from_project(project_id)
    
- resolve_project_from_document(document_id)
    
    and then call has_perm(...).
    

  

### **C. Centralize “archived project allow list”**

  

Implement a constant set:

- ARCHIVED_PROJECT_ALLOWED = {...codes...}
    

  

So policy changes are a one-line change.

  

## **6.2 Use seed migration for Permission catalog**

  

You chose seed migrations — good.

  

Create 000x_seed_permissions.py:

- idempotent using update_or_create
    
- never delete permissions
    
- can update name/description/scope/is_active (optional, controlled)
    

  

## **6.3 How to use Django built-in auth**

  

Use Django auth for:

- user authentication
    
- password handling
    
- admin login
    

  

Do not rely on Django Group and auth_permission for your application RBAC.

Your RBAC must be shared with FastAPI and the cloud layer, and must be scope-aware.

  

## **6.4 Performance best practices**

- Prefetch assignments and role permissions when evaluating many checks:
    
    - e.g. cache role permissions per role in memory (short-lived)
        
    
- Add a short TTL cache for has_perm for (user_id, token_version, scope_context, perm_code) where safe.
    
- Keep explicit denies indexed and fast.
    

  

## **6.5 Audit integration**

  

Every “mutating” RBAC operation should emit:

- rbac.role.created/updated/deactivated
    
- rbac.role_assigned/revoked
    
- rbac.permission.granted/denied/revoked
    

  

These feed your Audit app later.

---

# **7. What you do next (implementation order)**

1. Implement RBAC models (Permission/RoleDefinition/RolePermission/RoleAssignment/DirectPermissionGrant).
    
2. Implement seed migration for Permission catalog (v1 above).
    
3. Implement authorization service (has_perm) with your policies (suspend deny, archived allow view/search only).
    
4. Add a tiny test suite:
    
    - suspended company denies even for view
        
    - archived project allows search/view but denies upload/reindex
        
    - deny overrides role allow
        
    - membership gate blocks everything
        
    

  

When you paste your current CompanyMembership + ProjectMembership models (or their names), I’ll align the eligibility gates precisely (fields + states + indexes) so your has_perm uses the real schema.