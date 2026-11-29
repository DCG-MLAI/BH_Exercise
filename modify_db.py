import access_slice as a


# Connects to bht_demo.db, reads the current consent_status for encounter ENC-005 (Elena Gomez), and flips it between REVOKED and ACTIVE.
# Allows live demonstration of how downstream SQL views dynamically include or exclude a 42 CFR Part 2 record on the next session without modifying policies or code.
def toggle_enc005_consent():
    """Toggle ENC-005 consent_status between REVOKED and ACTIVE in bht_demo.db."""
    conn = a.get_connection(reset=False)
    cur = conn.cursor()
    row = cur.execute(
        "SELECT encounter_id, client_name, consent_status FROM bht_encounters WHERE encounter_id = 'ENC-005'"
    ).fetchone()

    if not row:
        print("ENC-005 not found.")
        return

    new_status = "ACTIVE" if row["consent_status"] == "REVOKED" else "REVOKED"
    cur.execute(
        "UPDATE bht_encounters SET consent_status = ? WHERE encounter_id = 'ENC-005'",
        (new_status,),
    )
    conn.commit()
    conn.close()
    print(f"Updated {row['encounter_id']} ({row['client_name']}): {row['consent_status']} -> {new_status}")


if __name__ == "__main__":
    toggle_enc005_consent()