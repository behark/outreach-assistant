"""
Send N leads with SAFETY LIMITS - designed for single phone number operation.
Usage: python send_now.py [n]   (default 3, max 10)

SAFETY FEATURES:
- Respects daily cap (max 40/day across all tools)
- Minimum 60s delay between messages (even in "urgent" mode)
- Max 10 messages per run (prevents accidents)
- Circuit breaker: stops after 3 failures
- Warm-up velocity: first messages have longer delays
"""
import sys, asyncio, random
import datetime
from zoneinfo import ZoneInfo
import psycopg2, psycopg2.extras
from worker import (
    AUTOMATED_SENT_STATUS,
    DATABASE_URL,
    INITIAL_OUTREACH_TEMPLATES,
    PROFILE_DIR,
    DAILY_CAP,
    MANUAL_SENT_STATUS,
    TZ,
    get_message_hash,
    get_message,
    is_probable_whatsapp_number,
    normalize_phone,
)
from whatsapp_sender import DuplicateMessage, send_whatsapp_message

# SAFETY LIMITS for single phone number
MAX_PER_RUN = 10          # Hard limit per script run
DEFAULT_N = 3             # Conservative default
MIN_DELAY_SECONDS = 60    # Even urgent sends need breathing room
MAX_FAILURES_BEFORE_STOP = 3  # Circuit breaker

# Velocity warm-up curve (message # -> min delay, max delay)
WARMUP_DELAYS = [
    (180, 300),  # Messages 1-3: 3-5 min (very cautious)
    (120, 180),  # Messages 4-6: 2-3 min
    (90, 120),   # Messages 7-10: 1.5-2 min
    (60, 90),    # Messages 11+: 1-1.5 min
]

def get_delay_for_message_number(msg_num: int) -> int:
    """Get delay range based on message position in sequence."""
    idx = min((msg_num - 1) // 3, len(WARMUP_DELAYS) - 1)
    min_delay, max_delay = WARMUP_DELAYS[idx]
    return random.randint(min_delay, max_delay)

def get_today_sent_count() -> int:
    """Check how many messages sent today via DB."""
    try:
        conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
        cur = conn.cursor()
        cur.execute("""
            SELECT COUNT(*) FROM outreach_status_history
            WHERE status IN (%s, %s)
              AND timestamp_utc >= CURRENT_DATE
              AND timestamp_utc < CURRENT_DATE + INTERVAL '1 day'
        """, (MANUAL_SENT_STATUS, AUTOMATED_SENT_STATUS))
        count = cur.fetchone()[0]
        cur.close()
        conn.close()
        return count
    except Exception as e:
        print(f"Warning: Could not check daily count: {e}")
        return 999  # Assume high if can't check


def fetch_queue_batch(limit: int):
    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SET statement_timeout TO 15000")
    cur.execute("""
        WITH
        target_leads AS (
            SELECT l.lead_key, s.template, s.language, s.timestamp_utc
            FROM outreach_leads l
            JOIN outreach_latest_status s ON l.lead_key = s.lead_key
            LEFT JOIN outreach_template_status_flags tf
              ON tf.lead_key = l.lead_key
             AND tf.template = s.template
            LEFT JOIN outreach_lead_flags lf
              ON lf.lead_key = l.lead_key
            WHERE (s.status IN ('queued_for_sending', 'failed')
                   OR (s.status = 'sending' AND s.timestamp_utc < CURRENT_TIMESTAMP - INTERVAL '20 minutes'))
              AND l.phone IS NOT NULL AND l.phone != ''
              AND COALESCE(tf.has_blocking_outcome, FALSE) = FALSE
              AND COALESCE(lf.has_terminal_status, FALSE) = FALSE
              AND NOT (
                  s.template = ANY(%s)
                  AND EXISTS (
                      SELECT 1
                      FROM sent_messages sm
                      WHERE sm.phone = regexp_replace(COALESCE(l.phone, ''), '\\D', '', 'g')
                  )
              )
              AND NOT (
                  s.template = ANY(%s)
                  AND COALESCE(lf.has_initial_outreach_outcome, FALSE) = TRUE
              )
            ORDER BY s.timestamp_utc ASC
            LIMIT %s
            FOR UPDATE OF l SKIP LOCKED
        ),
        locked AS (
            INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
            SELECT lead_key, CURRENT_TIMESTAMP, 'sending', template, language, 'send_now.py lock'
            FROM target_leads RETURNING lead_key
        )
        SELECT l.*, t.template, t.language
        FROM outreach_leads l
        JOIN target_leads t ON l.lead_key = t.lead_key
        JOIN locked lk ON l.lead_key = lk.lead_key
        ORDER BY t.timestamp_utc ASC
    """, (list(INITIAL_OUTREACH_TEMPLATES), list(INITIAL_OUTREACH_TEMPLATES), limit))
    leads = cur.fetchall()
    conn.commit()
    cur.close()
    conn.close()
    random.shuffle(leads)
    return leads

# Parse and enforce limits
requested_n = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_N
N = min(requested_n, MAX_PER_RUN)

if requested_n > MAX_PER_RUN:
    print(f"⚠️  Requested {requested_n} but limited to {MAX_PER_RUN} for safety")


async def main():
    global N
    
    # SAFETY CHECK 1: Daily cap
    today_sent = get_today_sent_count()
    remaining = DAILY_CAP - today_sent
    
    if today_sent >= DAILY_CAP:
        print(f"❌ Daily cap reached ({today_sent}/{DAILY_CAP}). Stopping.")
        print("   Resume tomorrow or increase DAILY_CAP in worker.py if needed.")
        return
    
    if remaining < N:
        print(f"⚠️  Only {remaining} messages remaining today (cap: {DAILY_CAP})")
        proceed = input(f"   Adjust to {remaining} messages? (y/n): ").strip().lower()
        if proceed != 'y':
            print("Cancelled.")
            return
        N = remaining
    
    print(f"📊 Today sent: {today_sent}/{DAILY_CAP}, sending {N} now...")
    print(f"⏱️  Warm-up delays active (first msgs: 3-5min, later: 1-2min)")
    
    leads = fetch_queue_batch(N)

    if not leads:
        print("No queued leads available.")
        return

    # Circuit breaker state
    consecutive_failures = 0
    
    print(f"🚀 Sending {len(leads)} leads with warm-up delays...\n")
    
    for i, lead in enumerate(leads, 1):
        # CIRCUIT BREAKER: Stop if too many failures
        if consecutive_failures >= MAX_FAILURES_BEFORE_STOP:
            print(f"\n🛑 CIRCUIT BREAKER: {consecutive_failures} consecutive failures. Stopping to protect account.")
            print("   Check phone number, Chrome session, or WhatsApp Web status.")
            break
        
        print(f"[{i}/{len(leads)}] {lead['name']} ({lead['phone']})")
        message = get_message(lead, lead["template"], lead["language"])

        if not is_probable_whatsapp_number(lead["phone"]):
            status = "invalid_number"
            note = "Probable landline/non-WhatsApp number based on phone pattern"
            print("  ~ Skipped as probable landline/non-WhatsApp number")
            consecutive_failures = 0
        else:
        
            try:
                await send_whatsapp_message(
                    PROFILE_DIR,
                    lead["phone"],
                    message,
                    block_if_any_outgoing=lead["template"] in INITIAL_OUTREACH_TEMPLATES,
                )
                status, note = AUTOMATED_SENT_STATUS, "Sent by send_now.py (safe mode)"
                print(f"  ✓ Sent")
                consecutive_failures = 0  # Reset on success
            except DuplicateMessage as e:
                status, note = "duplicate_skipped", f"Duplicate: {e}"
                print(f"  ~ Duplicate skipped (not counted against cap)")
            except Exception as e:
                consecutive_failures += 1
                status, note = "failed", f"Error: {e}"
                print(f"  ✗ Failed ({consecutive_failures}/{MAX_FAILURES_BEFORE_STOP}): {e}")

        # Log to DB
        conn = psycopg2.connect(DATABASE_URL, connect_timeout=30)
        cur = conn.cursor()
        if status == AUTOMATED_SENT_STATUS:
            cur.execute("""
                INSERT INTO sent_messages (phone, message_hash, full_message, sent_at, delivery_status)
                VALUES (%s, %s, %s, CURRENT_TIMESTAMP, 'acknowledged')
                ON CONFLICT (phone, message_hash) DO UPDATE SET
                    full_message = EXCLUDED.full_message,
                    sent_at = EXCLUDED.sent_at,
                    delivery_status = EXCLUDED.delivery_status
            """, (normalize_phone(lead["phone"]), get_message_hash(message), message))
        cur.execute("""
            INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
            VALUES (%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)
        """, (lead["lead_key"], status, lead["template"], lead["language"], note))
        conn.commit(); cur.close(); conn.close()

        # WARM-UP DELAY: Variable based on position in sequence
        if i < len(leads):
            delay = get_delay_for_message_number(i + 1)  # Next message's delay
            delay_min = delay // 60
            print(f"  ⏱️  Warm-up delay: {delay_min}min...")
            await asyncio.sleep(delay)

    print(f"\n✅ Done. Sent {len(leads)} messages with safety margins.")

asyncio.run(main())
