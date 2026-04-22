#!/usr/bin/env python3

import csv
import re
from pathlib import Path

import psycopg2
import psycopg2.extras

from worker import DATABASE_URL


EXPORT_STRICT = Path("/home/behar/outreach-assistant/austria_leads_strict.csv")
EXPORT_REVIEW = Path("/home/behar/outreach-assistant/austria_leads_review.csv")

AUSTRIA_CITY_TERMS = ("austria", "vienna", "wien", "graz", "linz", "salzburg", "innsbruck")


def norm_digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def has_austria_city(city: str) -> bool:
    lowered = (city or "").lower()
    return any(term in lowered for term in AUSTRIA_CITY_TERMS)


def has_austria_text(*parts: str) -> bool:
    lowered = " ".join(part or "" for part in parts).lower()
    return any(term in lowered for term in AUSTRIA_CITY_TERMS)


def has_austrian_phone(phone: str) -> bool:
    return norm_digits(phone).startswith("43")


def has_austrian_site(website: str) -> bool:
    lowered = (website or "").lower()
    return ".at" in lowered


def export_csv(path: Path, rows):
    fieldnames = [
        "lead_key",
        "name",
        "city",
        "phone",
        "website",
        "category",
        "city_signal",
        "phone43_signal",
        "site_at_signal",
        "strict_match",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(
        """
        SELECT lead_key, name, city, phone, website, category
        FROM outreach_leads
        """
    )
    all_rows = cur.fetchall()
    cur.close()
    conn.close()

    strict = []
    review = []

    for row in all_rows:
        city_signal = has_austria_city(row["city"])
        phone_signal = has_austrian_phone(row["phone"])
        site_signal = has_austrian_site(row["website"])
        text_signal = has_austria_text(row["name"], row["city"], row["category"], row["website"])

        if not (city_signal or phone_signal or site_signal or text_signal):
            continue

        export_row = {
            "lead_key": row["lead_key"],
            "name": row["name"],
            "city": row["city"],
            "phone": row["phone"],
            "website": row["website"],
            "category": row["category"],
            "city_signal": "yes" if city_signal else "",
            "phone43_signal": "yes" if phone_signal else "",
            "site_at_signal": "yes" if site_signal else "",
            "strict_match": "",
        }

        if city_signal and (phone_signal or site_signal):
            export_row["strict_match"] = "yes"
            strict.append(export_row.copy())

        review.append(export_row)

    export_csv(EXPORT_STRICT, strict)
    export_csv(EXPORT_REVIEW, review)

    print(f"Strict Austria leads: {len(strict)} -> {EXPORT_STRICT}")
    print(f"Austria review leads: {len(review)} -> {EXPORT_REVIEW}")


if __name__ == "__main__":
    main()
