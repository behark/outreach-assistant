#!/usr/bin/env python3

import csv
import re
from pathlib import Path

import psycopg2
import psycopg2.extras

from worker import DATABASE_URL


SOURCE = Path("/home/behar/outreach-assistant/austria_verified_queue.csv")


def clean_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("00"):
        digits = digits[2:]
    return digits


def is_probable_whatsapp_number(phone: str) -> bool:
    digits = clean_phone(phone)
    if not digits:
        return False

    # Austria: +43 1 ... is Vienna fixed-line, not a normal WhatsApp destination.
    if digits.startswith("431"):
        return False

    # Austria mobile ranges are typically +43 6xx...
    if digits.startswith("43"):
        return digits.startswith("436")

    return True


def lead_key(row: dict) -> str:
    name = (row.get("name") or "").strip().lower()
    phone = clean_phone(row.get("phone", ""))
    city = (row.get("city") or "").strip().lower()
    return f"austria_verified|{name}|{phone}|{city}"


def main():
    with SOURCE.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    if not rows:
        print("No rows found in austria_verified_queue.csv")
        return

    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    lead_rows = []
    status_rows = []
    skipped_rows = []

    for row in rows:
        key = lead_key(row)
        phone = clean_phone(row.get("phone", ""))
        website = (row.get("website") or "").strip()
        category = (row.get("category") or "").strip()
        city = (row.get("city") or "").strip()
        note = f"Queued from verified Austria import. {row.get('notes', '').strip()} Source: {row.get('source_url', '').strip()}"

        lead_rows.append(
            (
                key,
                row.get("name", "").strip(),
                phone,
                phone,
                website,
                category,
                city,
            )
        )
        if is_probable_whatsapp_number(phone):
            status_rows.append(
                (
                    key,
                    row.get("template", "generic").strip(),
                    row.get("language", "en").strip(),
                    note,
                )
            )
        else:
            skipped_rows.append((key, phone, row.get("name", "").strip()))

    psycopg2.extras.execute_values(
        cur,
        """
        INSERT INTO leads (
            id, name, phone, "normalizedPhone", website, category, city,
            language, "leadScore", temperature, status, "callAttempts",
            "maxCallAttempts", "gdprConsent", "marketingOptOut", "updatedAt"
        ) VALUES %s
        ON CONFLICT (id) DO UPDATE SET
            name = EXCLUDED.name,
            phone = EXCLUDED.phone,
            "normalizedPhone" = EXCLUDED."normalizedPhone",
            website = EXCLUDED.website,
            category = EXCLUDED.category,
            city = EXCLUDED.city,
            "updatedAt" = EXCLUDED."updatedAt"
        """,
        [
            (
                row[0],
                row[1],
                row[2],
                row[3],
                row[4],
                row[5],
                row[6],
            )
            for row in lead_rows
        ],
        template="(%s, %s, %s, %s, %s, %s, %s, 'en', 0, 'COLD', 'NEW', 0, 5, false, false, CURRENT_TIMESTAMP)",
    )

    psycopg2.extras.execute_values(
        cur,
        """
        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
        SELECT v.lead_key, CURRENT_TIMESTAMP, 'queued_for_sending', v.template, v.language, v.note
        FROM (VALUES %s) AS v(lead_key, template, language, note)
        WHERE NOT EXISTS (
            SELECT 1
            FROM outreach_latest_status s
            WHERE s.lead_key = v.lead_key
        )
        """,
        status_rows,
        template="(%s, %s, %s, %s)",
    )

    conn.commit()

    cur.execute(
        """
        SELECT lead_key, status, template, language, note
        FROM outreach_latest_status
        WHERE lead_key = ANY(%s)
        ORDER BY timestamp_utc DESC
        """,
        ([row[0] for row in lead_rows],),
    )
    inserted = cur.fetchall()

    print(f"Imported/updated verified Austria leads: {len(lead_rows)}")
    print(f"Queued new verified Austria leads: {len(inserted)}")
    print(f"Skipped non-WhatsApp/landline Austria leads: {len(skipped_rows)}")
    for row in inserted:
        print(f"  - {row['lead_key']} | {row['status']} | {row['template']} | {row['language']}")
    for key, phone, name in skipped_rows:
        print(f"  - skipped | {name} | {phone} | probable landline/non-WhatsApp")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
