# BH_Exercise: Declarative Zero-Trust Behavioral Health Data Slice

## What I built, and what I faked
- **Built:** Modular, metadata-driven Zero-Trust ABAC engine which decouples column sensitivity tags (`schema_catalog.yaml`) from consumer access rules (`access_policies.yaml`). The engine first enforces a fail-closed Policy Decision Point (`evaluate_zero_trust`), and then if permitted, dynamically compiles least-privilege ephemeral SQL views (`access_slice.py`/`compile_view_sql`) with 
1. Horizontal county isolation (`county_code`) and 42 CFR Part 2 consent gating (`consent_status = 'ACTIVE'`).
2. Vertical separate PII & PHI treatment (`CLEAR`, `TOKENIZE`, `SUPPRESS`, `STRIP`), and small-volume SIMM 5310-C suppression (`HAVING COUNT(*) >= 11`) for summarization.  
3. `EMERGENCY_BREAK_GLASS` (§ 2.51) overrides, DDL SQL-injection regex validation, and an immutable `audit_log.jsonl` logging. 

For testing, I included a multi-use Scase verification harness (`test.py`) and a consent-state toggle utility (`modify_db.py`) to illustrate changes in consent on results. 
*Please see the bh_exercies_local_archiecture.drawio illustration and architecture.md details for more information.*

- **Faked:** 
1. Replaced production cloud infrastructure with unencrypted local SQLite (`bht_demo.db`) 
2. Seeded with 15 synthetic encounters across Ventura (`56`) and Los Angeles (`19`) counties
3. Mocked IdP/OIDC authentication 
4. Used a static byte salt (`SALT`) in place of AWS KMS envelope keys
5. Wrote audit logs to a local `.jsonl` file rather than S3 Object Lock.  

## What I deliberately cut, and why
- **Identity Provider (IdP) authentication & OAuth token verification:** Stubbed session claims as Python dictionaries to focus the one-hour build on policy compilation, data minimization, and SQL enforcement rather than OIDC middleware boilerplate.
- **At-rest KMS encryption & key rotation:** Deferred AWS KMS envelope encryption and key-version rotation (`token_key_version`) to production so the local prototype runs zero-dependency on SQLite.
- **Granular consent scopes (e.g., separate Part 2 counseling notes vs. TPO sharing):** Modeled binary `ACTIVE` vs. `REVOKED`/`NONE` consent to demonstrate dynamic row exclusion cleanly within a compact dataset, deferring multi-scope consent registries to production.
- **ICD-n Dictionaries:** Labeled dx codes as SUD using a sud_treatment_flag to remove cross version complexity.

## Three decisions I would take to an architecture review 
1. **Design Principles:**  
   - **Write-Time PII Tokenization (Compute Once, Read Many):** Hash/tokenize PII (`client_id` $\rightarrow$ `client_id_token`) once during Bronze-to-Silver ingestion rather than at query time—eliminating repetitive per-query CPU overhead, lowering cryptographic compute costs at petabyte scale, accelerating query response times, and ensuring engine portability without custom hashing UDFs.
   - **Declarative Metadata & Encryption:** Decouple data classification (`schema_catalog.yaml`) from consumer policy (`access_policies.yaml`) via a dynamic SQL compiler (`compile_view_sql`), paired with end-to-end encryption (TLS 1.3 in transit, KMS envelope encryption and Format-Preserving Encryption at rest), a fail-closed Policy Decision Point (`evaluate_zero_trust`), and dual-layer regex validation to block DDL SQL injection (`OR '1'='1`).
2. **Single-Ruleset Petabyte Scaling (Option 1 vs. Option 2):** 
Translate local SQLite onto open **S3 Apache Iceberg** tables (partitioned by `county_code` and `service_date`) with **Confluent Kafka CDC** consent sync and a single AWS ABAC control plane that avoids duplicating UDFs across Athena, Databricks, and Snowflake.
*Please see bh_exercise_option1_lakeformation.drawio and bh_exercise_option2_opa_rest.drawio*
   - **Option 1 (Recommended):** **AWS Lake Formation LF-Tags + Iceberg REST FGAC Credential Vending**—100% serverless, zero per-query middleware cost, and automatic policy inheritance for new tables, paired with write-time tokenized/FPE columns.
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