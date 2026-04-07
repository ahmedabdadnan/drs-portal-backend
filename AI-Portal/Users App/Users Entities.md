Here is the **full final Users app design** rewritten end-to-end, with **(1) field tables**, **(2) constraints + indexes**, **(3) enums**, and **(4) domain methods written in your requested format** for **every entity** (including RBAC + JWT entities). This is the _design spec_; it does not change the DBML you already received.

---

# **Users App — Final Enterprise Design Specification**

## **0. Scope and responsibility**

  
The Users app is the **identity authority** for the on-prem Django system and the source of truth for:

1. User authentication (email-only) and identity lifecycle.
    
2. Company-scoped organizational taxonomy (Department).
    
3. Enterprise-grade authorization (RBAC) with:
    
    - Permission catalog
        
    - Role catalog
        
    - Role-to-permission mapping
        
    - Scope-aware role assignments (system/company/project)
        
    - Optional direct permission grants/denies (exceptions)
        
    
4. JWT governance (session tracking + revocation acceleration).
    

  

Cross-app dependencies:

- Company membership is authoritative in **Companies app** (CompanyMembership).
    
- Project membership is authoritative in **Projects app** (your enterprise membership entity).
    
- Users app can store “default context” fields for UX (primary_company, primary_department) but must validate against membership.
    

---

## **1. Enums (canonical)**

### **1.1 PermissionScope**

- SYSTEM
    
- COMPANY
    
- PROJECT
    

### **1.2 AssignmentState**

- ACTIVE
    
- SUSPENDED
    
- REVOKED
    

### **1.3 GrantEffect**

- GRANT
    
- DENY
    

### **1.4 JwtSessionState**

- ACTIVE
    
- REVOKED
    
- EXPIRED
    

### **1.5 CompanyUserProfileState**

- ACTIVE
    
- SUSPENDED
    
- REVOKED
    

---

## **2. Entities**

## **2.1 User (Custom User Model)**

### **Purpose**

Represents an identity that authenticates with **email only**. Stores minimal stable personal/contact information and security governance state (password policy, token invalidation).

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4|Primary key|
|email|EmailField(254)|No|No|—|Unique, login identifier|
|phone|CharField(32)|Yes|Yes|—|Contact phone (prefer E.164)|
|first_name|CharField(150)|No|Yes|“”|Optional display|
|last_name|CharField(150)|No|Yes|“”|Optional display|
|username|CharField(150)|Yes|Yes|—|Optional display; not auth|
|is_active|Boolean|No|No|True|Standard|
|is_staff|Boolean|No|No|False|Standard|
|is_superuser|Boolean|No|No|False|Standard|
|last_login|DateTime|Yes|Yes|—|Standard|
|date_joined|DateTime|No|No|auto_now_add|Standard|
|must_change_password|Boolean|No|No|False|Force password update|
|password_changed_at|DateTime|Yes|Yes|—|For expiry policies|
|token_version|PositiveBigInteger|No|No|1|“Log out everywhere” mechanism|
|primary_company|FK → companies.Company|Yes|Yes|—|Must be backed by CompanyMembership|
|primary_department|FK → users.Department|Yes|Yes|—|Must belong to primary_company|
|created_at|DateTime|No|No|auto_now_add|If using BaseEntity|
|updated_at|DateTime|No|No|auto_now|If using BaseEntity|

### **Constraints**

1. Unique(email)
    
2. Policy constraint: If primary_company set → must exist CompanyMembership(user, company)
    
3. Policy constraint: If primary_department set → department.company == primary_company
    

### **Indexes**

1. Index(email)
    
2. Index(is_active, is_staff)
    
3. Index(primary_company)
    


### **Domain methods**

#### **rotate_token_version(actor=None, reason=None)**

**Purpose:** invalidate all previously issued JWTs for the user (global logout / emergency revocation).

**Preconditions:** user exists; user is not hard-deleted; actor must have authority if actor is not the user.

**Transition:** token_version increments by 1.

**Side effects:**

- emit identity.user.token_version_rotated
    
- optionally revoke all ACTIVE JwtSessions for this user (policy choice)
    
- create audit entry with actor + reason
    

  
#### **require_password_change(actor=None, reason=None)**

**Purpose:** force password change at next login.

**Preconditions:** user is active; actor has authority (admin/security).

**Transition:** must_change_password False → True.

**Side effects:** emit identity.user.password_change_required; audit log.

  
#### **mark_password_changed(actor=None)**

**Purpose:** finalize password change flow and update timestamps.

**Preconditions:** password has been successfully changed via auth flow.

**Transition:** must_change_password True → False; set password_changed_at=now().

**Side effects:** emit identity.user.password_changed; audit log.

  
#### **set_primary_company(company, actor=None)**

**Purpose:** set default company context for UX and default token context.

**Preconditions:** user has membership in company.

**Transition:** update primary_company.

**Side effects:** emit identity.user.primary_company_set.

  
#### **set_primary_department(department, actor=None)**

**Purpose:** set default department context.

**Preconditions:**

- primary_company exists
    
- department.company_id == primary_company_id
    
    **Transition:** update primary_department.
    
    **Side effects:** emit identity.user.primary_department_set.
    

---

## **2.2 UserProfile (global profile)**

### **Purpose**

Stores non-auth, evolving user data (secondary contact, avatar, signature, UI prefs). Keeps User table stable.

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|user|OneToOne → users.User|No|No|—|Unique|
|display_name|CharField(200)|Yes|Yes|—|Overrides name if set|
|secondary_email|EmailField(254)|Yes|Yes|—|Optional|
|secondary_phone|CharField(32)|Yes|Yes|—|Optional|
|avatar_path|CharField(1200)|Yes|Yes|—|Storage reference|
|signature_text|TextField|Yes|Yes|—|Signature for letters/reports|
|preferences|JSONField|No|No|{}|Must validate schema; no arbitrary keys|
|created_at|DateTime|No|No|auto_now_add||
|updated_at|DateTime|No|No|auto_now||

### **Constraints**

1. Unique(user)
      

### **Indexes**

1. Index(user)
    

### **Domain methods**

#### **update_contact(secondary_email=None, secondary_phone=None, actor=None)**

**Purpose:** update non-primary contact info.

**Preconditions:** provided values pass format validation; if email present, valid email format.

**Transition:** update secondary fields.

**Side effects:** emit identity.userprofile.contact_updated; audit log.

  

#### **set_avatar(path, actor=None)**

**Purpose:** associate avatar with user profile.

**Preconditions:** path is within allowed bucket/prefix; file type policy satisfied.

**Transition:** update avatar_path.

**Side effects:** emit identity.userprofile.avatar_set.

  

#### **set_signature(signature_text, actor=None)**

**Purpose:** store official signature block.

**Preconditions:** signature length policy satisfied.

**Transition:** update signature_text.

**Side effects:** emit identity.userprofile.signature_updated.

  

#### **update_preferences(payload, actor=None)**

**Purpose:** update user UI preferences with controlled schema.

**Preconditions:** payload validates against allowed keys/types (no freeform JSON).

**Transition:** update preferences.

**Side effects:** emit identity.userprofile.preferences_updated.

---

## **2.3 CompanyUserProfile (company-scoped profile)**

### **Purpose**

Stores user attributes that are **company-dependent** (department, position, employee code). This is necessary for multi-company.

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|user|FK → users.User|No|No|—||
|company|FK → companies.Company|No|No|—|PROTECT recommended|
|department|FK → users.Department|Yes|Yes|—|Must belong to same company|
|position|CharField(120)|Yes|Yes|—||
|employee_code|CharField(80)|Yes|Yes|—|Optional; unique per company if set|
|manager_name|CharField(200)|Yes|Yes|—|Optional|
|state|CharField(20)|No|No|ACTIVE|ACTIVE/SUSPENDED/REVOKED|
|joined_at|DateTime|No|No|auto_now_add||
|created_at|DateTime|No|No|auto_now_add||
|updated_at|DateTime|No|No|auto_now||

### **Constraints**

1. Unique(user, company)
    
2. Optional Unique(company, employee_code) when employee_code not null (implementation detail)
    
3. Policy: if department set → department.company_id == company_id
    

### **Indexes**

1. Index(company, state)
    
2. Index(user, state)
    
3. Index(company, department)
    

### **Domain methods**


#### **assign_department(department, actor=None)**

**Purpose:** assign a department within the company context.

**Preconditions:** department.company_id == self.company_id; user is member of company.

**Transition:** set department_id.

**Side effects:** emit identity.company_user_profile.department_assigned; audit log.

  

#### **change_position(new_position, actor=None)**

**Purpose:** update job title for the company.

**Preconditions:** length and allowed characters policy satisfied.

**Transition:** update position.

**Side effects:** emit identity.company_user_profile.position_changed.

  

#### **set_employee_code(code, actor=None)**

**Purpose:** set company-scoped employee identifier.

**Preconditions:** code unique within company; code format policy satisfied.

**Transition:** update employee_code.

**Side effects:** emit identity.company_user_profile.employee_code_set.

  

#### **activate(actor=None, reason=None)**

**Purpose:** restore company-specific status.

**Preconditions:** state != ACTIVE.

**Transition:** → ACTIVE.

**Side effects:** emit identity.company_user_profile.activated.

  

#### **suspend(actor=None, reason)**

**Purpose:** temporarily suspend company-scoped profile usage.

**Preconditions:** state == ACTIVE; reason required.

**Transition:** ACTIVE → SUSPENDED.

**Side effects:** emit identity.company_user_profile.suspended; audit log.

  

#### **revoke(actor=None, reason)**

**Purpose:** permanently revoke company-scoped profile usage (independent from membership record policies).

**Preconditions:** reason required.

**Transition:** → REVOKED.

**Side effects:** emit identity.company_user_profile.revoked; audit log.

---

## **2.4 Department**

### **Purpose**

Company-scoped department taxonomy used for restrictions, filtering, and user assignment.

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|company|FK → companies.Company|No|No|—|PROTECT recommended|
|name|CharField(150)|No|No|—|Unique per company|
|code|CharField(50)|Yes|Yes|—|Optional; unique per company if used|
|description|TextField|No|Yes|“”||
|is_active|Boolean|No|No|True|Soft disable|
|created_at|DateTime|No|No|auto_now_add||
|updated_at|DateTime|No|No|auto_now||

### **Constraints**

1. Unique(company, name)
    
2. Optional Unique(company, code) when code not null
    


### **Indexes**

1. Index(company, is_active)
    
2. Index(company, name)
    

### **Domain methods**

#### **rename(new_name, actor=None)**

**Purpose:** rename the department within a company.

**Preconditions:** new_name unique within company; department is active (policy).

**Transition:** update name.

**Side effects:** emit org.department.renamed; audit log.


#### **deactivate(actor=None, reason=None)**

**Purpose:** prevent new assignments to the department without deleting it.

**Preconditions:** is_active == True.

**Transition:** is_active True → False.

**Side effects:** emit org.department.deactivated; audit log.

  

#### **activate(actor=None)**

**Purpose:** restore department to active state.

**Preconditions:** is_active == False.

**Transition:** is_active False → True.

**Side effects:** emit org.department.activated; audit log.

---

# **3. Authorization Model (Rigid RBAC)**


## **3.1 Permission (catalog)**

### **Purpose**

Central catalog of permissions for the system, used across Django + FastAPI.

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|code|CharField(120)|No|No|—|Unique globally (documents.upload)|
|module|CharField(80)|No|No|—|documents/projects/companies/ingestion/audit/users|
|scope|CharField(20)|No|No|COMPANY|SYSTEM/COMPANY/PROJECT|
|name|CharField(150)|No|No|—|Human label|
|description|TextField|No|Yes|“”||
|is_active|Boolean|No|No|True||
|created_at|DateTime|No|No|auto_now_add||
|updated_at|DateTime|No|No|auto_now||

### **Constraints**

1. Unique(code)
    

### **Indexes**

1. Index(scope, is_active)
    
2. Index(module, scope)
    

### **Domain methods**


#### **deactivate(actor=None, reason=None)**

**Purpose:** retire permission without breaking historical references.

**Preconditions:** is_active == True.

**Transition:** is_active True → False.

**Side effects:** emit rbac.permission.deactivated; audit log; (policy) prevent new role bindings.

  
#### **activate(actor=None)**

**Purpose:** re-enable permission.

**Preconditions:** is_active == False.

**Transition:** is_active False → True.

**Side effects:** emit rbac.permission.activated; audit log.

---

## **3.2 RoleDefinition**

### **Purpose**

A role is a named bundle of permissions. It is scoped (system/company/project). Company-scoped roles can belong to a company.

  
### **Fields**

| **Field**   | **Type**               | **Null** | **Blank** | **Default**  | **Constraints / Notes**     |
| ----------- | ---------------------- | -------- | --------- | ------------ | --------------------------- |
| id          | UUID PK                | No       | No        | uuid4        |                             |
| scope       | CharField(20)          | No       | No        | COMPANY      | SYSTEM/COMPANY/PROJECT      |
| company     | FK → companies.Company | Yes      | Yes       | —            | required if scope=COMPANY   |
| code        | CharField(80)          | No       | No        | —            | unique per (scope, company) |
| name        | CharField(150)         | No       | No        | —            |                             |
| description | TextField              | No       | Yes       | “”           |                             |
| is_active   | Boolean                | No       | No        | True         |                             |
| created_at  | DateTime               | No       | No        | auto_now_add |                             |
| updated_at  | DateTime               | No       | No        | auto_now     |                             |

### **Constraints**

1. Unique(scope, company, code)
    

### **Indexes**

1. Index(scope, company, is_active)
    
2. Index(scope, company, code)
    

  
### **Domain methods**


#### **activate(actor=None)**

**Purpose:** enable role for assignment.

**Preconditions:** is_active == False.

**Transition:** is_active False → True.

**Side effects:** emit rbac.role.activated; audit log.

  

#### **deactivate(actor=None, reason=None)**

**Purpose:** disable role for assignment while retaining history.

**Preconditions:** is_active == True.

**Transition:** is_active True → False.

**Side effects:** emit rbac.role.deactivated; audit log; prevent new assignments.

  

#### **add_permission(permission, actor=None)**

**Purpose:** attach permission to role.

**Preconditions:**

- role is active
    
- permission is active
    
- role scope must be compatible with permission.scope (e.g., PROJECT role should not include SYSTEM-only permissions)
    
    **Transition:** create RolePermission.
    
    **Side effects:** emit rbac.role.permission_added; audit log.
    

  

#### **remove_permission(permission, actor=None)**

**Purpose:** detach permission from role.

**Preconditions:** RolePermission exists.

**Transition:** delete RolePermission.

**Side effects:** emit rbac.role.permission_removed; audit log.

---

## **3.3 RolePermission (join)**

### **Purpose**

Defines membership of permissions in roles.

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|role|FK → users.RoleDefinition|No|No|—|CASCADE|
|permission|FK → users.Permission|No|No|—|PROTECT|
|created_at|DateTime|No|No|auto_now_add||

### **Constraints**

1. Unique(role, permission)
    

### **Indexes**

1. Index(role)
    
2. Index(permission)
    
  
### **Domain methods (usually managed via RoleDefinition)**


RolePermission itself typically has no public domain methods; it’s mutated through:

- RoleDefinition.add_permission()
    
- RoleDefinition.remove_permission()
    

---

## **3.4 RoleAssignment (scope-aware)**

### **Purpose**

Assign roles to users at correct scope:

- SYSTEM role → no company/project context
    
- COMPANY role → company context
    
- PROJECT role → project context
    

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|user|FK → users.User|No|No|—|CASCADE|
|role|FK → users.RoleDefinition|No|No|—|PROTECT|
|company|FK → companies.Company|Yes|Yes|—|required if COMPANY scope|
|project|FK → projects.Project|Yes|Yes|—|required if PROJECT scope|
|state|CharField(20)|No|No|ACTIVE|ACTIVE/SUSPENDED/REVOKED|
|assigned_by|FK → users.User|Yes|Yes|—||
|assigned_at|DateTime|No|No|auto_now_add||
|revoked_by|FK → users.User|Yes|Yes|—||
|revoked_at|DateTime|Yes|Yes|—||
|revoke_reason|TextField|Yes|Yes|—||
|created_at|DateTime|No|No|auto_now_add||
|updated_at|DateTime|No|No|auto_now||

### **Constraints**

1. Unique(user, role, company, project)
    
2. Policy scope rules:
    
    - SYSTEM role → company/project must be null
        
    - COMPANY role → company required, project null
        
    - PROJECT role → project required
        
    

### **Indexes**

1. Index(user, state)
    
2. Index(company, state)
    
3. Index(project, state)
    

  
### **Domain methods**


#### **grant(actor=None, reason=None)**

#### **(usually a domain service method that creates RoleAssignment)**

**Purpose:** assign role to user within its scope.

**Preconditions:**

- role is active
    
- scope rules satisfied (SYSTEM/COMPANY/PROJECT)
    
- eligibility satisfied:
    
    - if company-scoped → user has CompanyMembership
        
    - if project-scoped → user has ProjectMembership
        
        **Transition:** new RoleAssignment created with state ACTIVE.
        
        **Side effects:** emit rbac.role_assigned; audit log.
        
    

#### **revoke(actor=None, reason)**

**Purpose:** terminate role assignment.

**Preconditions:** state != REVOKED; reason required.

**Transition:** ACTIVE/SUSPENDED → REVOKED; set revoked_at/by/reason.

**Side effects:** emit rbac.role_assignment.revoked; audit log.

  

#### **suspend(actor=None, reason)**

**Purpose:** temporarily disable role assignment without losing history.

**Preconditions:** state == ACTIVE; reason required.

**Transition:** ACTIVE → SUSPENDED.

**Side effects:** emit rbac.role_assignment.suspended; audit log.

  

#### **activate(actor=None)**

**Purpose:** re-enable a suspended assignment.

**Preconditions:** state == SUSPENDED.

**Transition:** SUSPENDED → ACTIVE.

**Side effects:** emit rbac.role_assignment.activated; audit log.

---

## **3.5 DirectPermissionGrant (exceptions)**

### **Purpose**

Explicit GRANT/DENY at scope, used for “just this user” exception cases. Must remain auditable and controlled.

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|user|FK → users.User|No|No|—|CASCADE|
|permission|FK → users.Permission|No|No|—|PROTECT|
|effect|CharField(10)|No|No|GRANT|GRANT/DENY|
|company|FK → companies.Company|Yes|Yes|—|required if permission.scope=COMPANY|
|project|FK → projects.Project|Yes|Yes|—|required if permission.scope=PROJECT|
|state|CharField(20)|No|No|ACTIVE|ACTIVE/SUSPENDED/REVOKED|
|granted_by|FK → users.User|Yes|Yes|—||
|granted_at|DateTime|No|No|auto_now_add||
|revoked_by|FK → users.User|Yes|Yes|—||
|revoked_at|DateTime|Yes|Yes|—||
|reason|TextField|Yes|Yes|—||
|created_at|DateTime|No|No|auto_now_add||
|updated_at|DateTime|No|No|auto_now||

### **Constraints**

1. Unique(user, permission, effect, company, project)
    
2. Scope policy:
    
    - SYSTEM permission → company/project null
        
    - COMPANY permission → company required
        
    - PROJECT permission → project required
        
    

### **Indexes**

1. Index(user, state)
    
2. Index(company, state)
    
3. Index(project, state)
    

### **Domain methods**


#### **grant(actor=None, reason=None)**

#### **(usually a service method that creates DirectPermissionGrant)**

**Purpose:** create an explicit grant/deny in a scope.

**Preconditions:**

- permission is active
    
- scope rules satisfied
    
- eligibility: membership required for company/project scope
    
    **Transition:** new grant row ACTIVE.
    
    **Side effects:** emit rbac.direct_permission.granted; audit log.
    

  
#### **revoke(actor=None, reason)**

**Purpose:** remove exception from active enforcement.

**Preconditions:** state != REVOKED; reason required.

**Transition:** ACTIVE/SUSPENDED → REVOKED; set revoked metadata.

**Side effects:** emit rbac.direct_permission.revoked; audit log.

  
#### **suspend(actor=None, reason)**

**Purpose:** temporarily disable exception.

**Preconditions:** state == ACTIVE; reason required.

**Transition:** ACTIVE → SUSPENDED.

**Side effects:** emit rbac.direct_permission.suspended; audit log.


#### **activate(actor=None)**

**Purpose:** re-enable a suspended exception.

**Preconditions:** state == SUSPENDED.

**Transition:** SUSPENDED → ACTIVE.

**Side effects:** emit rbac.direct_permission.activated; audit log.

---

# **4. JWT Governance**

  
## **4.1 JwtSession**

### **Purpose**

Stateful control of JWT lifecycle: revoke sessions, rotate refresh tokens, and provide inspection for admin/security.

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|user|FK → users.User|No|No|—|CASCADE|
|company|FK → companies.Company|Yes|Yes|—|session context|
|access_jti|CharField(64)|Yes|Yes|—|unique if present|
|refresh_token_hash|CharField(128)|Yes|Yes|—|unique if present|
|issued_at|DateTime|No|No|auto_now_add||
|access_expires_at|DateTime|No|No|—||
|refresh_expires_at|DateTime|Yes|Yes|—|optional|
|token_version_at_issue|PositiveBigInteger|No|No|—|snapshot of user.token_version|
|state|CharField(20)|No|No|ACTIVE|ACTIVE/REVOKED/EXPIRED|
|revoked_at|DateTime|Yes|Yes|—||
|revoked_by|FK → users.User|Yes|Yes|—||
|revoke_reason|TextField|Yes|Yes|—||
|ip_address|CharField(45)|Yes|Yes|—||
|user_agent|CharField(512)|Yes|Yes|—||
|created_at|DateTime|No|No|auto_now_add||
|updated_at|DateTime|No|No|auto_now||

### **Constraints**

1. Unique(access_jti) when present
    
2. Unique(refresh_token_hash) when present
    

### **Indexes**

1. Index(user, state)
    
2. Index(company, state)
    
3. Index(access_expires_at)
    
4. Index(refresh_expires_at)
    

### **Domain methods**

#### **revoke(actor=None, reason)**

**Purpose:** revoke a specific active session (“logout device”).

**Preconditions:** state == ACTIVE; reason required.

**Transition:** ACTIVE → REVOKED; set revoked_at/by/reason.

**Side effects:** emit auth.jwt_session.revoked; audit log; optionally insert RevokedJti for access_jti.

  

#### **mark_expired()**

**Purpose:** mark session expired after expiry time (cleanup/cron).

**Preconditions:** now() > access_expires_at (or refresh_expires_at if refresh-only).

**Transition:** ACTIVE → EXPIRED.

**Side effects:** emit auth.jwt_session.expired; audit log (optional).

  

#### **rotate_refresh_token(new_hash, new_expiry, actor=None)**

**Purpose:** rotate refresh token per security policy to mitigate token theft.

**Preconditions:** state == ACTIVE; refresh enabled; new_hash not previously used.

**Transition:** update refresh_token_hash and refresh_expires_at.

**Side effects:** emit auth.jwt_session.refresh_rotated; audit log.

---

## **4.2 RevokedJti (optional accelerator)**

### **Purpose**

Fast JTI blacklist checks for downstream services.

### **Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID PK|No|No|uuid4||
|jti|CharField(64)|No|No|—|Unique|
|revoked_at|DateTime|No|No|auto_now_add||
|expires_at|DateTime|No|No|—|prune time|
|revoked_by|FK → users.User|Yes|Yes|—||
|reason|TextField|Yes|Yes|—||

### **Constraints**

1. Unique(jti)
    

### **Indexes**

1. Index(expires_at)
    

### **Domain methods**


#### **revoke_jti(jti, expires_at, actor=None, reason=None)**

#### **(service method)**

**Purpose:** add JTI to blacklist for immediate denial.

**Preconditions:** jti non-empty; expires_at provided and valid.

**Transition:** new RevokedJti created.

**Side effects:** emit auth.jti.revoked; audit log.

---

# **5. How this RBAC interacts with Django built-in permissions**


You asked whether the permission catalog is “ours” or Django built-in.

  
### **What we do (recommended for your scenario)**

- Use Django’s auth system for: **password hashing, auth backend integration, admin authentication**.
    
- Use **our RBAC catalog** (Permission, RoleDefinition, etc.) as the system-of-record for authorization because:
    
    - It is scope-aware (system/company/project).
        
    - It maps cleanly to JWT and FastAPI enforcement.
        
    - It is stable and auditable.
        
    


### **What we do NOT rely on**

- We do not rely on Django’s default auth_permission / Group as the core authorization model, because Django’s built-ins are not naturally scope-aware and will force a parallel structure anyway.
    

---

If you want, the next step is: define the **canonical permission codes** for Documents/Projects/Companies/Ingestion/Audit, so your Permission catalog starts clean and consistent from day 1.