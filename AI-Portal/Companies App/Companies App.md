### **1) CompanyMembership — domain methods**

#### **What this entity** 

##### **means**
A membership is the **authorization anchor**: “User X is allowed to act inside Company Y in Role R”.
##### **Enums you should have (enterprise)**

- Role: OWNER, ADMIN, MANAGER, MEMBER, VIEWER (you already have)
    
- **Add** State: ACTIVE, SUSPENDED, REVOKED (your current is_active boolean is too weak for enterprise; you can keep is_active temporarily, but state is better)
    
### **Domain methods**

#### **1)** 

#### **activate(actor=None)**

**Purpose:** restore access after suspension.

**Preconditions:** not revoked.

**Transition:** SUSPENDED → ACTIVE (or is_active False → True).

**Side effects:** update timestamps; emit membership.activated.

#### **2)** 

#### **suspend(reason, actor=None)**

**Purpose:** temporarily disable access (HR/compliance).

**Preconditions:** not revoked; already active allowed.

**Transition:** ACTIVE → SUSPENDED.

**Side effects:** store reason + suspended_at; emit membership.suspended.
#### **3)** 

#### **revoke(reason, actor=None)**

**Purpose:** permanently remove access (access revocation requirement).

**Preconditions:** none; should be idempotent if already revoked.

**Transition:** ACTIVE/SUSPENDED → REVOKED.

**Side effects:** revoked_at + reason; emit membership.revoked.

**Important:** this is the hook for **token revocation strategy** later (bump company.auth_policy_version or add revoked-membership check in FastAPI).
#### **4)** 

#### **change_role(new_role, actor=None)**

**Purpose:** promote/demote user responsibilities.

**Preconditions (enterprise rules):**

- Only OWNER/ADMIN can change roles (enforced in service layer)
    
- You must prevent removing the **last OWNER** of a company
    
    **Transition:** role changes, state unchanged.
    
    **Side effects:** emit membership.role_changed.
    
#### **5)** 

#### **touch_last_access(at=None)**

**Purpose:** audit readiness; track last activity.

**Preconditions:** membership must be ACTIVE.

**Side effects:** update last_access_at.

_(This is called by authentication middleware, not manually.)_
#### **6)** 

#### **transfer_ownership(to_membership, actor=None)**

#### **(enterprise, optional but valuable)**

**Purpose:** clean ownership handover.

**Preconditions:**

- caller must be OWNER
    
- target membership must be ACTIVE
    
    **Effects:** set target role OWNER, optionally downgrade current to ADMIN; emit company.ownership_transferred.
    

---

## **2) CertificationType — domain methods**

### **What this entity means**

A controlled registry. Enterprise rule: **never delete**, only deactivate.
### **Add fields/enums (enterprise)**

- is_active boolean (recommended)
    
- (Optional) code, category enums (ISO/PARTNER/GOV/OTHER)
    
### **Domain methods**

#### **1)** 

#### **activate(actor=None)**

**Purpose:** make type selectable again.

**Preconditions:** none.

**Transition:** is_active False → True.

**Side effects:** emit cert_type.activated.

#### **2)** 

#### **deactivate(reason=None, actor=None)**

**Purpose:** hide a type from future selection without breaking history.

**Preconditions:** none.

**Transition:** is_active True → False.

**Side effects:** emit cert_type.deactivated.

**Important:** Deactivation must **not** break existing CompanyCertification rows.

#### **3)** 

#### **rename(new_name, actor=None)**

#### **(optional)**

**Purpose:** fix naming.

**Preconditions:** type is active OR allow always; enforce unique.

**Side effects:** emit cert_type.renamed.

**Enterprise note:** if you add code, treat code as stable identity and allow renaming name.

---

## **3) CompanyCertification — domain methods**

### **What this entity means**

A certification instance held by a company (can have many per type).

### **Enums you should have (enterprise)**

Right now your model lacks status. Add:

- Status:
    
    - PENDING_VERIFICATION
        
    - ACTIVE
        
    - EXPIRED
        
    - REVOKED
        
    - SUPERSEDED
        
### **Domain methods**
#### **1)** 

#### **submit_for_verification(actor=None)**

**Purpose:** mark cert as awaiting validation.

**Preconditions:** must have minimum metadata (type, issuer, number or doc).

**Transition:** (new) → PENDING_VERIFICATION.

**Side effects:** emit company_cert.submitted.

#### **2)** 

#### **mark_verified(actor=None, verification_url=None)**

**Purpose:** certification is confirmed.

**Preconditions:** not revoked; not expired; must have evidence (doc or url).

**Transition:** PENDING_VERIFICATION → ACTIVE.

**Side effects:** set verified_at / verified_by if you add them; emit company_cert.verified.

#### **3)** 

#### **mark_revoked(reason, actor=None)**

**Purpose:** revoked by issuer or invalid.

**Preconditions:** none (idempotent).

**Transition:** ACTIVE/PENDING/EXPIRED → REVOKED.

**Side effects:** revoked_at + reason; emit company_cert.revoked.
#### **4)** 

#### **mark_expired(actor=None)**

**Purpose:** expiration lifecycle.

**Preconditions:** expiry_date exists and expiry_date < today OR manual override.

**Transition:** ACTIVE → EXPIRED.

**Side effects:** emit company_cert.expired.

**Typical implementation:** a scheduled job marks expired certs nightly.

#### **5)** 

#### **supersede(by_certification, actor=None)**

**Purpose:** keep history but mark older cert as no longer current when a new one exists.

**Preconditions:** by_certification must be same company + same type; by_certification must be ACTIVE.

**Transition:** ACTIVE/EXPIRED → SUPERSEDED.

**Side effects:** emit company_cert.superseded.

#### **6)** 

#### **update_metadata(...)**

**Purpose:** controlled edits to issuer/number/dates/notes.

**Preconditions:** if REVOKED maybe disallow changes; enterprise decision.

**Side effects:** emit company_cert.updated.
#### **7)** 

#### **attach_document(file, uploaded_by)**

#### **(if you add CompanyCertificationDocument)**

**Purpose:** store certificate scan; triggers OCR/extraction pipeline.

**Preconditions:** file type allowed; size under company max.

**Side effects:** create document record; emit company_cert.document_attached.

---

## **4) CompanyCertificationDocument — domain methods (strongly recommended)**

Even if not coded yet, it’s part of “enterprise ingestion”.
### **Enums**

- OCRStatus: PENDING, PROCESSING, COMPLETED, FAILED
    
- ExtractionStatus: PENDING, PROCESSING, COMPLETED, FAILED
    
### **Domain methods**

- mark_ocr_processing()
    
- mark_ocr_completed(extracted_text, language)
    
- mark_ocr_failed(error_code, error_message)
    
- mark_extraction_completed(payload)
    
- mark_extraction_failed(...)
    
This mirrors your DocumentVersion pipeline patterns, which is good.

---

# **Where you’ll “use” these methods (important for learning)**

- **Portal actions** call these methods through service-layer functions:
    
    - Invite user → create membership
        
    - Suspend user → membership.suspend()
        
    - Upload cert → cert.attach_document() + submit_for_verification()
        
    
- **Admin actions** call them too:
    
    - “Deactivate certification type”
        
    - “Mark verified/revoked”
        
    - “Transfer ownership”
        
    
- **Background workers**
    
    - expire certifications automatically
        
    - OCR/extract status transitions
        
    

---

If you want, next I’ll rewrite your current CompanyMembership and CompanyCertification **into state-based entities** (replace is_active with state, add timestamps/reasons) — **without coding** — just the final spec you implement.



# **CompanyCertificationDocument — Enterprise Design Specification**  

## **1. Purpose**

Represents a file-backed evidence document supporting a company certification (ISO, partnership, compliance, etc.).


This entity participates in:

- OCR pipeline
    
- Structured extraction pipeline
    
- Future chunking + embedding pipeline
    
- Audit and governance controls
    

It mirrors DocumentVersion pipeline patterns to maintain architectural consistency.

---

# **2. Field Specification**

## **A. Identity & Relationships**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Notes**|
|---|---|---|---|---|---|
|id|UUID (PK)|No|No|uuid4|Primary key|
|company|FK → Company|No|No|—|on_delete=PROTECT, indexed|
|certification|FK → CompanyCertification|No|No|—|on_delete=CASCADE, indexed|
|uploaded_by|FK → AUTH_USER_MODEL|Yes|Yes|—|on_delete=SET_NULL|
|uploaded_at|DateTime|No|No|auto_now_add|Immutable audit timestamp|

Invariant: certification.company_id must equal company_id.

---

## **B. File Metadata (Authoritative)**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Notes**|
|---|---|---|---|---|---|
|original_file_name|CharField(500)|No|No|—|Stored for audit/UI|
|storage_backend|CharField(30)|No|No|“minio”|Enum recommended|
|file_path|CharField(1200)|No|No|—|Bucket/key path|
|file_size|BigInteger|No|No|—|In bytes|
|file_hash|CharField(64)|No|No|—|SHA256 hex, indexed|
|mime_type|CharField(100)|No|No|—|application/pdf, image/png, etc|
|page_count|PositiveInteger|Yes|Yes|—|Optional metadata|

---

## **C. Business Metadata**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Notes**|
|---|---|---|---|---|---|
|document_date|DateField|Yes|Yes|—|Issue date if known|
|source_reference|CharField(200)|Yes|Yes|—|Official reference number|
|notes|TextField|Yes|Yes|—|Operator notes|

---

## **D. OCR Pipeline Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Notes**|
|---|---|---|---|---|---|
|ocr_status|CharField(20)|No|No|PENDING|Enum|
|ocr_started_at|DateTime|Yes|Yes|—||
|ocr_completed_at|DateTime|Yes|Yes|—||
|ocr_engine|CharField(50)|Yes|Yes|—|tesseract/paddleocr/etc|
|ocr_language|CharField(10)|Yes|Yes|—|ar/en/etc|
|extracted_text|TextField|Yes|Yes|—|OCR output|
|text_sha256|CharField(64)|Yes|Yes|—|Hash of extracted text|

---

## **E. Extraction Pipeline Fields**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Notes**|
|---|---|---|---|---|---|
|extraction_status|CharField(20)|No|No|PENDING|Enum|
|extraction_started_at|DateTime|Yes|Yes|—||
|extraction_completed_at|DateTime|Yes|Yes|—||
|extraction_payload|JSONField|Yes|Yes|—|Structured metadata|

---

## **F. Failure & Retry Control**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Notes**|
|---|---|---|---|---|---|
|attempt_count|PositiveSmallInteger|No|No|0|Increment per OCR attempt|
|last_error_stage|CharField(20)|Yes|Yes|—|OCR/EXTRACTION/INDEXING|
|last_error_code|CharField(50)|Yes|Yes|—|Stable error code|
|last_error_message|TextField|Yes|Yes|—|Human-readable|
|last_failed_at|DateTime|Yes|Yes|—||

---

## **G. Lifecycle / Governance**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Notes**|
|---|---|---|---|---|---|
|is_active|Boolean|No|No|True|For deprecation|
|is_deleted|Boolean|No|No|False|Soft delete|
|deleted_at|DateTime|Yes|Yes|—||
|deleted_by|FK → AUTH_USER_MODEL|Yes|Yes|—|on_delete=SET_NULL|

---

# **3. Enums**

## **OCRStatus**

- PENDING
    
- PROCESSING
    
- COMPLETED
    
- FAILED
    


## **ExtractionStatus**

- PENDING
    
- PROCESSING
    
- COMPLETED
    
- FAILED
    


## **ErrorStage (recommended)**

- OCR
    
- EXTRACTION
    
- INDEXING
    
- UNKNOWN
    

---

# **4. Constraints**

1. UniqueConstraint(certification, file_hash)
    
2. Enforce certification.company_id == company_id (domain invariant)
    

---

# **5. Recommended Indexes**

- Index(company, ocr_status)
    
- Index(company, extraction_status)
    
- Index(file_hash)
    
- Index(certification, is_active)
    
- Index(updated_at)
    

---

# **6. Domain Methods**

  

## **OCR State Machine**

  

mark_ocr_processing(actor)

- Allowed from: PENDING, FAILED
    
- Effects: set PROCESSING, set started_at, increment attempt_count, clear error
    

  

mark_ocr_completed(extracted_text, language, engine)

- Allowed from: PROCESSING
    
- Effects: set COMPLETED, set completed_at, store text, compute text hash, set extraction_status=PENDING
    

  

mark_ocr_failed(error_code, error_message)

- Allowed from: PROCESSING
    
- Effects: set FAILED, set error fields
    

---

## **Extraction State Machine**
 

mark_extraction_processing(actor)

- Allowed from: PENDING, FAILED
    
- Precondition: OCR must be COMPLETED
    
  

mark_extraction_completed(payload)

- Allowed from: PROCESSING
    
- Effects: store payload, set COMPLETED
      

mark_extraction_failed(error_code, error_message)

- Allowed from: PROCESSING
    

---

## **Governance**


deactivate(actor)

- Sets is_active=False
      

soft_delete(actor)

- Sets is_deleted=True and timestamps
    

---

This design is enterprise-ready and aligned with the existing DocumentVersion ingestion pattern.

