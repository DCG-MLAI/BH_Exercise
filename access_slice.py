import hashlib
import hmac
import json
import sqlite3
from datetime import datetime, timezone
import yaml

SALT = b"dhcs-bronze-ingestion-salt-2026"

# Generates a deterministic, 12-character salted HMAC-SHA256 surrogate token (tok_...) from a raw client identifier.
# Simulates write-time tokenization during Bronze-to-Silver ingestion so downstream views can expose a linkable key (client_id_token) without computing cryptographic hashes at query time.
def tokenize_pii(raw_value: str) -> str:
    """Write-time deterministic HMAC-SHA256 surrogate token."""
    return "tok_" + hmac.new(SALT, raw_value.encode("utf-8"), hashlib.sha256).hexdigest()[:12]


# Opens schema_catalog.yaml and access_policies.yaml and parses them safely into native Python dictionaries using yaml.safe_load.
# Decouples data classification metadata and governance rules from the Python engine so policies can be updated without modifying application code.
def load_configs():
    with open("schema_catalog.yaml", "r", encoding="utf-8") as f:
        schema = yaml.safe_load(f)
    with open("access_policies.yaml", "r", encoding="utf-8") as f:
        policies = yaml.safe_load(f)
    return schema, policies


# Initializes an in-memory SQLite database (:memory:), builds the bht_encounters table, and inserts 15 synthetic behavioral health records spanning Ventura County (56) and Los Angeles County (19), calling tokenize_pii on each client_id during insertion.
# Provides a lightweight, self-contained synthetic Silver dataset covering active consent, revoked consent, missing consent, and failed outreach scenarios.
def seed_database() -> sqlite3.Connection:
    """Create in-memory SQLite DB with synthetic BHT encounters (including write-time tokens)."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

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


    # 15 synthetic records across County 56 (Ventura) and County 19 (LA)
    # Includes 12 ENGAGED_CONSENTED rows in County 56 to demonstrate k >= 11 small-cell threshold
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


# Validates an incoming consumer session dictionary against zero_trust_defaults and persona rules—checking that the persona exists, MFA is verified, HIPAA training is current, the declared purpose is in allowed_purposes, and a signed DUA is present if required.
# Acts as the fail-closed policy decision point (PDP); if any check fails, it immediately returns False along with a specific denial reason before any SQL is generated.
def evaluate_zero_trust(session: dict, policies: dict) -> tuple[bool, str, dict | None]:
    """Fail-closed Zero-Trust policy gate."""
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

    return True, "GRANT: Zero-Trust posture and purpose verified", persona_cfg

# Dynamically constructs a CREATE VIEW SQL DDL statement by combining column classifications from schema_catalog.yaml with the authorized persona's rules—applying CLEAR, TOKENIZE (client_id_token AS client_id), SUPPRESS (NULL AS <col>), or STRIP (omission), appending WHERE filters for jurisdiction (county_code) and consent (consent_status = 'ACTIVE'), or switching to a GROUP BY ... HAVING COUNT(*) >= 11 aggregate query when aggregation_mode is AGGREGATE_ONLY.
# Serves as the engine-portable policy compiler, translating declarative YAML rules into least-privilege SQL projections.
def compile_view_sql(view_name: str, schema: dict, persona_cfg: dict, session: dict, min_cell: int) -> str:
    """Compile YAML metadata + persona policy into a least-privilege SQL CREATE VIEW statement."""
    table_name = schema["dataset"]["name"]
    where_clauses = []

    # 1. Jurisdictional row filter
    if persona_cfg["jurisdiction_scope"] == "HOME_COUNTY_ONLY":
        county = session.get("county_code", "NONE")
        where_clauses.append(f"county_code = '{county}'")

    # 2. Record-level statutory consent filter
    if persona_cfg["consent_policy"] == "ACTIVE_ONLY":
        where_clauses.append("consent_status = 'ACTIVE'")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    # 3. Aggregate-only rollup mode (for statewide program oversight with k >= 11 small-cell suppression)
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
        HAVING COUNT(*) >= {min_cell};
        """.strip()

    # 4. Row-level column projection driven by classification tags
    col_rules = persona_cfg["column_rules"]
    projections = []
    for col in schema["columns"]:
        col_name = col["name"]
        if col_name == "client_id_token":
            continue  # Internal surrogate column exposed via TOKENIZE rule on client_id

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


# Orchestrates a single consumer access request—calling evaluate_zero_trust, executing the compiled CREATE VIEW statement and querying its rows if granted, printing a readable summary to the console, and appending a structured JSON record (including timestamp, decision, reason, row count, and exact compiled SQL) to audit_log.jsonl.
# Connects policy evaluation, view enforcement, and immutable compliance logging into a single auditable execution flow.
def run_access_request(conn: sqlite3.Connection, schema: dict, policies: dict, session: dict, audit_file: str):
    """Evaluate a session request, compile its view if authorized, query results, and log audit event."""
    granted, reason, persona_cfg = evaluate_zero_trust(session, policies)
    view_name = f"vw_{session['user_id']}_{session['persona']}"
    compiled_sql = None
    row_count = 0

    print("\n" + "=" * 72)
    print(f"REQUEST | User: {session['user_id']} | Persona: {session['persona']} | Purpose: {session['purpose']}")
    print(f"DECISION| {reason}")

    if granted and persona_cfg:
        min_cell = policies["zero_trust_defaults"]["min_small_cell_threshold"]
        compiled_sql = compile_view_sql(view_name, schema, persona_cfg, session, min_cell)
        cur = conn.cursor()
        cur.execute(f"DROP VIEW IF EXISTS {view_name};")
        cur.execute(compiled_sql)
        rows = [dict(r) for r in cur.execute(f"SELECT * FROM {view_name};").fetchall()]
        row_count = len(rows)

        print(f"ROWS    | Returned {row_count} governed record(s) from {view_name}:")
        for r in rows[:4]:  # Print up to 4 sample rows for readability
            print(f"          {r}")
        if row_count > 4:
            print(f"          ... ({row_count - 4} more rows)")

    audit_entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "user_id": session.get("user_id"),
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


if __name__ == "__main__":
    audit_path = "audit_log.jsonl"
    open(audit_path, "w", encoding="utf-8").close()  # Reset audit log for clean run

    schema_cfg, policy_cfg = load_configs()
    db_conn = seed_database()

    # Simulate 4 realistic DHCS consumer sessions
    test_sessions = [
        # 1. Authorized Cross-County Care Coordinator (sees only ACTIVE consent rows, full clinical PHI/Part 2)
        {
            "user_id": "u_clinician_01",
            "persona": "care_coordinator",
            "purpose": "CARE_COORDINATION",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
        },
        # 2. Ventura County (56) Outreach & Billing Ops Analyst (sees all County 56 outcomes, tokenized PII, suppressed PHI)
        {
            "user_id": "u_county56_ops",
            "persona": "county_outreach_ops",
            "purpose": "COUNTY_OPERATIONS",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
        },
        # 3. State Program Oversight Analyst with DUA (sees statewide aggregate counts >= 11, zero PII/PHI)
        {
            "user_id": "u_state_analyst",
            "persona": "program_oversight_analyst",
            "purpose": "PROGRAM_OVERSIGHT",
            "county_code": "ALL",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
        # 4. Fail-Closed Zero-Trust Denial (State Analyst missing signed DUA)
        {
            "user_id": "u_external_unverified",
            "persona": "program_oversight_analyst",
            "purpose": "PROGRAM_OVERSIGHT",
            "county_code": "ALL",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": False,
        },
    ]

    for s in test_sessions:
        run_access_request(db_conn, schema_cfg, policy_cfg, s, audit_path)

    print("\n" + "=" * 72)
    print(f"Audit log written to {audit_path}")