"""
Queue N fresh leads (no prior status history) for the worker.

Usage:
    python queue_n_fresh.py            # default 50
    python queue_n_fresh.py 100        # queue 100
"""
import sys
import psycopg2
import psycopg2.extras

DATABASE_URL = "postgresql://neondb_owner:npg_WESpO76YCcGH@ep-wispy-voice-aju8h352.c-3.us-east-2.aws.neon.tech/neondb?sslmode=require"


def pick_template(row):
    cat = (row["category"] or "").lower()
    if not (row["website"] or "").strip():
        return "no_website"
    if any(t in cat for t in ["dent", "clinic", "doctor", "salon", "barber", "spa", "gym"]):
        return "booking"
    return "generic"


def main(n: int):
    conn = psycopg2.connect(DATABASE_URL, connect_timeout=30)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    cur.execute(
        """
        SELECT l.lead_key, l.name, l.phone, l.category, l.city, l.rating, l.reviews, l.website
        FROM outreach_leads l
        LEFT JOIN outreach_latest_status s ON s.lead_key = l.lead_key
        WHERE s.lead_key IS NULL
          AND l.phone IS NOT NULL AND l.phone != ''
          AND LENGTH(l.phone) >= 10
        ORDER BY
          CASE
            WHEN LOWER(l.category) LIKE '%%dent%%' THEN 1
            WHEN LOWER(l.category) LIKE '%%clinic%%' THEN 1
            WHEN LOWER(l.category) LIKE '%%barber%%' OR LOWER(l.category) LIKE '%%salon%%' THEN 2
            WHEN LOWER(l.category) LIKE '%%restaurant%%' OR LOWER(l.category) LIKE '%%pizza%%' OR LOWER(l.category) LIKE '%%cafe%%' THEN 3
            WHEN LOWER(l.category) LIKE '%%auto%%' OR LOWER(l.category) LIKE '%%car%%' THEN 4
            WHEN LOWER(l.category) LIKE '%%jewelry%%' OR LOWER(l.category) LIKE '%%furniture%%' OR LOWER(l.category) LIKE '%%mobileria%%' THEN 5
            ELSE 9
          END,
          CAST(NULLIF(l.reviews, '') AS INTEGER) DESC NULLS LAST,
          CAST(NULLIF(l.rating, '') AS FLOAT) DESC NULLS LAST
        LIMIT %s
        """,
        (n,),
    )
    candidates = cur.fetchall()
    print(f"Selected {len(candidates)} fresh leads:")
    for row in candidates[:10]:
        print(f"  - {row['name']} ({row['category']}, {row['city']}) ★{row['rating']} [{row['reviews']} reviews]")
    if len(candidates) > 10:
        print(f"  ... and {len(candidates) - 10} more")

    if not candidates:
        print("No fresh leads available.")
        cur.close()
        conn.close()
        return

    psycopg2.extras.execute_values(
        cur,
        """
        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
        VALUES %s
        """,
        [(r["lead_key"], "queued_for_sending", pick_template(r), "sq", "Queued by launcher") for r in candidates],
        template="(%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)",
    )
    conn.commit()
    print(f"\nQueued {len(candidates)} leads.")

    cur.close()
    conn.close()


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    main(n)
