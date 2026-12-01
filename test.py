import access_slice as a


def run_all_tests():
    """
    Reset `audit_log.jsonl`, load YAML schema and policy configurations, connect to
    `bht_demo.db`, and execute eight representative consumer access sessions through
    `run_access_request`.

    Demonstrates granted clinical care coordination, Ventura (56) vs. Los Angeles (19)
    county isolation, statewide small-cell aggregation (k >= 11), missing DUA denial,
    42 CFR § 2.51 emergency break-the-glass access, and DDL SQL injection rejection.
    """
    audit_path = "audit_log.jsonl"
    open(audit_path, "w", encoding="utf-8").close()

    schema_cfg, policy_cfg = a.load_configs()
    conn = a.get_connection(reset=False)

    print("=== CORE PERSONA & ZERO-TRUST VERIFICATION SESSIONS ===")
    sessions = [
        {
            "user_id": "u_clinician_01",
            "use_case": "all counties, part 2 consent, full PHI access",
            "persona": "care_coordinator",
            "purpose": "CARE_COORDINATION",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
        {
            "user_id": "u_ventura_ops",
            "use_case": "county 56 only, all consent status, tokenized PII, SUPPESSED PHI",
            "persona": "county_outreach_ops",
            "purpose": "COUNTY_OPERATIONS",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
        {
            "user_id": "u_la_ops",
            "use_case": "county 19 only, all consent status, tokenized PII, SUPPESSED PHI",
            "persona": "county_outreach_ops",
            "purpose": "COUNTY_OPERATIONS",
            "county_code": "19",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
        {
            "user_id": "u_state_analyst",
            "use_case": "all counties, program rollup (small-cell k >= 11) -- LA/19 is excluded, no clinical columns",
            "persona": "program_oversight_analyst",
            "purpose": "PROGRAM_OVERSIGHT",
            "county_code": "ALL",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
        {
            "user_id": "u_external_unverified",
            "use_case": "Same as u_state_analyst, but external analyst is blocked for missing signed DUA",
            "persona": "program_oversight_analyst",
            "purpose": "PROGRAM_OVERSIGHT",
            "county_code": "ALL",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": False,
        },
        {
            "user_id": "u_er_clinician",
            "use_case": "all counties, Emergency break-the-glass override (42 CFR § 2.51) to see PHI despite missing consent",
            "persona": "care_coordinator",
            "purpose": "EMERGENCY_BREAK_GLASS",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
        {
            "user_id": "u_ops_fake_emergency",
            "use_case": "Non-clinical user blocked from emergency override",
            "persona": "county_outreach_ops",
            "purpose": "EMERGENCY_BREAK_GLASS",
            "county_code": "56",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
        {
            "user_id": "u_sqli_attacker",
            "use_case": "DDL SQL injection attempt rejected on county_code",
            "persona": "county_outreach_ops",
            "purpose": "COUNTY_OPERATIONS",
            "county_code": "56' OR '1'='1",
            "mfa_verified": True,
            "hipaa_trained": True,
            "dua_signed": True,
        },
    ]

    for s in sessions:
        a.run_access_request(conn, schema_cfg, policy_cfg, s, audit_path)

    conn.close()
    print("\n" + "=" * 72)
    print(f"All tests complete. Audit log written to {audit_path}")


if __name__ == "__main__":
    run_all_tests()