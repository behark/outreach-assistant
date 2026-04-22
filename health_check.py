#!/usr/bin/env python3

import psycopg2
import psycopg2.extras

from worker import DATABASE_URL, INITIAL_OUTREACH_TEMPLATES


def fetch_one(cur, sql, params=None):
    cur.execute(sql, params or ())
    row = cur.fetchone()
    if not row:
        return 0
    return next(iter(row.values()))


def main():
    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SET statement_timeout TO 10000")

    eligible_now = fetch_one(
        cur,
        """
        SELECT COUNT(*)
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
        """,
        (list(INITIAL_OUTREACH_TEMPLATES), list(INITIAL_OUTREACH_TEMPLATES)),
    )

    blocked_by_initial = fetch_one(
        cur,
        "SELECT COUNT(*) FROM outreach_lead_flags WHERE has_initial_outreach_outcome = TRUE",
    )
    blocked_by_template = fetch_one(
        cur,
        "SELECT COUNT(*) FROM outreach_template_status_flags WHERE has_blocking_outcome = TRUE",
    )
    terminal_blocked = fetch_one(
        cur,
        "SELECT COUNT(*) FROM outreach_lead_flags WHERE has_terminal_status = TRUE",
    )

    cur.execute(
        """
        SELECT status, COUNT(*) AS count
        FROM outreach_latest_status
        WHERE status IN ('queued_for_sending', 'sending', 'failed', 'duplicate_skipped', 'invalid_number')
        GROUP BY status
        ORDER BY count DESC, status ASC
        """
    )
    latest_counts = cur.fetchall()

    cur.execute(
        """
        SELECT lead_key, status, template, timestamp_utc, note
        FROM outreach_latest_status
        WHERE status IN ('failed', 'invalid_number', 'duplicate_skipped')
        ORDER BY timestamp_utc DESC
        LIMIT 10
        """
    )
    recent_issues = cur.fetchall()

    print("Outreach Health")
    print("-" * 40)
    print(f"Eligible now: {eligible_now}")
    print(f"Blocked by initial outreach: {blocked_by_initial}")
    print(f"Blocked by template outcome: {blocked_by_template}")
    print(f"Blocked by terminal status: {terminal_blocked}")
    print()
    print("Latest status counts")
    print("-" * 40)
    if latest_counts:
        for row in latest_counts:
            print(f"{row['status']}: {row['count']}")
    else:
        print("No latest status rows found.")
    print()
    print("Recent issues")
    print("-" * 40)
    if recent_issues:
        for row in recent_issues:
            template = row["template"] or "n/a"
            note = (row["note"] or "").strip()
            print(f"{row['timestamp_utc']} | {row['status']} | {template} | {row['lead_key']}")
            if note:
                print(f"  {note}")
    else:
        print("No recent failed/invalid/duplicate statuses.")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()
