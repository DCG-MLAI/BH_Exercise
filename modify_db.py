import access_slice as a


def toggle_enc005_consent():
    conn = a.get_connection(reset=False)
    cur = conn.cursor()

    row = cur.execute(
        "SELECT encounter_id, client_name, consent_status FROM bht_encounters WHERE encounter_id = 'ENC-005'"
    ).fetchone()

    if not row:
        print("ENC-005 not found in database.")
        conn.close()
        return

    current_status = row["consent_status"]
    new_status = "ACTIVE" if current_status == "REVOKED" else "REVOKED"

    cur.execute(
        "UPDATE bht_encounters SET consent_status = ? WHERE encounter_id = 'ENC-005'",
        (new_status,),
    )
    conn.commit()
    conn.close()

    print(f"Updated {row['encounter_id']} ({row['client_name']}): {current_status} -> {new_status}")


if __name__ == "__main__":
    toggle_enc005_consent()