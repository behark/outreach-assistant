import csv
import psycopg2
import psycopg2.extras
from pathlib import Path
from datetime import datetime
from outreach_assistant import load_leads, lead_key

DATABASE_URL = "postgresql://neondb_owner:npg_WESpO76YCcGH@ep-wispy-voice-aju8h352.c-3.us-east-2.aws.neon.tech/neondb?sslmode=require"
CSV_PATH = Path("/home/behar/wolt_scraper/gmaps_parallel_20260224_031156.csv")
STATUS_CSV_PATH = Path("/home/behar/wolt_scraper/gmaps_parallel_20260224_031156.outreach-status.csv")

def migrate():
    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()
    
    print(f"Loading leads from {CSV_PATH}...")
    leads = load_leads(CSV_PATH)
    
    lead_data = []
    for lead in leads:
        lead_data.append((
            lead_key(lead), lead.name, lead.phone, lead.website, lead.category, lead.city, 
            lead.rating, lead.reviews, lead.demo_url, lead.instagram_url, 
            lead.facebook_url, lead.whatsapp_url, lead.google_maps_url
        ))
    
    print(f"Inserting {len(lead_data)} leads...")
    psycopg2.extras.execute_values(cur, """
        INSERT INTO outreach_leads (
            lead_key, name, phone, website, category, city, rating, reviews, 
            demo_url, instagram_url, facebook_url, whatsapp_url, google_maps_url
        ) VALUES %s
        ON CONFLICT (lead_key) DO UPDATE SET
            name = EXCLUDED.name,
            phone = EXCLUDED.phone,
            website = EXCLUDED.website,
            category = EXCLUDED.category,
            city = EXCLUDED.city,
            updated_at = CURRENT_TIMESTAMP;
    """, lead_data)
    
    print(f"Migrated {len(leads)} leads.")
    
    if STATUS_CSV_PATH.exists():
        print(f"Loading status history from {STATUS_CSV_PATH}...")
        status_data = []
        with STATUS_CSV_PATH.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                status_data.append((
                    row["lead_key"], row["timestamp_utc"], row["template"], 
                    row["language"], row["status"], row["note"]
                ))
        
        if status_data:
            psycopg2.extras.execute_values(cur, """
                INSERT INTO outreach_status_history (
                    lead_key, timestamp_utc, template, language, status, note
                ) VALUES %s
            """, status_data)
            cur.execute("""
                INSERT INTO outreach_latest_status (lead_key, timestamp_utc, template, language, status, note)
                SELECT DISTINCT ON (lead_key) lead_key, timestamp_utc, template, language, status, note
                FROM outreach_status_history
                ORDER BY lead_key, timestamp_utc DESC
                ON CONFLICT (lead_key) DO UPDATE SET
                    timestamp_utc = EXCLUDED.timestamp_utc,
                    template = EXCLUDED.template,
                    language = EXCLUDED.language,
                    status = EXCLUDED.status,
                    note = EXCLUDED.note,
                    updated_at = CURRENT_TIMESTAMP
                WHERE outreach_latest_status.timestamp_utc <= EXCLUDED.timestamp_utc
            """)
        print("Status history migrated.")
    
    conn.commit()
    cur.close()
    conn.close()
    print("Migration complete!")

if __name__ == "__main__":
    migrate()
