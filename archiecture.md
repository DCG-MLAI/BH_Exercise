# BH_Exercise: Technical Architecture & Implementation Guide

## 1. Repository Structure
BH_Exercise/
├── schema_catalog.yaml                          # Dataset metadata & sensitivity tags (INTERNAL, PII, PHI, 42_CFR_PART_2)
├── access_policies.yaml                         # Persona gates, allowed purposes, row predicates, column rules, k >= 11
├── access_slice.py                              # Zero-Trust PDP, DDL SQL view compiler, tokenizer, and JSONL audit logger
├── test.py                                      # Multi-session verification harness (Ventura 56, LA 19, statewide oversight, denials)
├── modify_db.py                                 # Utility toggling ENC-005 consent_status (REVOKED <-> ACTIVE)
├── requirements.txt                             # Pinned PyYAML dependency
├── audit_log.jsonl                              # Generated append-only decision and compiled DDL log
├── bh_exercise_local_architecture.drawio        # Draw.io diagram: Local prototype execution flow
├── bh_exercise_option1_lakeformation.drawio     # Draw.io diagram: Option 1 (AWS Lake Formation + Credential Vending)
├── bh_exercise_option2_opa_rest.drawio          # Draw.io diagram: Option 2 (Open Iceberg REST + OPA / Apache Ranger)
├── README.md                                    # One-page executive architectural brief
├── archiecture.md                               # Technical reference, masking rules, and quickstart guide
└── ai_transcript.md                             # Unedited prompt/session transcript
└── assignment.md                                # Unedited assignment instructions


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