import access_slice as a


# Resets audit_log.jsonl, loads the YAML catalog and ABAC policy definitions, connects to bht_demo.db, and executes eight consumer access scenarios through run_access_request.
# Verifies end-to-end enforcement across clinical care coordination, county isolation (Ventura 56 vs. LA 19), small-cell suppression (k >= 11), missing DUA rejection, 42 CFR § 2.51 break-the-glass emergency access, and DDL SQL injection blocking.
def run_all_tests():
    """Execute end-to-end Zero-Trust ABAC verification scenarios and write audit_log.jsonl."""
    audit_path = "audit_log.jsonl"
    open(audit_path, "w", encoding="utf-8").close()  # Reset audit log for clean test run

    schema_cfg, policy_cfg = a.load_configs()
    # Connect to persistent bht_demo.db (seeds automatically if it does not exist yet)
    conn = a.get_connection(reset=False)

    print("=== CORE PERSONA & ZERO-TRUST VERIFICATION SESSIONS ===")
    sessions = [
        {
            "user_id": "u_clinician_01",
            "persona": "care_coordinator",
            "purpose": "CARE_COORDINATION",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
        },
        {
            "user_id": "u_county56_ops",
            "persona": "county_outreach_ops",
            "purpose": "COUNTY_OPERATIONS",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
        },
        {
            "user_id": "u_la_ops",
            "persona": "county_outreach_ops",
            "purpose": "COUNTY_OPERATIONS",
            "county_code": "19",
            "mfa_verified": True,
            "hipaa_trained": True,
        },
        {
            "user_id": "u_state_analyst",
            "persona": "program_oversight_analyst",
            "purpose": "PROGRAM_OVERSIGHT",
            "county_code": "ALL",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
        {
            "user_id": "u_external_unverified",
            "persona": "program_oversight_analyst",
            "purpose": "PROGRAM_OVERSIGHT",
            "county_code": "ALL",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": False,
        },
        {
            "user_id": "u_er_clinician",
            "persona": "care_coordinator",
            "purpose": "EMERGENCY_BREAK_GLASS",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
        },
        {
            "user_id": "u_ops_fake_emergency",
            "persona": "county_outreach_ops",
            "purpose": "EMERGENCY_BREAK_GLASS",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
        },
        {
            "user_id": "u_sqli_attacker",
            "persona": "county_outreach_ops",
            "purpose": "COUNTY_OPERATIONS",
            "county_code": "56' OR '1'='1",
            "mfa_verified": True,
            "hipaa_trained": True,
        },
    ]

    for s in sessions:
        a.run_access_request(conn, schema_cfg, policy_cfg, s, audit_path)

    conn.close()
    print("\n" + "=" * 72)
    print(f"All tests complete. Audit log written to {audit_path}")


if __name__ == "__main__":
    run_all_tests()