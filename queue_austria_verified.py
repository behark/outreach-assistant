#!/usr/bin/env python3

import csv
from pathlib import Path


SOURCE = Path("/home/behar/outreach-assistant/verified_austria_leads.csv")
OUTPUT = Path("/home/behar/outreach-assistant/austria_verified_queue.csv")


def pick_template(category: str, website: str) -> str:
    cat = (category or "").lower()
    if not (website or "").strip():
        return "no_website"
    if any(token in cat for token in ["dent", "clinic", "doctor", "salon", "barber", "spa", "gym", "hair"]):
        return "booking"
    return "generic"


def main():
    with SOURCE.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    approved = [row for row in rows if row.get("should_contact", "").strip().lower() == "yes"]

    output_rows = []
    for row in approved:
        website = (row.get("website") or "").strip()
        output_rows.append(
            {
                "name": row.get("name", "").strip(),
                "city": row.get("city", "").strip(),
                "phone": row.get("correct_phone", "").strip(),
                "website": website,
                "category": row.get("category", "").strip(),
                "template": pick_template(row.get("category", ""), website),
                "language": "en",
                "confidence": row.get("confidence", "").strip(),
                "notes": row.get("notes", "").strip(),
                "source_url": row.get("source_url", "").strip(),
            }
        )

    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "name",
                "city",
                "phone",
                "website",
                "category",
                "template",
                "language",
                "confidence",
                "notes",
                "source_url",
            ],
        )
        writer.writeheader()
        writer.writerows(output_rows)

    print(f"Approved Austria leads: {len(output_rows)}")
    print(f"Wrote queue CSV: {OUTPUT}")


if __name__ == "__main__":
    main()
