#!/usr/bin/env python3
"""
Reply Monitor & Auto-Responder
Tracks incoming WhatsApp replies and responds automatically 1-3 hours later to appear human.
Prevents the "ghost bot" pattern that triggers WhatsApp bans.
"""

import asyncio
import random
import datetime
import hashlib
from zoneinfo import ZoneInfo
import psycopg2
import psycopg2.extras
from whatsapp_sender import send_whatsapp_message

DATABASE_URL = "postgresql://neondb_owner:npg_WESpO76YCcGH@ep-wispy-voice-aju8h352.c-3.us-east-2.aws.neon.tech/neondb?sslmode=require"
PROFILE_DIR = "/home/behar/.whatsapp-bot-profile-chrome"

TZ = ZoneInfo("Europe/Belgrade")
BUSINESS_HOURS = (9, 20)


REPLY_TEMPLATES = {
    "en": [
        "Thanks for getting back to me! When would be a good time to chat?",
        "Great to hear from you! Let me know what works best for you.",
        "Appreciate the response. Free for a quick call this week?",
        "Awesome! Are you interested in learning more?",
        "Thanks for the message. Happy to help — what questions do you have?",
    ],
    "sq": [
        "Faleminderit që u përgjigje! Kur të ke kohë të bisedojmë?",
        "Mirë të të nge përgjigje! Më thua kur të shtatë më mirë.",
        "Vlerësoj përgjigjen. Ke kohë për një bisedë të shpejtë këtë javë?",
        "Awesome! A të intereson të mësosh më shumë?",
        "Faleminderit! Gati të ndihmoj — çka dëshiron të dish?",
    ]
}


def get_reply_message(language: str = "sq") -> str:
    """Get a random reply template."""
    templates = REPLY_TEMPLATES.get(language, REPLY_TEMPLATES["sq"])
    return random.choice(templates)


def get_message_hash(message: str) -> str:
    """Generate a hash of the message."""
    return hashlib.sha256(message.encode()).hexdigest()


async def monitor_replies():
    """
    Poll incoming replies and auto-respond.
    This monitors the database for new replies and schedules responses.
    """
    print("Reply Monitor started.")
    
    while True:
        try:
            # Check for unread replies
            conn = psycopg2.connect(DATABASE_URL)
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            
            cur.execute("""
                SELECT * FROM incoming_replies
                WHERE reply_status = 'unread'
                  AND received_at > CURRENT_TIMESTAMP - INTERVAL '30 days'
                ORDER BY received_at ASC
                LIMIT 10
            """)
            
            unread_replies = cur.fetchall()
            cur.close()
            conn.close()
            
            if not unread_replies:
                # No unread replies yet
                await asyncio.sleep(300)  # Check every 5 minutes
                continue
            
            print(f"Found {len(unread_replies)} unread replies to process.")
            
            for reply in unread_replies:
                phone = reply["phone"]
                received_at = reply["received_at"]
                
                # Schedule response 1-3 hours after receiving the reply
                delay_minutes = random.randint(60, 180)
                response_time = received_at + datetime.timedelta(minutes=delay_minutes)
                now = datetime.datetime.now(TZ)
                
                # Calculate seconds to wait
                if response_time > now:
                    seconds_to_wait = int((response_time - now).total_seconds())
                    print(f"[{phone}] Reply received. Scheduling auto-response in {delay_minutes} min ({seconds_to_wait}s)...")
                    
                    # Mark as pending response
                    conn = psycopg2.connect(DATABASE_URL)
                    cur = conn.cursor()
                    cur.execute("""
                        UPDATE incoming_replies
                        SET reply_status = 'pending_response'
                        WHERE id = %s
                    """, (reply["id"],))
                    conn.commit()
                    cur.close()
                    conn.close()
                    
                    # Wait and then respond
                    await asyncio.sleep(seconds_to_wait)
                    
                    # Send auto-response
                    response_msg = get_reply_message("sq")  # Default to Albanian
                    
                    try:
                        await send_whatsapp_message(PROFILE_DIR, phone, response_msg)
                        
                        # Mark reply as responded
                        conn = psycopg2.connect(DATABASE_URL)
                        cur = conn.cursor()
                        cur.execute("""
                            UPDATE incoming_replies
                            SET reply_status = 'responded',
                                responded_at = CURRENT_TIMESTAMP
                            WHERE id = %s
                        """, (reply["id"],))
                        conn.commit()
                        cur.close()
                        conn.close()
                        
                        print(f"[{phone}] Auto-response sent successfully.")
                        
                    except Exception as e:
                        print(f"[{phone}] Failed to auto-respond: {e}")
                        
                        # Mark as failed
                        conn = psycopg2.connect(DATABASE_URL)
                        cur = conn.cursor()
                        cur.execute("""
                            UPDATE incoming_replies
                            SET reply_status = 'response_failed'
                            WHERE id = %s
                        """, (reply["id"],))
                        conn.commit()
                        cur.close()
                        conn.close()
                else:
                    # Response time is in the past, respond immediately
                    print(f"[{phone}] Overdue response. Sending now...")
                    response_msg = get_reply_message("sq")
                    
                    try:
                        await send_whatsapp_message(PROFILE_DIR, phone, response_msg)
                        
                        conn = psycopg2.connect(DATABASE_URL)
                        cur = conn.cursor()
                        cur.execute("""
                            UPDATE incoming_replies
                            SET reply_status = 'responded',
                                responded_at = CURRENT_TIMESTAMP
                            WHERE id = %s
                        """, (reply["id"],))
                        conn.commit()
                        cur.close()
                        conn.close()
                        
                        print(f"[{phone}] Overdue response sent.")
                        
                    except Exception as e:
                        print(f"[{phone}] Failed to send overdue response: {e}")
                
                # Small delay between processing replies
                await asyncio.sleep(5)
        
        except Exception as e:
            print(f"Reply monitor error: {e}")
            await asyncio.sleep(60)


async def manual_reply_detector():
    """
    Periodically check if user manually replied to any recent messages.
    This is a simplified implementation — in production you'd use WhatsApp Web API/Playwright
    to monitor the chat interface for new replies.
    
    For now, this is a placeholder that you would call after manually checking WhatsApp.
    """
    # NOTE: Detecting automated replies from WhatsApp Web is complex and fragile.
    # Current recommendation: Use this service to auto-respond to detected replies
    # via your own monitoring (manual or via a webhook from another system).
    pass


if __name__ == "__main__":
    print("Starting Reply Monitor Service...")
    print(f"Timezone: {TZ}")
    asyncio.run(monitor_replies())
