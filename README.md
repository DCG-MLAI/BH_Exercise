# BH_Exercise: Declarative Zero-Trust Behavioral Health Data Slice

## What I built, and what I faked
- **Built:** A metadata-driven Zero-Trust ABAC engine (`access_slice.py`) decoupling column sensitivity tags (`schema_catalog.yaml`) from consumer access policies (`access_policies.yaml`). It enforces a fail-closed Policy Decision Point (`evaluate_zero_trust`), compiles least-privilege ephemeral SQL views (`compile_view_sql`) with county isolation (`county_code`), dynamic 42 CFR Part 2 consent gating (`consent_status = 'ACTIVE'`), `EMERGENCY_BREAK_GLASS` (§ 2.51) overrides, column projections (`CLEAR`, `TOKENIZE`, `SUPPRESS`, `STRIP`), small-cell suppression (`HAVING COUNT(*) >= 11`), DDL SQL-injection regex validation, and an immutable `audit_log.jsonl` trail. Includes an 8-session test suite (`test.py`) and a consent-state toggle utility (`modify_db.py`).
- **Faked:** Replaced production cloud infrastructure with local SQLite (`bht_demo.db`) seeded with 15 synthetic encounters across Ventura (`56`) and Los Angeles (`19`) counties, mocked IdP/OIDC claims as Python dictionaries, used a static byte salt (`SALT`) in place of AWS KMS, and wrote audit logs to a local `.jsonl` file rather than S3 Object Lock.

## What I deliberately cut, and why
- **Query-time PII hashing:** Replaced with write-time HMAC-SHA256 surrogate tokenization (`client_id_token`) during ingestion so downstream SQL views remain engine-portable and avoid per-query cryptographic CPU overhead.
- **UI/API gateway & OAuth token parsing:** Cut to keep the build focused on policy compilation, data minimization, and SQL enforcement rather than web framework boilerplate.
- **Granular consent scopes (e.g., separate Part 2 counseling notes vs. TPO sharing):** Modeled binary `ACTIVE` vs. `REVOKED`/`NONE` consent to prove dynamic row exclusion cleanly within a compact dataset, deferring multi-scope consent registries to production.

## Three decisions I would take to an architecture review
1. **Declarative Metadata + Policy Compiler over Hardcoded Views:** Separating classification tags from persona rules allows policy updates (such as revealing `PHI` ICD-10 codes to county ops while keeping `42_CFR_PART_2` notes `NULL`) via YAML/CI-CD without code changes or schema migrations.
2. **Write-Time Surrogate Tokenization (`client_id_token`):** Pre-computing deterministic salted HMAC tokens at Bronze-to-Silver ingestion enables longitudinal cohort linkage (`tok_...`) for county analysts without exposing raw PII or relying on database-specific UDFs.
3. **Fail-Closed Gate + Dual-Layer DDL Injection Defense:** Because SQL `CREATE VIEW` DDL does not support bind parameters (`?`), session attributes (`county_code`) are regex-validated both in `evaluate_zero_trust()` and inside `compile_view_sql()` before DDL interpolation, preventing `OR '1'='1` lateral bypasses.

## What breaks first when this becomes multi-tenant and real
- **SQLite concurrency and static salt management:** SQLite file-level write locking and local `DROP VIEW / CREATE VIEW` DDL execution fail under concurrent multi-county queries; production requires Iceberg/Snowflake/Redshift dynamic row-access policies and AWS KMS-backed per-tenant envelope keys with rotation.
- **Static `county_code` identity claims & consent latency:** Self-asserted session dictionaries must be replaced by signed IdP JWTs (`county_code`, `purpose_of_use`, `dua_id`), and batch consent flags must become event-driven (CDC/Kafka) so a patient revoking Part 2 consent in an EHR propagates within seconds—including invalidating cached query results.
- **Cross-county care handoffs:** Strict `HOME_COUNTY_ONLY` filtering blocks legitimate Continuum of Care (CoC) or multi-county referrals unless extended with explicit referral-grant tables or cross-county care-team predicates.

## Pre-mortem: the likeliest reason this platform is unusable in year three
- **Tag-and-Policy Drift Leading to "Compliance Gridlock":** Upstream EHR and county feeds evolve faster than `schema_catalog.yaml` governance. New clinical or free-text columns land untagged or misclassified—either silently leaking Part 2 SUD indicators into general PHI fields or triggering fail-closed `SUPPRESS` defaults everywhere—until analysts abandon the governed views and request raw data extracts. Preventing this requires automated schema-drift gates in CI/CD, NLP/PII scanning at Bronze ingestion, and automated policy regression tests on every catalog PR.

## One thing I am probably wrong about
- **Assuming SQL views are the right enforcement boundary for every consumer:** Dynamic SQL views work cleanly for BI and SQL analysts, but in year three, ML pipelines, FHIR APIs, and care-coordination apps will likely need attribute-based access control (ABAC) enforced lower at the storage/catalog layer (e.g., Lake Formation LF-Tags / Iceberg row-level filters) plus differential privacy or synthetic cohorts for statewide analytics where static `k >= 11` suppression is vulnerable to differencing attacks across overlapping time windows.


## APPENDIX

## 0. Folder Structure
BH_Exercise/
├── schema_catalog.yaml      # Dataset metadata & sensitivity tags (INTERNAL, PII, PHI, 42_CFR_PART_2)
├── access_policies.yaml     # Persona gates, allowed purposes, row predicates, column rules, k >= 11
├── access_slice.py          # Zero-Trust PDP, DDL SQL view compiler, tokenizer, and JSONL audit logger
├── test.py                  # 6-session verification harness (Ventura 56, LA 19, statewide oversight, denials)
├── modify_db.py             # Utility toggling ENC-005 consent_status (REVOKED <-> ACTIVE)
├── requirements.txt         # Pinned PyYAML dependency
├── audit_log.jsonl          # Generated append-only decision and compiled DDL log
├── README.md                # One-page architectural brief (below)
└── ai_transcript.md         # Unedited prompt/session transcript

## 1. Purpose & Architectural Objective
This repository demonstrates a declarative, Zero-Trust data governance engine designed for California Behavioral Health Transformation (Prop 1 / BHSA) encounter data. By separating data classification metadata (`schema_catalog.yaml`) from consumer access policies (`access_policies.yaml`), the compiler dynamically generates least-privilege SQL views and an immutable audit log without hardcoding column names or business logic.

## 2. Repository Structure
- `schema_catalog.yaml`: Declares the `bht_encounters` dataset schema, sensitivity tags (`INTERNAL`, `PII`, `PHI`, `42_CFR_PART_2`), and pre-computed write-time token mappings.
- `access_policies.yaml`: Defines Zero-Trust posture gates (MFA, HIPAA training, DUA), allowed purposes (including 42 CFR § 2.51 medical emergency overrides), jurisdictional row predicates (`HOME_COUNTY_ONLY` vs. `ALL_COUNTIES`), statutory consent rules, column-level projections, and small-cell aggregation thresholds (`k >= 11`).
- `access_slice.py`: Core governance library—seeds and connects to a persistent SQLite database (`bht_demo.db`, excluded from version control), validates session posture and `county_code` format fail-closed, compiles ephemeral per-session SQL views with DDL SQL injection guards, renders aligned ASCII tables, and appends audit events.
- `test.py`: Verification harness executing end-to-end persona, consent toggle, emergency break-the-glass, and negative SQL injection test scenarios across Ventura County (`56`), Los Angeles County (`19`), and statewide oversight views.
- `modify_db.py`: State-mutation utility that toggles `ENC-005` (`Elena Gomez`) between `REVOKED` and `ACTIVE` consent to verify real-time view enforcement across executions.
- `audit_log.jsonl`: Immutable JSON Lines log capturing every `GRANT` and `DENY` decision alongside the exact compiled SQL DDL and emergency disclosure accounting.
- `ai_transcript.md`: Unedited design and implementation session transcript.
- `requirements.txt`: Pinned Python 3.13 dependency manifest (`PyYAML`).

## 3. Zero-Trust Control Layers
1. **Fail-Closed Policy Decision Point (`evaluate_zero_trust`):** Denies access immediately unless MFA, HIPAA attestation, approved purpose of use, required Data Use Agreements (DUAs), and valid `county_code` posture rules are verified.
2. **Vertical & Horizontal Data Minimization (`compile_view_sql`):** VERTICAL: Projects columns as `CLEAR`, `TOKENIZE` (salted HMAC-SHA256 surrogate key), `SUPPRESS` (`NULL`), or `STRIP` (omitted); HORIZONTAL: Limits rows to validated jurisdictional (`county_code`) and 42 CFR Part 2 consent compliance (`consent_status = 'ACTIVE'`), with an auditable `EMERGENCY_BREAK_GLASS` override restricted to authorized clinical roles.
3. **County Code Validation & Jurisdictional Isolation:** Because SQL `CREATE VIEW` DDL does not accept bind parameters (`?`), `county_code` is enforced across three safeguards:
   - **Format & Scope Gate (`evaluate_zero_trust`):** Rejects any session where `county_code` does not match `^(ALL|[0-9]{2})$`, and blocks `HOME_COUNTY_ONLY` personas from requesting `county_code = 'ALL'`.
   - **Row-Level Predicate Injection (`compile_view_sql`):** Personas scoped to `HOME_COUNTY_ONLY` (e.g., `county_outreach_ops` in Ventura `56` or Los Angeles `19`) receive an injected `WHERE county_code = '<code >'` predicate, preventing cross-county lateral access; `ALL_COUNTIES` personas (`care_coordinator`, `program_oversight_analyst`) omit the county filter.
   - **Compiler DDL Guard (`compile_view_sql`):** Re-validates `re.fullmatch(r"[0-9]{2}", county)` directly inside the SQL compiler prior to string interpolation so malformed or injectable values (e.g., `"56' OR '1'='1"`) raise a `ValueError` even if the compiler is invoked independently of the PDP.
4. **Small-Cell Suppression:** Enforces `HAVING COUNT(*) >= 11` on statewide aggregate views to prevent cohort re-identification on groups with fewer than 11 encounters.
5. **Ephemeral Views & Continuous Auditing:** Creates views in real time to prevent raw access to underlying base tables (`vw_<user_id>_<persona>`); logs all decisions, `county_code` context, and DDL statements to `audit_log.jsonl`.

## 4. Persona Access Matrix
| Persona | Allowed Purposes | Jurisdiction | Consent Gate | PII | PHI / 42 CFR Part 2 | Output Mode |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `care_coordinator` | `CARE_COORDINATION`, `EMERGENCY_BREAK_GLASS` | Statewide (`ALL_COUNTIES`) | `ACTIVE` only (bypassed in § 2.51 emergency) | `CLEAR` | `CLEAR` | Row-level |
| `county_outreach_ops` | `COUNTY_OPERATIONS` | Home county (`HOME_COUNTY_ONLY`) | All outcomes | `TOKENIZE` | `SUPPRESS` (`NULL`) | Row-level |
| `program_oversight_analyst` | `PROGRAM_OVERSIGHT` | Statewide (`ALL_COUNTIES`, DUA) | All outcomes | `STRIP` | `STRIP` | Aggregate (`k >= 11`) |

## 5. Quickstart & Verification
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python test.py
python modify_db.py   # Toggles ENC-005 consent_status (REVOKED <-> ACTIVE)
python test.py        # Verifies dynamic view update in care_coordinator output


## 6. Production Cloud Mapping (AWS / Enterprise Scale)
#In production, schema_catalog.yaml maps to AWS Glue Data Catalog tags and Lake Formation LF-Tags, write-time tokenization runs during Bronze-to-Silver ingestion via AWS KMS-backed keys, access_slice.py compiles Lake Formation row/cell filters or Redshift/Snowflake dynamic views, and audit_log.jsonl streams to AWS CloudTrail and immutable S3 Object Lock storage.