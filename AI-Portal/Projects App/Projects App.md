
### The Project Company Access 

This is how you model: “a project may involve another company”.
#### **Enums**

#### **AccessLevel**
- READ
- CONTRIBUTE_DOCS
- MANAGE (use sparingly)

Stored values:
- "read", "contribute_docs", "manage"
#### **AccessState**
- ACTIVE
- REVOKED
Stored values:
- "active", "revoked"
#### **Fields (enterprise)**

| **Field**      | **Type**                     | **max_length / precision** | **null** | **blank** | **default**       |
| -------------- | ---------------------------- | -------------------------- | -------- | --------- | ----------------- |
| id             | UUIDField (PK)               | —                          | False    | —         | uuid.uuid4        |
| project        | ForeignKey → Project         | —                          | False    | False     | —                 |
| company        | ForeignKey → Company         | —                          | False    | False     | —                 |
| access_level   | CharField (choices)          | 30                         | False    | False     | "read"            |
| state          | CharField (choices)          | 20                         | False    | False     | "active"          |
| granted_by     | ForeignKey → AUTH_USER_MODEL | —                          | True     | True      | None              |
| granted_at     | DateTimeField                | —                          | False    | False     | auto_now_add=True |
| revoked_by     | ForeignKey → AUTH_USER_MODEL | —                          | True     | True      | None              |
| revoked_at     | DateTimeField                | —                          | True     | True      | None              |
| revoked_reason | TextField                    | —                          | True     | True      | None              |
| created_at     | DateTimeField                | —                          | False    | —         | auto_now_add=True |
| updated_at     | DateTimeField                | —                          | False    | —         | auto_now=True     |
#### **Constraints / Indexes**

- Unique: (project, company) (no duplicate grants)
- Index: (project, state)
- Index: (company, state)
- Index: (project, access_level)

#### **Domain methods (enterprise)**

1. grant(level, actor=None)

- Preconditions:
    - project.company != company (optional rule; you can disallow granting to self)
    - company.state == ACTIVE
- Effects:
    - access_level set
    - state → ACTIVE
    - granted_by / granted_at set
        
2. change_level(new_level, actor=None)
    
- Preconditions:
    - state == ACTIVE
        
- Effects:
    - update access_level
        
2. revoke(reason, actor=None)
    
- Effects:
    - state → REVOKED
    - revoked_at, revoked_by, revoked_reason set

### **ProjectMembership Entity**

You can skip implementing now if tenant-role alone is enough, but enterprise systems usually add project-level roles.
#### **Enums**
#### **ProjectRole**
- PROJECT_ADMIN
- EDITOR
- VIEWER
- AUDITOR
    
Stored:

- "project_admin", "editor", "viewer", "auditor"
#### **MembershipState**
- ACTIVE
- SUSPENDED    
- REVOKED

#### **Fields**
---

| **Field**      | **Type**                     | **max_length / precision** | **null** | **blank** | **default**       |
| -------------- | ---------------------------- | -------------------------- | -------- | --------- | ----------------- |
| id             | UUIDField (PK)               | —                          | False    | —         | uuid.uuid4        |
| project        | ForeignKey → Project         | —                          | False    | False     | —                 |
| user           | ForeignKey → AUTH_USER_MODEL | —                          | False    | False     | —                 |
| role           | CharField (choices)          | 20                         | False    | False     | "viewer"          |
| state          | CharField (choices)          | 20                         | False    | False     | "active"          |
| revoked_reason | TextField                    | —                          | True     | True      | None              |
| revoked_at     | DateTimeField                | —                          | True     | True      | None              |
| joined_at      | DateTimeField                | —                          | False    | False     | auto_now_add=True |
| created_at     | DateTimeField                | —                          | False    | —         | auto_now_add=True |
| updated_at     | DateTimeField                | —                          | False    | —         | auto_now=True     |

#### **Constraints / Indexes**
- Unique: (project, user)
- Index: (project, role)
- Index: (project, state)
- Index: (user, state)
#### **Domain methods**
- activate()
- suspend(reason)
- revoke(reason)
- change_role(new_role)


##  **Missing invariants**

For example:

- Can a project be archived if it has active memberships?
    
- Can you revoke membership if project archived?
    
- Should archiving cascade to memberships?
      

You haven’t defined those yet.


This is where enterprise modeling starts.