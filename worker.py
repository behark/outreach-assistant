import time
import asyncio
import random
import psycopg2
import psycopg2.extras
from pathlib import Path
from whatsapp_sender import DuplicateMessage, send_whatsapp_message

DATABASE_URL = "postgresql://neondb_owner:npg_WESpO76YCcGH@ep-wispy-voice-aju8h352.c-3.us-east-2.aws.neon.tech/neondb?sslmode=require"
PROFILE_DIR = "/home/behar/.whatsapp-bot-profile-chrome"

# Porting buildMessage logic back to Python for the worker
TEMPLATES = {
    "generic": {
        "en": "Hi {contact_name}, I checked out {name}.\n\nYou do good work, but your online presence could bring you more {goal} with a cleaner layout and a stronger call to action.\n\nI build fast, professional websites for local businesses in 5-7 days.\n\nI noticed 2-3 things you could improve right away. Want me to send them here?",
        "sq": "Përshëndetje! E pashë {name} dhe më la përshtypje puna juaj.\n\nMendoj që me një prezencë më profesionale online mund të merrni më shumë {goal}.\n\nUnë krijoj faqe interneti për biznese lokale brenda 5-7 ditësh.\n\nVura re 2-3 gjëra që mund t'i përmirësoni menjëherë. Dëshironi t'jua dërgoj këtu?"
    },
    "no_website": {
        "en": "Hi {contact_name}, I came across {name} and noticed you do not have a proper website yet.\n\nA lot of local customers search online before they call or visit. I build simple, professional websites for local businesses that help them look credible and get more inquiries.\n\nIf you want, I can send you a quick idea for what your website could look like.",
        "sq": "Përshëndetje! E pashë {name} dhe vura re që ende nuk keni një website profesional.\n\nShumë klientë kërkojnë online para se të telefonojnë ose të vizitojnë biznesin. Një faqe e thjeshtë dhe profesionale ju ndihmon të dukeni më serioz dhe të merrni më shumë kërkesa.\n\nNëse dëshironi, mund t'ju dërgoj një ide të shpejtë se si mund të duket faqja juaj."
    },
    "outdated_website": {
        "en": "Hi {contact_name}, I checked the website for {name}.\n\nYour business looks solid, but the website feels outdated and may be costing you trust and leads.\n\nI help local businesses redesign their sites into something modern, mobile-friendly, and focused on getting more {goal}.\n\nIf you want, I can send you 3 specific improvements I would make.",
        "sq": "Përshëndetje! E kontrollova faqen e {name}.\n\nBiznesi juaj duket serioz, por faqja aktuale mund të jetë duke ju humbur besim dhe klientë potencialë.\n\nUnë ridizajnoj faqe për biznese lokale në diçka moderne, të pastër dhe të optimizuar për telefon.\n\nNëse dëshironi, mund t'ju dërgoj 3 përmirësime konkrete që do t'i bëja."
    },
    "booking": {
        "en": "Hi {contact_name}, I came across {name}.\n\nYou look like the kind of business that would benefit from a website built around bookings, not just information.\n\nI design websites for local businesses that make it easier for customers to find you, trust you, and book faster.\n\nWant me to send a quick idea tailored to your business?",
        "sq": "Përshëndetje! E pashë {name}.\n\nDuket si biznes që do të përfitonte shumë nga një website i ndërtuar për rezervime, jo vetëm për informacion.\n\nUnë krijoj faqe që i ndihmojnë klientët t'ju gjejnë më lehtë, t'ju besojnë më shpejt dhe të rezervojnë pa humbur kohë.\n\nDëshironi t'ju dërgoj një ide të shpejtë të përshtatur për biznesin tuaj?"
    },
    "followup_1": {
        "en": "Hi {contact_name}, just following up on my last message about {name}.\n\nI had a few ideas for how you could improve your online presence and get more {goal}.\n\nIf you want, I can send them in one short message. No pressure.",
        "sq": "Përshëndetje! Po ju shkruaj shkurt si vazhdim i mesazhit tim të fundit për {name}.\n\nKam disa ide të thjeshta se si mund ta përmirësoni prezencën online dhe të merrni më shumë {goal}.\n\nNëse dëshironi, mund t'jua dërgoj në një mesazh të shkurtër. Pa obligim."
    },
    "followup_2": {
        "en": "Hi {contact_name}, one last message from me about {name}.\n\nI help local businesses get a professional website live in 5-7 days, and I think you would be a strong fit.\n\nIf now is not the right time, no problem. If you want, I can still send you a few free suggestions you can use anytime.",
        "sq": "Përshëndetje! Edhe një mesazh i fundit nga ana ime për {name}.\n\nUnë ndihmoj bizneset lokale të dalin online me një website profesional në 5-7 ditë dhe mendoj se do t'ju përshtatej mirë.\n\nNëse tani nuk është momenti i duhur, nuk ka problem. Nëse dëshironi, mund t'ju dërgoj disa sugjerime falas që mund t'i përdorni kur të doni."
    },
    "reply_positive": {
        "en": "Perfect.\n\nI took a quick look and here are 3 improvements I would suggest for {name}:\n1. Stronger headline and call to action\n2. Cleaner mobile layout\n3. Better structure for trust and inquiries\n\nIf you want, I can send you the package I would recommend for your business.",
        "sq": "Perfekt.\n\nI hodha një sy të shpejtë dhe këto janë 3 përmirësime që do t'i sugjeroja për {name}:\n1. Titull dhe thirrje më e fortë për veprim\n2. Pamje më e pastër në telefon\n3. Strukturë më e mirë për besim dhe kërkesa\n\nNëse dëshironi, mund t'ju dërgoj paketën që do t'ju rekomandoja për biznesin tuaj."
    }
}

def infer_goal(category):
    cat = (category or "").lower()
    if any(k in cat for k in ["dent", "doctor", "clinic", "salon", "barber", "spa", "gym"]): return "bookings"
    if any(k in cat for k in ["restaurant", "cafe", "food"]): return "orders"
    return "inquiries"

def get_message(lead_data, template_name, language):
    # Simplified version for the worker
    template = TEMPLATES.get(template_name, TEMPLATES["generic"]).get(language, TEMPLATES["generic"]["sq"])
    msg = template.format(
        contact_name=lead_data["name"],
        name=lead_data["name"],
        goal=infer_goal(lead_data["category"])
    )
    return msg

async def process_queue():
    while True:
        print("\n--- Polling Neon DB for queue ---")
        try:
            conn = psycopg2.connect(DATABASE_URL)
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            
            # Atomic pickup of leads to prevent duplicates if multiple workers run.
            # We "lock" the lead by inserting a 'sending' status in a CTE.
            cur.execute("""
                WITH latest_statuses AS (
                    SELECT DISTINCT ON (lead_key) lead_key, status, template, language, timestamp_utc
                    FROM outreach_status_history
                    ORDER BY lead_key, timestamp_utc DESC
                ),
                target_leads AS (
                    SELECT l.id as lead_id, l.lead_key, s.template, s.language
                    FROM outreach_leads l
                    JOIN latest_statuses s ON l.lead_key = s.lead_key
                    WHERE (s.status IN ('queued_for_sending', 'failed') OR (s.status = 'sending' AND s.timestamp_utc < CURRENT_TIMESTAMP - INTERVAL '20 minutes'))
                      AND l.phone IS NOT NULL AND l.phone != ''
                      AND NOT EXISTS (
                          SELECT 1
                          FROM outreach_status_history h2
                          WHERE h2.lead_key = l.lead_key
                            AND h2.template = s.template
                            AND h2.status IN (
                                'sent_by_user',
                                'duplicate_skipped',
                                'replied',
                                'followup_needed',
                                'closed_won',
                                'closed_lost'
                            )
                      )
                      AND NOT EXISTS (
                          SELECT 1
                          FROM outreach_status_history h3
                          WHERE h3.lead_key = l.lead_key
                            AND h3.status IN ('replied', 'closed_won', 'closed_lost')
                      )
                    ORDER BY s.timestamp_utc ASC
                    LIMIT 5
                    FOR UPDATE OF l SKIP LOCKED
                ),
                locked_rows AS (
                    INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
                    SELECT lead_key, CURRENT_TIMESTAMP, 'sending', template, language, 'Worker locked this lead for sending'
                    FROM target_leads
                    RETURNING lead_key
                )
                SELECT l.*, t.template, t.language
                FROM outreach_leads l
                JOIN target_leads t ON l.lead_key = t.lead_key
                JOIN locked_rows lr ON l.lead_key = lr.lead_key;
            """)
            conn.commit()
            
            queued_leads = cur.fetchall()
            cur.close()
            conn.close()
            
            if not queued_leads:
                print("No leads in queue. Sleeping for 60s...")
                await asyncio.sleep(60)
                continue
                
            print(f"Found {len(queued_leads)} leads to process.")
            
            for lead in queued_leads:
                if not lead.get("phone"):
                    print(f"[{lead['lead_key']}] Skipping {lead['name']} — no phone number.")
                    continue

                print(f"[{lead['lead_key']}] Sending automated message to {lead['name']} ({lead['phone']})...")
                message = get_message(lead, lead["template"], lead["language"])
                
                try:
                    await send_whatsapp_message(PROFILE_DIR, lead["phone"], message)
                    
                    # Update status in DB
                    conn = psycopg2.connect(DATABASE_URL)
                    cur = conn.cursor()
                    cur.execute("""
                        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
                        VALUES (%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)
                    """, (lead["lead_key"], "sent_by_user", lead["template"], lead["language"], "Sent by automated worker"))
                    conn.commit()
                    cur.close()
                    conn.close()
                    print(f"Successfully sent and updated {lead['name']}")
                    
                except DuplicateMessage as e:
                    print(f"Skipped duplicate send for {lead['name']}: {e}")
                    conn = psycopg2.connect(DATABASE_URL)
                    cur = conn.cursor()
                    cur.execute("""
                        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
                        VALUES (%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)
                    """, (lead["lead_key"], "duplicate_skipped", lead["template"], lead["language"], "Duplicate outgoing message detected in WhatsApp chat"))
                    conn.commit()
                    cur.close()
                    conn.close()

                except Exception as e:
                    error_msg = str(e)
                    print(f"Failed to send to {lead['name']}: {error_msg}")
                    new_status = "failed"
                    if "INVALID_NUMBER" in error_msg:
                        new_status = "invalid_number"
                    
                    conn = psycopg2.connect(DATABASE_URL)
                    cur = conn.cursor()
                    cur.execute("""
                        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
                        VALUES (%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)
                    """, (lead["lead_key"], new_status, lead["template"], lead["language"], f"Worker error: {error_msg}"))
                    conn.commit()
                    cur.close()
                    conn.close()
                
                # Wait time between leads to avoid WhatsApp ban
                delay = random.randint(45, 90)
                print(f"Sleeping {delay}s to simulate human behavior...")
                await asyncio.sleep(delay)
                
        except Exception as e:
            print(f"Queue processor error: {e}")
            await asyncio.sleep(60)

if __name__ == "__main__":
    print("Outreach Assistant Worker started. Base Directory: /home/behar/outreach-assistant")
    asyncio.run(process_queue())
