- NOTE: Write Custom Exceptions 

**enterprise-grade + future-proof**, because it becomes the spine for: re-indexing, vector sync verification, per-chunk retries, auditability, and “impressive search”.


Below is the **final design** for DocumentChunk (fields table + constraints/indexes + enums + domain methods). This is designed to fit your existing pattern (Document → DocumentVersion immutable snapshot → chunks).

---

## **DocumentChunk**

### **Purpose**

Represents a **single addressable retrieval unit** derived from a DocumentVersion. It is the atomic unit for:

- Full-text search (optional, if you also want DB FTS by chunk)
    
- Embedding generation and vector DB upserts
    
- Re-indexing and version rebuilds
    
- Failure isolation (chunk-level retries without failing the entire version)
    
- Provenance: you can trace any model answer back to chunk + offsets + source file


---

## **Fields**

### **Core identity & lineage**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|id|UUID (PK)|No|No|uuid4||
|company|FK → companies.Company|No|Yes|—|denormalized from version; editable=False + blank=True|
|project|FK → projects.Project|No|Yes|—|denormalized from version; editable=False + blank=True|
|document|FK → documents.Document|No|Yes|—|denormalized from version; supports fast filtering|
|document_version|FK → documents.DocumentVersion|No|No|—|CASCADE|
|chunk_index|PositiveInteger|No|No|—|0..N per version|
|is_current|Boolean|No|No|True|optional: mark current chunks if you later keep historical chunk sets|

**Why denormalize company/project/document?**

Because you will query by company/project constantly (admin filters, dashboards, compliance). It also keeps the chunk table usable without heavy joins.

---

### **Chunk content & structure**

| **Field**      | **Type**        | **Null** | **Blank** | **Default**      | **Constraints / Notes**                                    |
| -------------- | --------------- | -------- | --------- | ---------------- | ---------------------------------------------------------- |
| text           | TextField       | No       | No        | —                | extracted chunk content                                    |
| language       | CharField(10)   | No       | No        | version.language | keep Arabic-first but multilingual                         |
| text_hash      | CharField(64)   | No       | No        | —                | sha256 of normalized chunk text (for idempotency / dedupe) |
| token_count    | PositiveInteger | Yes      | Yes       | —                | optional, helps budgeting + chunk sizing                   |
| char_start     | Integer         | Yes      | Yes       | —                | offset into version.extracted_text (if you keep it)        |
| char_end       | Integer         | Yes      | Yes       | —                | offset into version.extracted_text                         |
| page_start     | Integer         | Yes      | Yes       | —                | for PDFs/scans; page boundaries                            |
| page_end       | Integer         | Yes      | Yes       | —                |                                                            |
| section_path   | CharField(255)  | Yes      | Yes       | —                | e.g. “Chapter 2 > Section 3”; useful for docs/word         |
| source_locator | JSONField       | Yes      | Yes       | —                | flexible but bounded schema (page/row/col etc.)            |

**Excel/WhatsApp readiness:**

- Excel: store source_locator = {"sheet": "Sheet1", "range": "B4:D7"} or row/col addresses.
    
- WhatsApp: store {"chat_id": "...", "msg_id": "...", "timestamp": "...", "sender": "..."}
    
    This avoids forcing everything into a PDF-shaped model.


---

### **Embedding / Vector sync state**

Create a chunk-level state machine separate from DocumentVersion.embedding_status.

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|embedding_status|CharField(20)|No|No|PENDING|enum|
|embedding_model|CharField(80)|Yes|Yes|—|which embedding model was used|
|embedding_dim|PositiveInteger|Yes|Yes|—|dimensionality (e.g., 1536/3072 etc.)|
|vector_store|CharField(50)|Yes|Yes|—|e.g. azure_ai_search|
|vector_index|CharField(120)|Yes|Yes|—|index name|
|vector_id|CharField(255)|Yes|Yes|—|primary key in vector db|
|last_indexed_at|DateTime|Yes|Yes|—|for sync verification|
|index_attempts|PositiveInteger|No|No|0|retry counter|
|next_retry_at|DateTime|Yes|Yes|—|backoff schedule|
|embedding_error_code|CharField(80)|Yes|Yes|—|structured failure|
|embedding_error_message|TextField|Yes|Yes|—|human readable|

---

### **Search support (optional but “impressive”)**


If you want native Postgres FTS at chunk level:

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|search_vector_ar|SearchVectorField|Yes|Yes|—|GIN index|
|search_vector_en|SearchVectorField|Yes|Yes|—|GIN index|

If you don’t need it yet, skip these and rely on DocumentVersion.search_vector_*.

But chunk-level search is typically better for result precision.

---

### **Governance / lifecycle**

|**Field**|**Type**|**Null**|**Blank**|**Default**|**Constraints / Notes**|
|---|---|---|---|---|---|
|state|CharField(20)|No|No|ACTIVE|enum (ACTIVE/DELETED/ARCHIVED)|
|deleted_at|DateTime|Yes|Yes|—|soft delete|
|deleted_by|FK → User|Yes|Yes|—||
|created_at|DateTime|No|No|auto_now_add||
|updated_at|DateTime|No|No|auto_now||

---

## **Enums**

### **ChunkState**

- ACTIVE
    
- ARCHIVED
    
- DELETED

  
### **EmbeddingStatus**

- PENDING
    
- PROCESSING
    
- COMPLETED
    
- FAILED
    
- NOT_REQUIRED
    
- SKIPPED

  
(Use the same values as your DocumentVersion processing enum for consistency.)

---

## **Constraints**

1. Unique per version index
    
- (document_version, chunk_index) unique


2. Vector id uniqueness (optional but recommended once in production)
    
- (vector_store, vector_index, vector_id) unique
    
    This prevents accidental duplication in Azure AI Search.


2. Integrity policy constraints (enforced in domain/service layer)
    
- chunk.company == chunk.document_version.company
    
- chunk.project == chunk.document_version.project
    
- chunk.document == chunk.document_version.document

---

## **Indexes (enterprise useful)**

- (company)
    
- (project)
    
- (document)
    
- (document_version)
    
- (document_version, chunk_index) (also unique)
    
- (embedding_status)
    
- (last_indexed_at)
    
- (next_retry_at)
    
- GIN(search_vector_ar) if you add it
    
- GIN(search_vector_en) if you add it
    
- (text_hash) if you want dedupe reporting


---

## **Domain methods (your preferred format)**


#### **build_from_version(document_version, chunk_payloads, actor=None)**

Purpose: bulk-create chunks from extraction/chunking result.

Preconditions: document_version.chunk_status in {PROCESSING, PENDING} (policy), and version is not archived/deprecated.

Transition: creates N chunks; sets version.chunk_status → COMPLETED if all created.

Side effects: emits documents.chunking.completed + audit entry; schedules embeddings if policy says so.

  
#### **mark_embedding_processing(actor=None)**

Purpose: mark chunk as currently being embedded.

Preconditions: embedding_status in {PENDING, FAILED, SKIPPED} (policy).

Transition: → PROCESSING; clear error fields; increment attempt counter.

Side effects: emit documents.chunk.embedding.processing.


#### **mark_embedding_completed(vector_id, model, dim, indexed_at=None, actor=None)**

Purpose: record vector sync success for this chunk.

Preconditions: embedding_status == PROCESSING.

Transition: → COMPLETED; set vector metadata; set last_indexed_at.

Side effects: emit documents.chunk.embedding.completed.

  
#### **mark_embedding_failed(error_code, error_message, retry_at=None, actor=None)**

Purpose: record failure and optionally schedule retry.

Preconditions: embedding_status in {PROCESSING, PENDING}.

Transition: → FAILED; set error fields; set next_retry_at if retry.

Side effects: emit documents.chunk.embedding.failed; audit.

  
#### **soft_delete(actor=None, reason=None)**

Purpose: remove chunk from active retrieval without destroying history.

Preconditions: state == ACTIVE.

Transition: ACTIVE → DELETED; set deleted_at/by.

Side effects: emit documents.chunk.deleted; (policy) also delete from vector DB asynchronously.

  
#### **archive(actor=None)**

Purpose: freeze chunk from active retrieval but keep it.

Preconditions: state == ACTIVE.

Transition: ACTIVE → ARCHIVED.

Side effects: emit documents.chunk.archived.

---

## **Practical integration notes (so you don’t regret it later)**

1. Keep DocumentVersion.chunk_status as the “summary”
    
- It becomes: derived from chunks (e.g., COMPLETED when chunk_count > 0 and all chunks ACTIVE)
    
- But you still want the high-level status for admin list views.


2. Idempotency & re-index
    
- text_hash lets you detect re-chunking differences, compare sets, and avoid redundant embedding calls if unchanged.


3. Excel support
    
- In ingestion: convert Excel to structured text blocks (row headers + values) and store locators for precise citations.


4. WhatsApp support
    
- Treat each “message” or “day thread” as chunk payload; store sender/timestamp in locator.

---

When you finish updating your current models with the “status/timestamps/errors” changes, tell me whether you want **chunk-level FTS vectors** now or later. Either choice is fine—but it changes DBML and indexes.


Then, once you finalize, I will generate the **final DBML** for:

- Category / Tag / Document / DocumentVersion
    
- DocumentChunk
    
- m2m join tables



so it plugs cleanly into your ERD.
