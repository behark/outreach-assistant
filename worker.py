import time
import asyncio
import random
import datetime
import hashlib
from zoneinfo import ZoneInfo
import psycopg2
import psycopg2.extras
from pathlib import Path
from whatsapp_sender import DuplicateMessage, send_whatsapp_message
from templates import get_random_template, TEMPLATES

DATABASE_URL = "postgresql://neondb_owner:npg_WESpO76YCcGH@ep-wispy-voice-aju8h352.c-3.us-east-2.aws.neon.tech/neondb?sslmode=require"
PROFILE_DIR = "/home/behar/.whatsapp-bot-profile-chrome"
AUTOMATED_SENT_STATUS = "automated_sent"
MANUAL_SENT_STATUS = "sent_by_user"
OUTBOUND_SENT_STATUSES = (MANUAL_SENT_STATUS, AUTOMATED_SENT_STATUS)
INITIAL_OUTREACH_TEMPLATES = (
    "generic",
    "no_website",
    "outdated_website",
    "booking",
    "compliment_demo",
)

# --- Anti-ban pacing ---
TZ = ZoneInfo("Europe/Belgrade")  # Kosovo is on Belgrade time
BUSINESS_HOURS = (9, 20)          # 09:00 – 20:00 local
WEEKEND_HOURS = (10, 18)          # Shorter window on weekends (more natural)
WEEKEND_CHANCE = 0.20             # 20% chance to send on weekends
DAILY_CAP = 40                    # hard cap across a calendar day
BATCH_SIZE = 12                   # messages before a long pause
BATCH_PAUSE_RANGE = (1800, 2700)  # 30-45 min between batches

# Velocity warm-up: First messages of the day have LONGER delays
# This mimics human "getting into the groove" behavior
WARMUP_DELAYS = [
    (180, 300),  # Messages 1-3: 3-5 min (extra cautious start)
    (120, 180),  # Messages 4-6: 2-3 min
    (90, 150),   # Messages 7-12: 1.5-2.5 min
    (90, 180),   # Messages 13+: normal range
]

# Circuit breaker settings
MAX_CONSECUTIVE_FAILURES = 3      # Stop after this many failures
_failure_count = 0                # Track consecutive failures
_cooldown_until = None            # Timestamp when we can resume

# Mutable state for this worker instance
_sent_today = 0
_sent_today_date = None
_batch_counter = 0
_messages_this_session = 0        # Track for warm-up curve
_attempts_this_session = 0
_weekend_send_allowed = None
_weekend_send_allowed_date = None


def _reset_daily_counter_if_needed():
    global _sent_today, _sent_today_date, _weekend_send_allowed, _weekend_send_allowed_date, _attempts_this_session
    today = datetime.datetime.now(TZ).date()
    if _sent_today_date != today:
        _sent_today_date = today
        _sent_today = 0
        _attempts_this_session = 0
    if _weekend_send_allowed_date != today:
        _weekend_send_allowed_date = today
        _weekend_send_allowed = random.random() <= WEEKEND_CHANCE


def _in_business_hours() -> bool:
    """Check if we're in allowed sending hours, with weekend randomization."""
    now = datetime.datetime.now(TZ)
    weekday = now.weekday()  # 0=Monday, 6=Sunday
    
    # Weekend logic: 20% chance to allow Saturday/Sunday sends
    is_weekend = weekday >= 5
    if is_weekend:
        if not _weekend_send_allowed:
            return False  # Skip this weekend hour
        # Use shorter weekend window
        return WEEKEND_HOURS[0] <= now.hour < WEEKEND_HOURS[1]
    
    # Normal weekday hours
    return BUSINESS_HOURS[0] <= now.hour < BUSINESS_HOURS[1]


def _get_delay_for_message_number(msg_num: int) -> int:
    """Get randomized delay based on message position (warm-up curve)."""
    idx = min((msg_num - 1) // 3, len(WARMUP_DELAYS) - 1)
    min_delay, max_delay = WARMUP_DELAYS[idx]
    return random.randint(min_delay, max_delay)


def _seconds_until_business_hours_start() -> int:
    now = datetime.datetime.now(TZ)
    target = now.replace(hour=BUSINESS_HOURS[0], minute=random.randint(0, 30), second=0, microsecond=0)
    if now.hour >= BUSINESS_HOURS[1]:
        target = target + datetime.timedelta(days=1)
    elif now.hour < BUSINESS_HOURS[0]:
        pass  # target already today
    else:
        return 0
    return max(60, int((target - now).total_seconds()))

# Templates now imported from templates.py
# This prevents duplication and allows easy variant management

def infer_goal(category):
    cat = (category or "").lower()
    if any(k in cat for k in ["dent", "doctor", "clinic", "salon", "barber", "spa", "gym"]): return "bookings"
    if any(k in cat for k in ["restaurant", "cafe", "food"]): return "orders"
    return "inquiries"


def normalize_phone(phone: str) -> str:
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    return digits


def is_probable_whatsapp_number(phone: str) -> bool:
    digits = normalize_phone(phone)
    if not digits:
        return False
    if digits.startswith("431"):
        return False
    if digits.startswith("43"):
        return digits.startswith("436")
    return True


def get_message_hash(message: str) -> str:
    """Generate a hash of the message for duplicate detection."""
    return hashlib.sha256(message.encode()).hexdigest()


def is_duplicate_message(conn, phone: str, message: str) -> bool:
    """Check if this exact message was sent to this phone in the last 24 hours."""
    try:
        normalized_phone = normalize_phone(phone)
        msg_hash = get_message_hash(message)
        cur = conn.cursor()
        cur.execute("""
            SELECT COUNT(*) as count FROM sent_messages
            WHERE phone = %s
              AND message_hash = %s
              AND sent_at > CURRENT_TIMESTAMP - INTERVAL '24 hours'
        """, (normalized_phone, msg_hash))
        result = cur.fetchone()
        cur.close()
        return result[0] > 0 if result else False
    except Exception as e:
        print(f"Warning: duplicate check failed: {e}")
        return False


def get_message(lead_data, template_name, language):
    """Get a random message variant from the templates."""
    template = get_random_template(template_name, language)
    return template.format(
        contact_name=lead_data["name"],
        name=lead_data["name"],
        goal=infer_goal(lead_data["category"]),
    )


def fetch_queue_batch(limit: int = 5):
    """Pick a batch of eligible leads and atomically mark them as sending."""
    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SET statement_timeout TO 15000")
    cur.execute("SET lock_timeout TO 5000")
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
        locked_rows AS (
            INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
            SELECT lead_key, CURRENT_TIMESTAMP, 'sending', template, language, 'Worker locked this lead for sending'
            FROM target_leads
            RETURNING lead_key
        )
        SELECT l.*, t.template, t.language
        FROM outreach_leads l
        JOIN target_leads t ON l.lead_key = t.lead_key
        JOIN locked_rows lr ON l.lead_key = lr.lead_key
        ORDER BY t.timestamp_utc ASC
    """, (list(INITIAL_OUTREACH_TEMPLATES), list(INITIAL_OUTREACH_TEMPLATES), limit))
    rows = cur.fetchall()
    conn.commit()
    cur.close()
    conn.close()
    random.shuffle(rows)
    return rows


def get_queue_diagnostics():
    """Return a small latest-status snapshot for operator visibility."""
    try:
        conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SET statement_timeout TO 5000")
        cur.execute("""
            SELECT status, COUNT(*) AS count
            FROM outreach_latest_status
            WHERE status IN ('queued_for_sending', 'sending', 'failed', 'duplicate_skipped', 'invalid_number')
            GROUP BY status
            ORDER BY count DESC, status ASC
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return rows
    except Exception as exc:
        return [{"status": "diagnostics_unavailable", "count": str(exc)}]

async def process_queue():
    global _sent_today, _batch_counter, _messages_this_session, _attempts_this_session, _failure_count, _cooldown_until
    
    while True:
        _reset_daily_counter_if_needed()

        # CIRCUIT BREAKER: Check if we're in cooldown period
        if _cooldown_until and datetime.datetime.now(TZ) < _cooldown_until:
            wait_s = int((_cooldown_until - datetime.datetime.now(TZ)).total_seconds())
            print(f"🛡️  Circuit breaker active. Cooling down for {wait_s//60} more minutes...")
            await asyncio.sleep(min(wait_s, 300))  # Check every 5 min
            continue
        elif _cooldown_until:
            print(f"✅ Cooldown period ended. Resuming operations.")
            _cooldown_until = None
            _failure_count = 0

        if not _in_business_hours():
            wait_s = _seconds_until_business_hours_start()
            now = datetime.datetime.now(TZ)
            is_weekend = now.weekday() >= 5
            hours_label = "Weekend" if is_weekend else "Business"
            print(f"⏰ Outside {hours_label} hours. Sleeping {wait_s//60}min...")
            await asyncio.sleep(wait_s)
            continue

        if _sent_today >= DAILY_CAP:
            wait_s = _seconds_until_business_hours_start()  # next day window
            print(f"📊 Daily cap reached ({_sent_today}/{DAILY_CAP}). Sleeping until tomorrow...")
            _messages_this_session = 0  # Reset session counter for tomorrow
            _attempts_this_session = 0
            await asyncio.sleep(wait_s)
            continue
        
        # Reset session counter if it's a new day
        if _messages_this_session == 0 and _sent_today > 0:
            print(f"🌅 New session started. Warm-up delays active (first msgs: 3-5min).")

        print(f"\n--- Polling Neon DB for queue (sent today: {_sent_today}/{DAILY_CAP}) ---")
        try:
            queued_leads = fetch_queue_batch(limit=5)
            
            if not queued_leads:
                print("No leads in queue. Sleeping for 60s...")
                diagnostics = get_queue_diagnostics()
                if diagnostics:
                    print("Queue snapshot:", ", ".join(f"{row['status']}={row['count']}" for row in diagnostics))
                await asyncio.sleep(60)
                continue
                
            print(f"Found {len(queued_leads)} leads to process.")
            
            for lead in queued_leads:
                if not lead.get("phone"):
                    print(f"[{lead['lead_key']}] Skipping {lead['name']} — no phone number.")
                    continue

                # CIRCUIT BREAKER: Stop if too many failures
                if _failure_count >= MAX_CONSECUTIVE_FAILURES:
                    # Exponential backoff: 1hr, 2hr, 4hr based on severity
                    cooldown_hours = min(2 ** (_failure_count - MAX_CONSECUTIVE_FAILURES), 8)
                    _cooldown_until = datetime.datetime.now(TZ) + datetime.timedelta(hours=cooldown_hours)
                    print(f"\n🛑 CIRCUIT BREAKER: {_failure_count} consecutive failures. Entering {cooldown_hours}h cooldown to protect account.")
                    print("   Check: Chrome running? WhatsApp Web logged in? Phone number valid?")
                    break
                
                next_message_number = _attempts_this_session + 1
                print(f"[{lead['lead_key']}] Sending to {lead['name']} (msg #{next_message_number} today, #{_sent_today+1}/{DAILY_CAP})")
                message = get_message(lead, lead["template"], lead["language"])
                _attempts_this_session += 1

                if not is_probable_whatsapp_number(lead["phone"]):
                    print(f"[{lead['lead_key']}] Skipping {lead['name']} — probable landline/non-WhatsApp number.")
                    conn = psycopg2.connect(DATABASE_URL)
                    cur = conn.cursor()
                    cur.execute("""
                        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
                        VALUES (%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)
                    """, (
                        lead["lead_key"],
                        "invalid_number",
                        lead["template"],
                        lead["language"],
                        "Probable landline/non-WhatsApp number based on phone pattern",
                    ))
                    conn.commit()
                    cur.close()
                    conn.close()
                    print(f"[{lead['lead_key']}] Status updated: invalid_number (pre-send validation)")
                    continue
                
                # Check for duplicate message via DB BEFORE sending
                conn = psycopg2.connect(DATABASE_URL)
                if is_duplicate_message(conn, lead["phone"], message):
                    print(f"[{lead['lead_key']}] Duplicate message detected (DB check). Skipping {lead['name']}.")
                    cur = conn.cursor()
                    cur.execute("""
                        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
                        VALUES (%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)
                    """, (lead["lead_key"], "duplicate_skipped", lead["template"], lead["language"], "Duplicate detected via database check"))
                    conn.commit()
                    cur.close()
                    conn.close()
                    print(f"[{lead['lead_key']}] Status updated: duplicate_skipped (database duplicate)")
                    continue
                conn.close()
                
                try:
                    await send_whatsapp_message(
                        PROFILE_DIR,
                        lead["phone"],
                        message,
                        block_if_any_outgoing=lead["template"] in INITIAL_OUTREACH_TEMPLATES,
                    )

                    # Record message in DB and update status
                    conn = psycopg2.connect(DATABASE_URL)
                    cur = conn.cursor()
                    msg_hash = get_message_hash(message)
                    
                    # Record the sent message
                    cur.execute("""
                        INSERT INTO sent_messages (phone, message_hash, full_message, sent_at, delivery_status)
                        VALUES (%s, %s, %s, CURRENT_TIMESTAMP, 'acknowledged')
                        ON CONFLICT (phone, message_hash) DO UPDATE SET
                            full_message = EXCLUDED.full_message,
                            sent_at = EXCLUDED.sent_at,
                            delivery_status = EXCLUDED.delivery_status
                    """, (normalize_phone(lead["phone"]), msg_hash, message))
                    
                    # Update status history
                    cur.execute("""
                        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
                        VALUES (%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)
                    """, (lead["lead_key"], AUTOMATED_SENT_STATUS, lead["template"], lead["language"], "Sent by automated worker"))
                    conn.commit()
                    cur.close()
                    conn.close()
                    _messages_this_session += 1
                    _sent_today += 1
                    _batch_counter += 1
                    _failure_count = 0  # Reset failure counter on success
                    print(f"✅ Sent {lead['name']} (today: {_sent_today}/{DAILY_CAP}, this session: #{_messages_this_session})")
                    
                except DuplicateMessage as e:
                    print(f"Skipped duplicate send for {lead['name']} (WhatsApp DOM check): {e}")
                    conn = psycopg2.connect(DATABASE_URL)
                    cur = conn.cursor()
                    cur.execute("""
                        INSERT INTO outreach_status_history (lead_key, timestamp_utc, status, template, language, note)
                        VALUES (%s, CURRENT_TIMESTAMP, %s, %s, %s, %s)
                    """, (lead["lead_key"], "duplicate_skipped", lead["template"], lead["language"], "Duplicate detected via WhatsApp DOM analysis"))
                    conn.commit()
                    cur.close()
                    conn.close()
                    print(f"[{lead['lead_key']}] Status updated: duplicate_skipped (WhatsApp duplicate)")

                except Exception as e:
                    _failure_count += 1
                    error_msg = str(e)
                    print(f"❌ Failed to send to {lead['name']} (failure #{_failure_count}/{MAX_CONSECUTIVE_FAILURES}): {error_msg}")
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
                    print(f"[{lead['lead_key']}] Status updated: {new_status}")
                
                # Per-lead delay: Use warm-up curve for first messages
                delay = _get_delay_for_message_number(max(_attempts_this_session, 1))
                delay_min = delay // 60
                print(f"⏱️  Warm-up delay: {delay_min}min (attempt #{_attempts_this_session})...")
                await asyncio.sleep(delay)

                # Long batch pause every BATCH_SIZE sends to break the robot pattern
                if _batch_counter >= BATCH_SIZE:
                    batch_pause = random.randint(*BATCH_PAUSE_RANGE)
                    print(f"Batch of {_batch_counter} sent. Taking a long break of {batch_pause}s ({batch_pause // 60} min)...")
                    _batch_counter = 0
                    await asyncio.sleep(batch_pause)

                # Re-check cap and hours mid-batch
                _reset_daily_counter_if_needed()
                if _sent_today >= DAILY_CAP or not _in_business_hours():
                    print("Daily cap reached or outside hours during batch; breaking out to top of loop.")
                    break
                
        except Exception as e:
            print(f"Queue processor error: {e}")
            diagnostics = get_queue_diagnostics()
            if diagnostics:
                print("Queue snapshot:", ", ".join(f"{row['status']}={row['count']}" for row in diagnostics))
            await asyncio.sleep(60)

if __name__ == "__main__":
    print("Outreach Assistant Worker started. Base Directory: /home/behar/outreach-assistant")
    asyncio.run(process_queue())
