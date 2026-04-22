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
        
        # Create outreach_status_history table (without FK constraint initially)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS outreach_status_history (
                id SERIAL PRIMARY KEY,
                lead_key TEXT NOT NULL,
                timestamp_utc TIMESTAMP WITH TIME ZONE NOT NULL,
                template TEXT,
                language TEXT,
                status TEXT NOT NULL,
                note TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS outreach_latest_status (
                lead_key TEXT PRIMARY KEY,
                timestamp_utc TIMESTAMP WITH TIME ZONE NOT NULL,
                template TEXT,
                language TEXT,
                status TEXT NOT NULL,
                note TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS outreach_lead_flags (
                lead_key TEXT PRIMARY KEY,
                has_terminal_status BOOLEAN NOT NULL DEFAULT FALSE,
                has_initial_outreach_outcome BOOLEAN NOT NULL DEFAULT FALSE,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS outreach_template_status_flags (
                lead_key TEXT NOT NULL,
                template TEXT NOT NULL,
                has_blocking_outcome BOOLEAN NOT NULL DEFAULT FALSE,
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (lead_key, template)
            );
        """)
        
        # Create sent_messages table for duplicate detection via DB
        cur.execute("""
            CREATE TABLE IF NOT EXISTS sent_messages (
                id SERIAL PRIMARY KEY,
                phone TEXT NOT NULL,
                message_hash TEXT NOT NULL,
                full_message TEXT,
                sent_at TIMESTAMP WITH TIME ZONE NOT NULL,
                delivery_status TEXT DEFAULT 'pending',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(phone, message_hash)
            );
        """)
        
        # Create indexes for performance
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_sent_messages_phone 
            ON sent_messages(phone);
        """)
        
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_sent_messages_sent_at 
            ON sent_messages(sent_at);
        """)
        
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_status_history_lead_key 
            ON outreach_status_history(lead_key);
        """)
        
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_status_history_timestamp 
            ON outreach_status_history(timestamp_utc);
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_status_history_lead_key_timestamp_desc
            ON outreach_status_history(lead_key, timestamp_utc DESC);
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_status_history_lead_template_status
            ON outreach_status_history(lead_key, template, status);
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_status_history_lead_status
            ON outreach_status_history(lead_key, status);
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_latest_status_status_timestamp
            ON outreach_latest_status(status, timestamp_utc);
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_latest_status_template_status
            ON outreach_latest_status(template, status);
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_lead_flags_terminal
            ON outreach_lead_flags(has_terminal_status, lead_key);
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_template_flags_blocking
            ON outreach_template_status_flags(has_blocking_outcome, lead_key, template);
        """)

        cur.execute("""
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'outreach_leads'
            );
        """)
        outreach_leads_is_table = cur.fetchone()[0]
        if outreach_leads_is_table:
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_outreach_leads_lead_key_phone
                ON outreach_leads(lead_key, phone);
            """)

        cur.execute("""
            CREATE OR REPLACE FUNCTION sync_outreach_status_summaries()
            RETURNS TRIGGER AS $$
            BEGIN
                INSERT INTO outreach_latest_status (
                    lead_key, timestamp_utc, template, language, status, note, updated_at
                )
                VALUES (
                    NEW.lead_key, NEW.timestamp_utc, NEW.template, NEW.language, NEW.status, NEW.note, CURRENT_TIMESTAMP
                )
                ON CONFLICT (lead_key) DO UPDATE SET
                    timestamp_utc = EXCLUDED.timestamp_utc,
                    template = EXCLUDED.template,
                    language = EXCLUDED.language,
                    status = EXCLUDED.status,
                    note = EXCLUDED.note,
                    updated_at = CURRENT_TIMESTAMP
                WHERE outreach_latest_status.timestamp_utc <= EXCLUDED.timestamp_utc;

                IF NEW.status IN ('replied', 'closed_won', 'closed_lost') THEN
                    INSERT INTO outreach_lead_flags (lead_key, has_terminal_status, updated_at)
                    VALUES (NEW.lead_key, TRUE, CURRENT_TIMESTAMP)
                    ON CONFLICT (lead_key) DO UPDATE SET
                        has_terminal_status = TRUE,
                        updated_at = CURRENT_TIMESTAMP;
                END IF;

                IF NEW.template IN ('generic', 'no_website', 'outdated_website', 'booking', 'compliment_demo')
                   AND NEW.status IN (
                       'sent_by_user',
                       'automated_sent',
                       'duplicate_skipped',
                       'replied',
                       'followup_needed',
                       'closed_won',
                       'closed_lost'
                   ) THEN
                    INSERT INTO outreach_lead_flags (
                        lead_key, has_initial_outreach_outcome, updated_at
                    )
                    VALUES (NEW.lead_key, TRUE, CURRENT_TIMESTAMP)
                    ON CONFLICT (lead_key) DO UPDATE SET
                        has_initial_outreach_outcome = TRUE,
                        updated_at = CURRENT_TIMESTAMP;
                END IF;

                IF NEW.template IS NOT NULL AND NEW.status IN (
                    'sent_by_user',
                    'automated_sent',
                    'duplicate_skipped',
                    'replied',
                    'followup_needed',
                    'closed_won',
                    'closed_lost'
                ) THEN
                    INSERT INTO outreach_template_status_flags (
                        lead_key, template, has_blocking_outcome, updated_at
                    )
                    VALUES (NEW.lead_key, NEW.template, TRUE, CURRENT_TIMESTAMP)
                    ON CONFLICT (lead_key, template) DO UPDATE SET
                        has_blocking_outcome = TRUE,
                        updated_at = CURRENT_TIMESTAMP;
                END IF;

                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
        """)

        cur.execute("""
            DROP TRIGGER IF EXISTS trg_sync_outreach_latest_status ON outreach_status_history;
        """)

        cur.execute("""
            CREATE TRIGGER trg_sync_outreach_latest_status
            AFTER INSERT ON outreach_status_history
            FOR EACH ROW
            EXECUTE FUNCTION sync_outreach_status_summaries();
        """)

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
            WHERE outreach_latest_status.timestamp_utc <= EXCLUDED.timestamp_utc;
        """)

        cur.execute("""
            INSERT INTO outreach_lead_flags (lead_key, has_terminal_status)
            SELECT lead_key, BOOL_OR(status IN ('replied', 'closed_won', 'closed_lost'))
            FROM outreach_status_history
            GROUP BY lead_key
            HAVING BOOL_OR(status IN ('replied', 'closed_won', 'closed_lost'))
            ON CONFLICT (lead_key) DO UPDATE SET
                has_terminal_status = EXCLUDED.has_terminal_status,
                updated_at = CURRENT_TIMESTAMP;
        """)

        cur.execute("""
            INSERT INTO outreach_lead_flags (lead_key, has_initial_outreach_outcome)
            SELECT lead_key, BOOL_OR(
                template IN ('generic', 'no_website', 'outdated_website', 'booking', 'compliment_demo')
                AND status IN (
                    'sent_by_user',
                    'automated_sent',
                    'duplicate_skipped',
                    'replied',
                    'followup_needed',
                    'closed_won',
                    'closed_lost'
                )
            )
            FROM outreach_status_history
            GROUP BY lead_key
            HAVING BOOL_OR(
                template IN ('generic', 'no_website', 'outdated_website', 'booking', 'compliment_demo')
                AND status IN (
                    'sent_by_user',
                    'automated_sent',
                    'duplicate_skipped',
                    'replied',
                    'followup_needed',
                    'closed_won',
                    'closed_lost'
                )
            )
            ON CONFLICT (lead_key) DO UPDATE SET
                has_initial_outreach_outcome = EXCLUDED.has_initial_outreach_outcome,
                updated_at = CURRENT_TIMESTAMP;
        """)

        cur.execute("""
            INSERT INTO outreach_template_status_flags (lead_key, template, has_blocking_outcome)
            SELECT lead_key, template, BOOL_OR(status IN (
                'sent_by_user',
                'automated_sent',
                'duplicate_skipped',
                'replied',
                'followup_needed',
                'closed_won',
                'closed_lost'
            ))
            FROM outreach_status_history
            WHERE template IS NOT NULL
            GROUP BY lead_key, template
            HAVING BOOL_OR(status IN (
                'sent_by_user',
                'automated_sent',
                'duplicate_skipped',
                'replied',
                'followup_needed',
                'closed_won',
                'closed_lost'
            ))
            ON CONFLICT (lead_key, template) DO UPDATE SET
                has_blocking_outcome = EXCLUDED.has_blocking_outcome,
                updated_at = CURRENT_TIMESTAMP;
        """)
        
        # Create incoming_replies table for reply monitoring
        cur.execute("""
            CREATE TABLE IF NOT EXISTS incoming_replies (
                id SERIAL PRIMARY KEY,
                phone TEXT NOT NULL,
                message_text TEXT,
                received_at TIMESTAMP WITH TIME ZONE NOT NULL,
                message_hash TEXT,
                reply_status TEXT DEFAULT 'unread',
                responded_at TIMESTAMP WITH TIME ZONE,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        """)
        
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_incoming_replies_phone 
            ON incoming_replies(phone);
        """)
        
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_incoming_replies_status 
            ON incoming_replies(reply_status);
        """)
        
        conn.commit()
        print("Database schema created successfully!")
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Error setting up database: {e}")

if __name__ == "__main__":
    setup_database()
