import access_slice as a


def toggle_enc005_consent():
    """
    Connect to `bht_demo.db`, inspect the current `consent_status` for encounter `ENC-005`
    (Elena Gomez), and flip it between `REVOKED` and `ACTIVE`.

    Enables live verification that downstream SQL views dynamically include or exclude a
    42 CFR Part 2 record on subsequent access requests without code or policy changes.
    """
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