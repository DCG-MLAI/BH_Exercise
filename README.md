# BH_Exercise: Declarative Zero-Trust Behavioral Health Data Slice

## What I built, and what I faked
- **Built:** A metadata-driven Zero-Trust ABAC engine (`access_slice.py`) decoupling column sensitivity tags (`schema_catalog.yaml`) from consumer access rules (`access_policies.yaml`). It enforces a fail-closed Policy Decision Point (`evaluate_zero_trust`), compiles least-privilege ephemeral SQL views (`compile_view_sql`) with county isolation (`county_code`), dynamic 42 CFR Part 2 consent gating (`consent_status = 'ACTIVE'`), `EMERGENCY_BREAK_GLASS` (§ 2.51) overrides, column projections (`CLEAR`, `TOKENIZE`, `SUPPRESS`, `STRIP`), small-cell suppression (`HAVING COUNT(*) >= 11`), DDL SQL-injection regex validation, and an immutable `audit_log.jsonl` trail. Includes an 8-session verification harness (`test.py`) and a consent-state toggle utility (`modify_db.py`).
- **Faked:** Replaced production cloud infrastructure with unencrypted local SQLite (`bht_demo.db`) seeded with 15 synthetic encounters across Ventura (`56`) and Los Angeles (`19`) counties, mocked IdP/OIDC authentication claims as self-asserted Python dictionaries, used a static byte salt (`SALT`) in place of AWS KMS envelope keys, and wrote audit logs to a local `.jsonl` file rather than S3 Object Lock.

## What I deliberately cut, and why
- **Identity Provider (IdP) authentication & OAuth token verification:** Stubbed session claims as Python dictionaries to focus the one-hour build on policy compilation, data minimization, and SQL enforcement rather than OIDC middleware boilerplate.
- **At-rest KMS encryption & key rotation:** Deferred AWS KMS envelope encryption and key-version rotation (`token_key_version`) to production so the local prototype runs zero-dependency on SQLite.
- **Granular consent scopes (e.g., separate Part 2 counseling notes vs. TPO sharing):** Modeled binary `ACTIVE` vs. `REVOKED`/`NONE` consent to demonstrate dynamic row exclusion cleanly within a compact dataset, deferring multi-scope consent registries to production.

## Three decisions I would take to an architecture review
1. **Design Principles, Write-Once Tokenization & Defense-in-Depth Invariants:**
   - **Write-Time PII Tokenization (Compute Once, Read Many):** Hash/tokenize PII (`client_id` $\rightarrow$ `client_id_token`) once during Bronze-to-Silver ingestion rather than at query time—eliminating repetitive per-query CPU overhead, lowering cryptographic compute costs at petabyte scale, accelerating query response times, and ensuring engine portability without custom hashing UDFs.
   - **Declarative Metadata & Encryption:** Decouple data classification (`schema_catalog.yaml`) from consumer policy (`access_policies.yaml`) via a dynamic SQL compiler (`compile_view_sql`), paired with end-to-end encryption (TLS 1.3 in transit, KMS envelope encryption and Format-Preserving Encryption at rest), a fail-closed Policy Decision Point (`evaluate_zero_trust`), and dual-layer regex validation to block DDL SQL injection (`OR '1'='1`).
2. **Single-Ruleset Petabyte Scaling (Option 1 vs. Option 2):** Translate local SQLite onto open **S3 Apache Iceberg** tables (partitioned by `county_code` and `service_date`) with **Confluent Kafka CDC** consent sync and a single AWS ABAC control plane that avoids duplicating UDFs across Athena, Databricks, and Snowflake:
   - **Option 1 (Recommended Default):** **AWS Lake Formation LF-Tags + Iceberg REST FGAC Credential Vending**—100% serverless, zero per-query middleware cost, and automatic policy inheritance for new tables, paired with write-time tokenized/FPE columns.
   - **Option 2 (Real-Time API & In-Place Masking Alternative):** **Open Iceberg REST Proxy (Polaris/Lakekeeper) + Open Policy Agent (OPA)**—selected if DHCS mandates synchronous query-time calls to an external CalHHS DxF Consent API or dynamic in-place cell redaction.
3. **Regulatory-to-Configuration Traceability Gate (SIMM 5310-C / SSP / 42 CFR Part 2):** Embed statutory control tags directly into YAML metadata, require Privacy Officer + Architect PR approvals via GitOps branch protection, and execute automated negative regression tests (`test.py`) in CI/CD to generate continuous audit evidence for SIMM 5310-C privacy assessments and federal APD reviews.

## What breaks first when this becomes multi-tenant and real
- **Lack of cryptographic authentication:** Session dictionaries currently trust self-asserted `user_id`, `county_code`, and `mfa_verified` attributes; across 58 counties, unverified claims allow lateral spoofing and must be replaced with cryptographically signed IdP OIDC JWTs and IAM session tags.
- **Single-node SQLite scalability & per-session DDL churn:** SQLite file-level write locking and runtime `DROP VIEW / CREATE VIEW` execution fail under concurrent petabyte-scale queries; production requires partitioned S3 Iceberg tables with pre-compiled Lake Formation / Iceberg REST filters and KMS key rotation.
- **Uncontrolled & unaudited YAML policy changes:** Local YAML files lack approval workflows or immutable change logs; multi-tenant production requires GitOps change controls (mandatory Privacy Officer sign-off, automated CI/CD policy tests, and immutable Git/CloudTrail audit trails linking every policy version to the queries it governed).

## Pre-mortem: the likeliest reason this platform is unusable in year three
- **Unremediated POC Architecture Debt ("The Prototype That Became Production"):** Because this slice was built as a local proof-of-concept—lacking real IdP authentication, at-rest/in-transit KMS encryption, horizontal petabyte storage scaling, and GitOps change controls—rushing it into multi-county service without replacing those stubbed foundations would render it unusable by year three. Specifically, SQLite locking and unpartitioned scans would collapse under statewide query concurrency, self-asserted session attributes and unencrypted local storage would fail SIMM 5310-C and federal APD security audits, and ad-hoc edits to YAML compliance rules without automated schema-drift gates would cause either silent Part 2 leaks or total analyst lockout.

## One thing I am probably wrong about
- **Assuming SQL views are the right enforcement boundary for every consumer:** Dynamic SQL views work cleanly for BI and SQL analysts, but in year three, ML pipelines, FHIR APIs, and care-coordination apps will likely need attribute-based access control (ABAC) enforced lower at the storage/catalog layer (Lake Formation LF-Tags / Iceberg credential vending) plus differential privacy or synthetic cohorts for statewide analytics where static `k >= 11` suppression is vulnerable to differencing attacks across overlapping time windows.


## APPENDIX

## 1. Repository Structure
BH_Exercise/
├── schema_catalog.yaml      # Dataset metadata & sensitivity tags (INTERNAL, PII, PHI, 42_CFR_PART_2)
├── access_policies.yaml     # Persona gates, allowed purposes, row predicates, column rules, k >= 11
├── access_slice.py          # Zero-Trust PDP, DDL SQL view compiler, tokenizer, and JSONL audit logger
├── test.py                  # Mutli-session verification harness (Ventura 56, LA 19, statewide oversight, denials)
├── modify_db.py             # Utility toggling ENC-005 consent_status (REVOKED <-> ACTIVE)
├── requirements.txt         # Pinned PyYAML dependency
├── audit_log.jsonl          # Generated append-only decision and compiled DDL log
├── README.md                # One-page architectural brief (below)
└── ai_transcript.md         # Unedited prompt/session transcript

## 2. Masking Rules
- CLEAR: Projects the raw, unmodified column value directly (SELECT client_name). Used when the consumer's role and purpose satisfy HIPAA minimum-necessary and consent requirements (such as a care_coordinator treating a consented client).
- TOKENIZE: Replaces the raw identifier with its pre-computed, write-time salted HMAC-SHA256 surrogate key (SELECT client_id_token AS client_id), producing a deterministic tok_... value. Allows analysts (such as county_outreach_ops) to link encounters longitudinally across visits for the same person without revealing their real identity.
- SUPPRESS: Keeps the column in the view's schema signature but masks every cell value with NULL (SELECT NULL AS diagnosis_icd10). Protects sensitive PHI and 42 CFR Part 2 fields while preserving a consistent table schema so downstream BI tools and shared SQL queries do not break due to missing columns.
- STRIP: Completely omits the column from the SELECT projection list so it does not exist in the resulting view at all. Used for AGGREGATE_ONLY rollups (such as program_oversight_analyst) where row-level identifiers and clinical fields have no business purpose.

## 3. Zero-Trust Control Layers
1. **Fail-Closed Policy Decision Point (`evaluate_zero_trust`):** Denies access immediately unless MFA, HIPAA attestation, approved purpose of use, required Data Use Agreements (DUAs), and valid `county_code` posture rules are verified.
2. **Vertical & Horizontal Data Minimization (`compile_view_sql`):** VERTICAL: Projects columns as `CLEAR`, `TOKENIZE` (salted HMAC-SHA256 surrogate key), `SUPPRESS` (`NULL`), or `STRIP` (omitted); HORIZONTAL: Limits rows to validated jurisdictional (`county_code`) and 42 CFR Part 2 consent compliance (`consent_status = 'ACTIVE'`), with an auditable `EMERGENCY_BREAK_GLASS` override restricted to authorized clinical roles.
3. **County Code Validation & Jurisdictional Isolation:** Because SQL `CREATE VIEW` DDL does not accept bind parameters (`?`), `county_code` is enforced across three safeguards:
   - **Format & Scope Gate (`evaluate_zero_trust`):** Rejects any session where `county_code` does not match `^(ALL|[0-9]{2})$`, and blocks `HOME_COUNTY_ONLY` personas from requesting `county_code = 'ALL'`.
   - **Row-Level Predicate Injection (`compile_view_sql`):** Personas scoped to `HOME_COUNTY_ONLY` (e.g., `county_outreach_ops` in Ventura `56` or Los Angeles `19`) receive an injected `WHERE county_code = '<code >'` predicate, preventing cross-county lateral access; `ALL_COUNTIES` personas (`care_coordinator`, `program_oversight_analyst`) omit the county filter.
   - **Compiler DDL Guard (`compile_view_sql`):** Re-validates `re.fullmatch(r"[0-9]{2}", county)` directly inside the SQL compiler prior to string interpolation so malformed or injectable values (e.g., `"56' OR '1'='1"`) raise a `ValueError` even if the compiler is invoked independently of the PDP.
4. **Small-Cell Suppression:** Enforces `HAVING COUNT(*) >= 11` on statewide aggregate views to prevent cohort re-identification on groups with fewer than 11 encounters.
5. **Ephemeral Views & Continuous Auditing:** Creates views in real time to prevent raw access to underlying base tables (`vw_<user_id>_<persona>`); logs all decisions, `county_code` context, and DDL statements to `audit_log.jsonl`.

## 4. Quickstart & Verification
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python test.py
python modify_db.py   # Toggles ENC-005 consent_status (REVOKED <-> ACTIVE)
python test.py        # Verifies dynamic view update in care_coordinator output
```

## 5. Production Cloud Mapping (AWS / Enterprise Scale)
- In production, schema_catalog.yaml maps to AWS Glue Data Catalog tags and Lake Formation LF-Tags, write-time tokenization runs during Bronze-to-Silver ingestion via AWS KMS-backed keys, access_slice.py compiles Lake Formation row/cell filters or Redshift/Snowflake dynamic views, and audit_log.jsonl streams to AWS CloudTrail and immutable S3 Object Lock storage.