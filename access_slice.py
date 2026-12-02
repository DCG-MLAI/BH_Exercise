import hashlib
import hmac
import json
import os
import re
import sqlite3
from datetime import datetime, timezone
import yaml

SALT = b"dhcs-bronze-ingestion-salt-2026"
DEFAULT_DB_PATH = "bht_demo.db"
VALID_COUNTY_PATTERN = re.compile(r"^(ALL|[0-9]{2})$")


def tokenize_pii(raw_value: str) -> str:
    """
    Generate a deterministic, 12-character salted HMAC-SHA256 surrogate token (`tok_...`)
    from a raw client identifier.

    Simulates write-time tokenization during Bronze-to-Silver ingestion so downstream views
    can expose a linkable key (`client_id_token`) for longitudinal cohort analysis without
    exposing raw PII or computing cryptographic hashes at query time.
    """
    return "tok_" + hmac.new(SALT, raw_value.encode("utf-8"), hashlib.sha256).hexdigest()[:12]


def load_configs() -> tuple[dict, dict]:
    """
    Open `schema_catalog.yaml` and `access_policies.yaml` and parse them into native
    Python dictionaries using `yaml.safe_load`.

    Decouples dataset sensitivity metadata from consumer ABAC policies so governance rules
    can be updated via configuration without modifying application code.
    """
    with open("schema_catalog.yaml", "r", encoding="utf-8") as f:
        schema = yaml.safe_load(f)
    with open("access_policies.yaml", "r", encoding="utf-8") as f:
        policies = yaml.safe_load(f)
    return schema, policies


def print_table(rows: list[dict], max_rows: int | None = None, indent: str = "          "):
    """
    Format and print a list of row dictionaries as an aligned ASCII table with optional
    row truncation and left indentation.

    Provides readable console verification of governed query outputs across different
    consumer personas.
    """
    if not rows:
        print(f"{indent}(0 rows)")
        return

    display_rows = rows[:max_rows] if max_rows else rows
    headers = list(display_rows[0].keys())
    col_widths = {
        h: max(len(str(h)), *(len(str(r.get(h, ""))) for r in display_rows))
        for h in headers
    }

    header_line = " | ".join(str(h).ljust(col_widths[h]) for h in headers)
    sep_line = "-+-".join("-" * col_widths[h] for h in headers)

    print(f"{indent}{header_line}")
    print(f"{indent}{sep_line}")
    for r in display_rows:
        row_line = " | ".join(str(r.get(h, "")).ljust(col_widths[h]) for h in headers)
        print(f"{indent}{row_line}")

    if max_rows and len(rows) > max_rows:
        print(f"{indent}... ({len(rows) - max_rows} more rows)")


def seed_database(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """
    Create or reset the persistent SQLite database (`bht_demo.db`), build the
    `bht_encounters` table, and insert 15 synthetic behavioral health records spanning
    Ventura County (`56`) and Los Angeles County (`19`), calling `tokenize_pii` on each
    `client_id` during insertion.

    Provides a self-contained synthetic Silver dataset covering active consent, revoked
    consent, missing consent, and failed outreach scenarios across separate runs.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("DROP TABLE IF EXISTS bht_encounters;")
    cur.execute("""
        CREATE TABLE bht_encounters (
            encounter_id TEXT PRIMARY KEY,
            county_code TEXT,
            service_date TEXT,
            outreach_outcome TEXT,
            consent_status TEXT,
            client_id TEXT,
            client_id_token TEXT,
            client_name TEXT,
            diagnosis_icd10 TEXT,
            sud_treatment_flag INTEGER,
            sud_clinical_note TEXT
        )
    """)

    raw_rows = [
        ("ENC-001", "56", "2026-11-01", "ENGAGED_CONSENTED", "ACTIVE", "CL-1001", "Alice Vance", "F32.9", 1, "SUD outpatient intake completed"),
        ("ENC-002", "56", "2026-11-02", "ENGAGED_CONSENTED", "ACTIVE", "CL-1002", "Brian Soto", "F41.1", 0, "General anxiety follow-up"),
        ("ENC-003", "56", "2026-11-03", "ENGAGED_NO_CONSENT", "NONE", "CL-1003", "Carla Ruiz", "F10.20", 1, "Declined cross-agency SUD release"),
        ("ENC-004", "56", "2026-11-04", "FAILED_OUTREACH", "NONE", "CL-1004", "David Kim", "Z59.0", 0, "Street outreach - client declined engagement"),
        ("ENC-005", "56", "2026-11-05", "ENGAGED_CONSENTED", "REVOKED", "CL-1005", "Elena Gomez", "F11.20", 1, "Patient revoked Part 2 consent on 2026-11-05"),
        ("ENC-006", "19", "2026-11-06", "ENGAGED_CONSENTED", "ACTIVE", "CL-2001", "Frank Miller", "F20.9", 0, "LA County housing navigation"),
        ("ENC-007", "19", "2026-11-07", "FAILED_OUTREACH", "NONE", "CL-2002", "Grace Lee", "Z59.0", 0, "LA County mobile team - unable to locate"),
        ("ENC-008", "56", "2026-11-08", "ENGAGED_CONSENTED", "ACTIVE", "CL-1006", "Henry Cho", "F33.1", 0, "Care plan review"),
        ("ENC-009", "56", "2026-11-09", "ENGAGED_CONSENTED", "ACTIVE", "CL-1007", "Iris Patel", "F43.10", 0, "Trauma counseling"),
        ("ENC-010", "56", "2026-11-10", "ENGAGED_CONSENTED", "ACTIVE", "CL-1008", "Jack Ross", "F10.10", 1, "SUD peer support"),
        ("ENC-011", "56", "2026-11-11", "ENGAGED_CONSENTED", "ACTIVE", "CL-1009", "Kara Lin", "F31.9", 0, "Medication check"),
        ("ENC-012", "56", "2026-11-12", "ENGAGED_CONSENTED", "ACTIVE", "CL-1010", "Liam West", "F41.9", 0, "Therapy session"),
        ("ENC-013", "56", "2026-11-13", "ENGAGED_CONSENTED", "ACTIVE", "CL-1011", "Maya Diaz", "F32.1", 0, "Wellness check"),
        ("ENC-014", "56", "2026-11-14", "ENGAGED_CONSENTED", "ACTIVE", "CL-1012", "Noah Bell", "F19.20", 1, "SUD recovery check-in"),
        ("ENC-015", "56", "2026-11-15", "ENGAGED_CONSENTED", "ACTIVE", "CL-1013", "Owen Cruz", "F43.20", 0, "Case management"),
    ]

    for row in raw_rows:
        enc_id, county, s_date, outcome, consent, cid, cname, dx, sud_flag, note = row
        cur.execute(
            "INSERT INTO bht_encounters VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (enc_id, county, s_date, outcome, consent, cid, tokenize_pii(cid), cname, dx, sud_flag, note),
        )
    conn.commit()
    return conn


def get_connection(db_path: str = DEFAULT_DB_PATH, reset: bool = False) -> sqlite3.Connection:
    """
    Open a SQLite connection to the persistent database (`bht_demo.db`), automatically
    calling `seed_database` if the database file does not exist or `reset=True` is passed.

    Allows `test.py` and `modify_db.py` to operate on shared persistent state across runs.
    """
    if reset or not os.path.exists(db_path):
        return seed_database(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def evaluate_zero_trust(session: dict, policies: dict) -> tuple[bool, str, dict | None]:
    """
    Validate an incoming consumer session against `zero_trust_defaults` and persona rules:
    verifies persona existence, MFA, HIPAA training, purpose authorization, signed DUA
    (when required), and strict `county_code` format (`^(ALL|[0-9]{2})$`) and scope rules.

    Acts as the fail-closed Policy Decision Point (PDP), rejecting unauthorized or
    malformed requests before any SQL DDL is compiled.
    """
    defaults = policies["zero_trust_defaults"]
    persona_name = session.get("persona")
    persona_cfg = policies["personas"].get(persona_name)

    if not persona_cfg:
        return False, f"DENY: Unknown persona '{persona_name}'", None
    if defaults["require_mfa"] and not session.get("mfa_verified", False):
        return False, "DENY: MFA verification missing", None
    if defaults["require_hipaa_training"] and not session.get("hipaa_trained", False):
        return False, "DENY: Current HIPAA training attestation missing", None
    if session.get("purpose") not in persona_cfg["allowed_purposes"]:
        return False, f"DENY: Purpose '{session.get('purpose')}' not authorized for {persona_name}", None
    if persona_cfg.get("require_dua", False) and not session.get("dua_signed", False):
        return False, f"DENY: Signed Data Use Agreement (DUA) required for {persona_name}", None

    county = str(session.get("county_code", ""))
    if not VALID_COUNTY_PATTERN.match(county):
        return False, f"DENY: Invalid county_code format '{county}'", None
    if persona_cfg["jurisdiction_scope"] == "HOME_COUNTY_ONLY" and county == "ALL":
        return False, f"DENY: Persona {persona_name} cannot request county_code 'ALL'", None

    return True, "GRANT: Zero-Trust posture and purpose verified", persona_cfg


def compile_view_sql(view_name: str, schema: dict, persona_cfg: dict, session: dict, min_cell: int) -> str:
    """
    Dynamically generate a least-privilege SQL `CREATE VIEW` DDL statement from
    `schema_catalog.yaml` sensitivity tags and the authorized persona's ABAC policy.

    Validates identifiers against DDL SQL injection, injects horizontal row filters for
    county jurisdiction (`county_code`) and 42 CFR Part 2 consent (`consent_status = 'ACTIVE'`,
    bypassed only for `EMERGENCY_BREAK_GLASS` under § 2.51), and applies vertical column
    projections (`CLEAR`, `TOKENIZE`, `SUPPRESS`, `STRIP`) or `GROUP BY ... HAVING COUNT(*) >= 11`
    small-cell aggregation.
    """
    if not re.fullmatch(r"[a-zA-Z0-9_]+", view_name):
        raise ValueError(f"Unsafe view identifier rejected by SQL compiler: {view_name!r}")

    table_name = schema["dataset"]["name"]
    where_clauses = []

    if persona_cfg["jurisdiction_scope"] == "HOME_COUNTY_ONLY":
        county = str(session.get("county_code", ""))
        if not re.fullmatch(r"[0-9]{2}", county):
            raise ValueError(f"Unsafe county_code rejected by SQL compiler: {county!r}")
        where_clauses.append(f"county_code = '{county}'")

    override_purposes = persona_cfg.get("consent_override_purposes", [])
    if session.get("purpose") not in override_purposes:
        allowed_statuses = persona_cfg.get("allowed_consent_statuses")
        if not allowed_statuses or not isinstance(allowed_statuses, list):
            raise ValueError("Fail-closed: allowed_consent_statuses missing or empty in policy")

        for status in allowed_statuses:
            if not re.fullmatch(r"[A-Z_]+", str(status)):
                raise ValueError(f"Unsafe consent_status token rejected by SQL compiler: {status!r}")

        quoted_statuses = ", ".join(f"'{s}'" for s in allowed_statuses)
        where_clauses.append(f"consent_status IN ({quoted_statuses})")

    if persona_cfg.get("aggregation_mode") == "AGGREGATE_ONLY":
        return f"""
        CREATE VIEW {view_name} AS
        SELECT
            county_code,
            outreach_outcome,
            COUNT(*) AS encounter_count
        FROM {table_name}
        {where_sql}
        GROUP BY county_code, outreach_outcome
        HAVING COUNT(*) >= {int(min_cell)};
        """.strip()

    col_rules = persona_cfg["column_rules"]
    projections = []
    for col in schema["columns"]:
        col_name = col["name"]
        if col_name == "client_id_token":
            continue

        rule = col_rules.get(col["classification"], "SUPPRESS")
        if rule == "CLEAR":
            projections.append(f"    {col_name}")
        elif rule == "TOKENIZE" and "token_column" in col:
            projections.append(f"    {col['token_column']} AS {col_name}")
        elif rule == "SUPPRESS":
            projections.append(f"    NULL AS {col_name}")
        elif rule == "STRIP":
            continue

    select_list = ",\n".join(projections)
    return f"""
    CREATE VIEW {view_name} AS
    SELECT
{select_list}
    FROM {table_name}
    {where_sql};
    """.strip()


def run_access_request(conn: sqlite3.Connection, schema: dict, policies: dict, session: dict, audit_file: str):
    """
    Orchestrate an end-to-end consumer data access request: evaluate Zero-Trust posture via
    `evaluate_zero_trust`, compile and materialize an ephemeral session view if authorized,
    display an ASCII table preview, and append a structured JSON audit record (including
    use case, decision, reason, row count, and exact compiled SQL DDL) to `audit_log.jsonl`.
    """
    granted, reason, persona_cfg = evaluate_zero_trust(session, policies)
    view_name = f"vw_{session['user_id']}_{session['persona']}"
    compiled_sql = None
    row_count = 0

    print("\n" + "=" * 72)
    print(f"USE CASE| {session['use_case']} | User_id: {session['user_id']}")
    print(f"REQUEST | Persona: {session['persona']} | Purpose: {session['purpose']} | CountyCode: {session['county_code']}")
    print(f"DECISION| {reason}")

    if granted and persona_cfg:
        min_cell = policies["zero_trust_defaults"]["min_small_cell_threshold"]
        compiled_sql = compile_view_sql(view_name, schema, persona_cfg, session, min_cell)
        cur = conn.cursor()
        cur.execute(f"DROP VIEW IF EXISTS {view_name};")
        cur.execute(compiled_sql)
        rows = [dict(r) for r in cur.execute(f"SELECT * FROM {view_name};").fetchall()]
        row_count = len(rows)

        print(f"ROWS    | Returned {row_count} governed record(s) from {view_name}:\n")
        print_table(rows, max_rows=6)

    audit_entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "user_id": session.get("user_id"),
        "use_case": session.get("use_case"),
        "persona": session.get("persona"),
        "purpose": session.get("purpose"),
        "county_code": session.get("county_code"),
        "decision": "GRANT" if granted else "DENY",
        "reason": reason,
        "rows_returned": row_count,
        "compiled_view_sql": compiled_sql,
    }
    with open(audit_file, "a", encoding="utf-8") as af:
        af.write(json.dumps(audit_entry) + "\n")