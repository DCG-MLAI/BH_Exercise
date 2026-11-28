# BH_Exercise: Declarative Zero-Trust Data Access Slice

## 1. Purpose & Architectural Objective
This repository demonstrates a declarative, Zero-Trust data governance engine designed for California Behavioral Health Transformation (Prop 1 / BHSA) encounter data. By separating data classification metadata (`schema_catalog.yaml`) from consumer access policies (`access_policies.yaml`), the compiler dynamically generates least-privilege SQL views and an immutable audit log without hardcoding column names or business logic.

## 2. Repository Structure
* `schema_catalog.yaml`: Declares the `bht_encounters` dataset schema, sensitivity tags (`INTERNAL`, `PII`, `PHI`, `42_CFR_PART_2`), and pre-computed write-time token mappings.
* `access_policies.yaml`: Defines Zero-Trust posture gates (MFA, HIPAA training, DUA), jurisdictional row predicates, statutory consent rules, column-level projections, and small-cell aggregation thresholds (`k >= 11`).
* `access_slice.py`: Seeds an in-memory SQLite database with 15 synthetic records, evaluates session posture fail-closed, compiles ephemeral per-session SQL views, and appends audit events.
* `audit_log.jsonl`: Immutable JSON Lines log capturing every `GRANT` and `DENY` decision alongside the exact compiled SQL DDL.
* `requirements.txt`: Pinned Python 3.13 dependency manifest (`PyYAML`).

## 3. Zero-Trust Control Layers
1. **Fail-Closed Policy Decision Point (`evaluate_zero_trust`):** Denies access immediately unless MFA, HIPAA attestation, approved purpose of use, and required Data Use Agreements (DUAs) are verified.
2. **Vertical & Horizontal Data Minimization (`compile_view_sql`):** Projects columns as `CLEAR`, `TOKENIZE` (salted HMAC-SHA256 surrogate key), `SUPPRESS` (`NULL`), or `STRIP` (omitted), while injecting jurisdictional (`county_code`) and 42 CFR Part 2 consent (`consent_status = 'ACTIVE'`) predicates.
3. **Small-Cell Suppression:** Enforces `HAVING COUNT(*) >= 11` on statewide aggregate views to prevent cohort re-identification.
4. **Ephemeral Views & Continuous Auditing:** Isolates the underlying base table behind session-scoped views (`vw_<user_id>_<persona>`) and logs all decisions to `audit_log.jsonl`.

## 4. Persona Access Matrix
| Persona | Purpose | Jurisdiction | Consent Gate | PII | PHI / 42 CFR Part 2 | Output Mode |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `care_coordinator` | `CARE_COORDINATION` | Statewide | `ACTIVE` only | `CLEAR` | `CLEAR` | Row-level |
| `county_outreach_ops` | `COUNTY_OPERATIONS` | Home county | All outcomes | `TOKENIZE` | `SUPPRESS` (`NULL`) | Row-level |
| `program_oversight_analyst` | `PROGRAM_OVERSIGHT` | Statewide (DUA) | All outcomes | `STRIP` | `STRIP` | Aggregate (`k >= 11`) |

## 5. Quickstart & Verification
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python access_slice.py