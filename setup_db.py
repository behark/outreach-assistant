import os
import psycopg2
from urllib.parse import urlparse

DATABASE_URL = "postgresql://neondb_owner:npg_WESpO76YCcGH@ep-wispy-voice-aju8h352.c-3.us-east-2.aws.neon.tech/neondb?sslmode=require"

def setup_database():
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor()
        
        # Create outreach_leads table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS outreach_leads (
                id SERIAL PRIMARY KEY,
                lead_key TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                phone TEXT,
                website TEXT,
                category TEXT,
                city TEXT,
                rating TEXT,
                reviews TEXT,
                demo_url TEXT,
                instagram_url TEXT,
                facebook_url TEXT,
                whatsapp_url TEXT,
                google_maps_url TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        # Create outreach_status_history table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS outreach_status_history (
                id SERIAL PRIMARY KEY,
                lead_key TEXT NOT NULL REFERENCES outreach_leads(lead_key),
                timestamp_utc TIMESTAMP WITH TIME ZONE NOT NULL,
                template TEXT,
                language TEXT,
                status TEXT NOT NULL,
                note TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        conn.commit()
        print("Database schema created successfully!")
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error setting up database: {e}")

if __name__ == "__main__":
    setup_database()
