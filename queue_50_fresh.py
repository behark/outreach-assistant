"""
One-shot: mark known-contacted leads as sent, then queue 50 fresh leads.

Fresh = no status history at all. Worker picks up anything with
latest status = 'queued_for_sending' and phone present.
"""
import psycopg2
import psycopg2.extras
import re

DATABASE_URL = "postgresql://neondb_owner:npg_WESpO76YCcGH@ep-wispy-voice-aju8h352.c-3.us-east-2.aws.neon.tech/neondb?sslmode=require"

# Phones of businesses already contacted manually via WhatsApp.
# Store digits-only; we compare against clean_phone output.
ALREADY_CONTACTED_RAW = [
    # Demos shipped (Apex Agency)
    "+383 49 425 565",   # Aksesore Kristali
    "+377 45 920 921",   # Abi Store
    "+383 48 308 655",   # Frizer Mefa
    "+383 49 444 471",   # Feka Automobile (CSV form)
    "+386 49 444 471",   # Feka Automobile (WA form)
    "+383 48 999 016",   # Jumbo Pejë
    # WhatsApp screenshots this session / last sessions
    "+383 44 320 002",   # Happening
    "+383 48 408 080",   # Berisha Radiologjike
    "+377 44 154 434",   # AVENTA
    "+386 49 806 003",   # meraabayas
    "+383 44 525 000",   # Resort Ujëvara e Drinit
    "+383 48 707 600",   # AutoGroup Pejë
    "+386 49 888 057",
    "+383 46 133 969",   # Valdrin Bytyqi Barbershop
    "+383 44 963 635",   # Taç Mobileria
    "+383 44 125 700",   # Xeni
    "+377 44 499 377",   # Auto Salloni Erioni
    "+383 49 137 688",   # Butiku MUSA-TEKS
    "+383 46 410 111",   # Dr. Milot Sh. Carabregu Dental
    "+383 48 666 613",   # DUA Pizza
    "+383 48 121 121",   # BunaGold
    "+383 44 707 710",   # Proper Pizza
    "+383 49 261 826",   # MYLINDÈ
    "+383 46 404 444",   # Network Accounting
    "+386 49 377 073",   # Auto Servis Fisi recipient
    "+43 660 5895043",   # IQ HANDYSTORE (Mia Mon customer)
    "+383 48 799 778",   # Pizzeria Mario Napoletano (old CSV)
    "+383 44 700 011",   # Restaurant Adriatik (old CSV)
]

def norm(raw):
    """Same normalization as outreach_assistant.clean_phone: digits only."""
    return re.sub(r"\D", "", raw or "")

def main():
    contacted_digits = {norm(p) for p in ALREADY_CONTACTED_RAW if p}
    print(f"Known-contacted phones: {len(contacted_digits)}")

    conn = psycopg2.connect(DATABASE_URL, connect_timeout=30)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    # 1. Pull all leads, find which match contacted_digits
    cur.execute("SELECT lead_key, name, phone FROM outreach_leads WHERE phone IS NOT NULL AND phone != ''")
    rows = cur.fetchall()
    already_keys = [(r["lead_key"], r["name"], r["phone"]) for r in rows if norm(r["phone"]) in contacted_digits]
    print(f"Matched {len(already_keys)} leads in DB as already-contacted.")
    for k, n, p in already_keys:
        print(f"  - {n} ({p})")

    # 2. Mark them as sent_by_user (idempotent — skip if already has that status)
    if already_keys:
        psycopg2.extras.execute_values(cur, """
            INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
            SELECT v.lead_key, CURRENT_TIMESTAMP, 'sent_by_user', 'manual', 'sq',
                   'Backfilled: contacted manually via WhatsApp before DB restore'
            FROM (VALUES %s) AS v(lead_key)
            WHERE NOT EXISTS (
                SELECT 1 FROM outreach_status_history h
                WHERE h.lead_key = v.lead_key AND h.status = 'sent_by_user'
            )
        """, [(k,) for k, _, _ in already_keys])
        conn.commit()
        print("Backfill complete.")

    # 3. Pick 50 fresh leads (no history, has phone, highest-quality categories first)
    cur.execute("""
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
        LIMIT 50
    """)
    candidates = cur.fetchall()
    print(f"\nSelected {len(candidates)} fresh leads to queue:")
    for row in candidates:
        print(f"  - {row['name']} ({row['category']}, {row['city']}) {row['phone']} ★{row['rating']} [{row['reviews']} reviews]")

    # 4. Queue them. Pick template per lead: no_website if no site, else booking for
    # clinic/salon/dental type categories, else generic.
    def pick_template(row):
        cat = (row["category"] or "").lower()
        if not (row["website"] or "").strip():
            return "no_website"
        if any(t in cat for t in ["dent", "clinic", "doctor", "salon", "barber", "spa", "gym"]):
            return "booking"
        return "generic"

    psycopg2.extras.execute_values(cur, """
        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
        VALUES %s
    """, [(r["lead_key"], "queued_for_sending", pick_template(r), "sq", "Queued by queue_50_fresh.py") for r in candidates],
    template="(%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)")
    conn.commit()
    print(f"\n✓ Queued {len(candidates)} leads for the worker.")

    cur.close()
    conn.close()

if __name__ == "__main__":
    main()
