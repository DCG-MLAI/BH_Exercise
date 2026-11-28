import access_slice as a


def run_all_tests():
    audit_path = "audit_log.jsonl"
    open(audit_path, "w", encoding="utf-8").close()  # Reset audit log for clean test run

    schema_cfg, policy_cfg = a.load_configs()
    # Connect to persistent bht_demo.db (seeds automatically if it does not exist yet)
    conn = a.get_connection(reset=False)

    print("=== PART 1: CORE PERSONA & ZERO-TRUST BASELINE SESSIONS ===")
    baseline_sessions = [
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
                "user_id": "u_clinician_recheck",
                "persona": "care_coordinator",
                "purpose": "CARE_COORDINATION",
                "county_code": "56",
                "mfa_verified": True,
                "hipaa_trained": True,
                "dua_signed": True,
        },
        {
                "user_id": "u_la_ops",
                "persona": "county_outreach_ops",
                "purpose": "COUNTY_OPERATIONS",
                "county_code": "19",
                "mfa_verified": True,
                "hipaa_trained": True,
                "dua_signed": True,
        },
    
    ]

    for s in baseline_sessions:
        a.run_access_request(conn, schema_cfg, policy_cfg, s, audit_path)


    print("\n=== PART 2: AD-HOC SCENARIO 1 (ENC-005 CONSENT VISIBILITY CHECK) ===")
    clinician_recheck_session = {
        "user_id": "u_clinician_recheck",
        "persona": "care_coordinator",
        "purpose": "CARE_COORDINATION",
        "county_code": "56",
        "mfa_verified": True,
        "hipaa_trained": True,
    }
    a.run_access_request(conn, schema_cfg, policy_cfg, clinician_recheck_session, audit_path)

    raw_status = conn.execute(
        "SELECT consent_status FROM bht_encounters WHERE encounter_id = 'ENC-005'"
    ).fetchone()[0]
    in_clinician_view = conn.execute(
        "SELECT COUNT(*) FROM vw_u_clinician_recheck_care_coordinator WHERE encounter_id = 'ENC-005'"
    ).fetchone()[0]
    print()
    a.print_table(
        [
            {
                "encounter_id": "ENC-005",
                "db_consent_status": raw_status,
                "visible_in_care_coordinator_view": in_clinician_view,
            }
        ],
        indent="",
    )

    print("\n=== PART 3: AD-HOC SCENARIO 2 (LA COUNTY 19 ISOLATION & TOKENIZATION) ===")
    la_session = {
        "user_id": "u_la_ops",
        "persona": "county_outreach_ops",
        "purpose": "COUNTY_OPERATIONS",
        "county_code": "19",
        "mfa_verified": True,
        "hipaa_trained": True,
    }
    a.run_access_request(conn, schema_cfg, policy_cfg, la_session, audit_path)

    print("\n=== PART 4: AD-HOC SCENARIO 3 (SMALL-CELL k >= 11 SUPPRESSION CHECK) ===")
    agg_rows = [
        dict(r)
        for r in conn.execute("SELECT * FROM vw_u_state_analyst_program_oversight_analyst").fetchall()
    ]
    print(f"All statewide buckets passing k >= 11 threshold: {agg_rows}")

    print("\n=== PART 5: PROGRAM-WIDE OPERATIONS TOTAL SUCCESS ACROSS COUNTIES ===")
    # Program-wide oversight analyst queries governed statewide view for total ENGAGED_CONSENTED encounters
    program_success = conn.execute("""
        SELECT
            outreach_outcome,
            COUNT(DISTINCT county_code) AS reporting_counties_meeting_k,
            COALESCE(SUM(encounter_count), 0) AS total_program_successes
        FROM vw_u_state_analyst_program_oversight_analyst
        WHERE outreach_outcome = 'ENGAGED_CONSENTED'
        GROUP BY outreach_outcome;
    """).fetchall()
    for row in program_success:
        print(f"Program-Wide Success Rollup (Governed): {dict(row)}")




    conn.close()
    print("\n" + "=" * 72)
    print(f"All tests complete. Audit log written to {audit_path}")


if __name__ == "__main__":
    run_all_tests()