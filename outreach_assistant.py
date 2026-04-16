#!/usr/bin/env python3

from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


COLUMN_ALIASES: Dict[str, List[str]] = {
    "name": ["name", "business", "business_name", "company", "title"],
    "phone": ["phone", "phone_number", "whatsapp", "mobile", "tel"],
    "email": ["email", "emails", "mail"],
    "website": ["website", "site", "url", "web"],
    "address": ["address", "street"],
    "city": ["city", "town", "location"],
    "category": ["category", "industry", "type", "niche"],
    "rating": ["rating", "stars", "google_rating"],
    "reviews": ["reviews", "review_count", "google_reviews"],
    "demo_url": ["demourl", "demo_url", "demo", "mockup", "preview_url"],
    "instagram_url": ["instagramurl", "instagram_url", "instagram"],
    "facebook_url": ["facebookurl", "facebook_url", "facebook"],
    "whatsapp_url": ["whatsappurl", "whatsapp_url", "wa_url"],
    "google_maps_url": ["google_maps_url", "googlemapsurl", "maps_url", "google_maps"],
}


TEMPLATES: Dict[str, Dict[str, str]] = {
    "generic": {
        "en": textwrap.dedent(
            """\
            Hi {contact_name}, I checked out {name}.

            You do good work, but your online presence could bring you more {goal} with a cleaner layout and a stronger call to action.

            I build fast, professional websites for local businesses in 5-7 days.

            I noticed 2-3 things you could improve right away. Want me to send them here?
            """
        ).strip(),
        "sq": textwrap.dedent(
            """\
            Përshëndetje! E pashë {name} dhe më la përshtypje puna juaj.

            Mendoj që me një prezencë më profesionale online mund të merrni më shumë {goal}.

            Unë krijoj faqe interneti për biznese lokale brenda 5-7 ditësh.

            Vura re 2-3 gjëra që mund t'i përmirësoni menjëherë. Dëshironi t'jua dërgoj këtu?
            """
        ).strip(),
    },
    "no_website": {
        "en": textwrap.dedent(
            """\
            Hi {contact_name}, I came across {name} and noticed you do not have a proper website yet.

            A lot of local customers search online before they call or visit. I build simple, professional websites for local businesses that help them look credible and get more inquiries.

            If you want, I can send you a quick idea for what your website could look like.
            """
        ).strip(),
        "sq": textwrap.dedent(
            """\
            Përshëndetje! E pashë {name} dhe vura re që ende nuk keni një website profesional.

            Shumë klientë kërkojnë online para se të telefonojnë ose të vizitojnë biznesin. Një faqe e thjeshtë dhe profesionale ju ndihmon të dukeni më serioz dhe të merrni më shumë kërkesa.

            Nëse dëshironi, mund t'ju dërgoj një ide të shpejtë se si mund të duket faqja juaj.
            """
        ).strip(),
    },
    "outdated_website": {
        "en": textwrap.dedent(
            """\
            Hi {contact_name}, I checked the website for {name}.

            Your business looks solid, but the website feels outdated and may be costing you trust and leads.

            I help local businesses redesign their sites into something modern, mobile-friendly, and focused on getting more {goal}.

            If you want, I can send you 3 specific improvements I would make.
            """
        ).strip(),
        "sq": textwrap.dedent(
            """\
            Përshëndetje! E kontrollova faqen e {name}.

            Biznesi juaj duket serioz, por faqja aktuale mund të jetë duke ju humbur besim dhe klientë potencialë.

            Unë ridizajnoj faqe për biznese lokale në diçka moderne, të pastër dhe të optimizuar për telefon.

            Nëse dëshironi, mund t'ju dërgoj 3 përmirësime konkrete që do t'i bëja.
            """
        ).strip(),
    },
    "booking": {
        "en": textwrap.dedent(
            """\
            Hi {contact_name}, I came across {name}.

            You look like the kind of business that would benefit from a website built around bookings, not just information.

            I design websites for local businesses that make it easier for customers to find you, trust you, and book faster.

            Want me to send a quick idea tailored to your business?
            """
        ).strip(),
        "sq": textwrap.dedent(
            """\
            Përshëndetje! E pashë {name}.

            Duket si biznes që do të përfitonte shumë nga një website i ndërtuar për rezervime, jo vetëm për informacion.

            Unë krijoj faqe që i ndihmojnë klientët t'ju gjejnë më lehtë, t'ju besojnë më shpejt dhe të rezervojnë pa humbur kohë.

            Dëshironi t'ju dërgoj një ide të shpejtë të përshtatur për biznesin tuaj?
            """
        ).strip(),
    },
    "compliment_demo": {
        "en": textwrap.dedent(
            """\
            Hi {contact_name}, I found {name} online and noticed your strong reviews{rating_phrase}.

            I build websites for local businesses, and I prepared a quick demo idea for you: {demo_url}

            No pressure and no obligation. Want me to send a couple of suggestions with it?
            """
        ).strip(),
        "sq": textwrap.dedent(
            """\
            Përshëndetje! E gjeta {name} online dhe pashë vlerësimet tuaja{rating_phrase}, shumë mbresëlënëse.

            Unë krijoj faqe interneti për biznese lokale dhe kam përgatitur një demo falas vetëm për ju: {demo_url}

            Pa kosto dhe pa asnjë obligim. A dëshironi ta shihni?
            """
        ).strip(),
    },
    "followup_1": {
        "en": textwrap.dedent(
            """\
            Hi {contact_name}, just following up on my last message about {name}.

            I had a few ideas for how you could improve your online presence and get more {goal}.

            If you want, I can send them in one short message. No pressure.
            """
        ).strip(),
        "sq": textwrap.dedent(
            """\
            Përshëndetje! Po ju shkruaj shkurt si vazhdim i mesazhit tim të fundit për {name}.

            Kam disa ide të thjeshta se si mund ta përmirësoni prezencën online dhe të merrni më shumë {goal}.

            Nëse dëshironi, mund t'jua dërgoj në një mesazh të shkurtër. Pa obligim.
            """
        ).strip(),
    },
    "followup_2": {
        "en": textwrap.dedent(
            """\
            Hi {contact_name}, one last message from me about {name}.

            I help local businesses get a professional website live in 5-7 days, and I think you would be a strong fit.

            If now is not the right time, no problem. If you want, I can still send you a few free suggestions you can use anytime.
            """
        ).strip(),
        "sq": textwrap.dedent(
            """\
            Përshëndetje! Edhe një mesazh i fundit nga ana ime për {name}.

            Unë ndihmoj bizneset lokale të dalin online me një website profesional në 5-7 ditë dhe mendoj se do t'ju përshtatej mirë.

            Nëse tani nuk është momenti i duhur, nuk ka problem. Nëse dëshironi, mund t'ju dërgoj disa sugjerime falas që mund t'i përdorni kur të doni.
            """
        ).strip(),
    },
    "reply_positive": {
        "en": textwrap.dedent(
            """\
            Perfect.

            I took a quick look and here are 3 improvements I would suggest for {name}:
            1. Stronger headline and call to action
            2. Cleaner mobile layout
            3. Better structure for trust and inquiries

            If you want, I can send you the package I would recommend for your business.
            """
        ).strip(),
        "sq": textwrap.dedent(
            """\
            Perfekt.

            I hodha një sy të shpejtë dhe këto janë 3 përmirësime që do t'i sugjeroja për {name}:
            1. Titull dhe thirrje më e fortë për veprim
            2. Pamje më e pastër në telefon
            3. Strukturë më e mirë për besim dhe kërkesa

            Nëse dëshironi, mund t'ju dërgoj paketën që do t'ju rekomandoja për biznesin tuaj.
            """
        ).strip(),
    },
}


STATUS_CHOICES = {
    "prepared",
    "sent_by_user",
    "replied",
    "followup_needed",
    "closed_won",
    "closed_lost",
    "skipped",
    "failed",
}


@dataclass
class Lead:
    raw: Dict[str, str]
    name: str
    phone: str
    website: str
    category: str
    city: str
    rating: str
    reviews: str
    demo_url: str
    instagram_url: str
    facebook_url: str
    whatsapp_url: str
    google_maps_url: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Semi-automated outreach assistant")
    parser.add_argument("--csv", required=True, help="Path to leads CSV file")
    parser.add_argument(
        "--profile-dir",
        default=str(Path.home() / ".whatsapp-bot-profile-chrome"),
        help="Chrome user-data directory to launch",
    )
    parser.add_argument("--chrome-path", default="", help="Chrome/Chromium binary path")
    parser.add_argument(
        "--template",
        default="auto",
        choices=["auto", *sorted(TEMPLATES.keys())],
        help="Message template to use",
    )
    parser.add_argument(
        "--stage",
        default="initial",
        choices=["initial", "followup1", "followup2", "reply_positive"],
        help="Workflow stage for auto template selection",
    )
    parser.add_argument(
        "--language",
        default="sq",
        choices=["en", "sq"],
        help="Message language",
    )
    parser.add_argument("--limit", type=int, default=0, help="Max leads to process")
    parser.add_argument("--start-at", type=int, default=1, help="1-based row start")
    parser.add_argument(
        "--status-csv",
        default="",
        help="Optional status CSV path. Defaults to input name + .outreach-status.csv",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip leads already present in the status CSV",
    )
    parser.add_argument(
        "--headless-open",
        action="store_true",
        help="Prepare and print URLs/messages without launching Chrome",
    )
    parser.add_argument(
        "--channels",
        default="instagram,facebook,website,whatsapp,maps",
        help="Comma-separated channel order. Supported: instagram,facebook,website,whatsapp,maps",
    )
    parser.add_argument(
        "--only-status",
        default="",
        help="Comma-separated latest statuses to include, for example sent_by_user,followup_needed",
    )
    parser.add_argument(
        "--skip-status",
        default="closed_won,closed_lost,skipped",
        help="Comma-separated latest statuses to exclude",
    )
    parser.add_argument(
        "--sort-by",
        default="score",
        choices=["input", "score", "reviews", "rating", "name"],
        help="Lead ordering mode",
    )
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="Print status summary and exit",
    )
    parser.add_argument(
        "--queue-csv",
        default="",
        help="Optional export path for a prepared outreach queue CSV",
    )
    parser.add_argument(
        "--draft-dir",
        default="",
        help="Optional directory for per-lead draft text files",
    )
    return parser.parse_args()


def find_column(fieldnames: Iterable[str], logical_name: str) -> Optional[str]:
    lowered = {field.strip().lower(): field for field in fieldnames}
    for alias in COLUMN_ALIASES[logical_name]:
        if alias in lowered:
            return lowered[alias]
    return None


def clean_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("00"):
        digits = digits[2:]
    return digits


def safe_value(value: Optional[str], fallback: str = "") -> str:
    return (value or "").strip() or fallback


def load_leads(csv_path: Path) -> List[Lead]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("CSV has no header row")

        columns = {key: find_column(reader.fieldnames, key) for key in COLUMN_ALIASES}
        leads: List[Lead] = []
        for row in reader:
            leads.append(
                Lead(
                    raw=row,
                    name=safe_value(row.get(columns["name"] or "", ""), "Unknown Business"),
                    phone=clean_phone(safe_value(row.get(columns["phone"] or "", ""))),
                    website=safe_value(row.get(columns["website"] or "", "")),
                    category=safe_value(row.get(columns["category"] or "", "local business")),
                    city=safe_value(row.get(columns["city"] or "", "")),
                    rating=safe_value(row.get(columns["rating"] or "", "")),
                    reviews=safe_value(row.get(columns["reviews"] or "", "")),
                    demo_url=safe_value(row.get(columns["demo_url"] or "", "")),
                    instagram_url=safe_value(row.get(columns["instagram_url"] or "", "")),
                    facebook_url=safe_value(row.get(columns["facebook_url"] or "", "")),
                    whatsapp_url=safe_value(row.get(columns["whatsapp_url"] or "", "")),
                    google_maps_url=safe_value(row.get(columns["google_maps_url"] or "", "")),
                )
            )
        return leads


def infer_goal(category: str) -> str:
    normalized = category.lower()
    if any(token in normalized for token in ["dent", "doctor", "clinic", "salon", "barber", "spa", "gym"]):
        return "bookings"
    if any(token in normalized for token in ["restaurant", "cafe", "food"]):
        return "orders"
    return "inquiries"


def contact_name_from_business(name: str) -> str:
    compact = name.strip()
    return compact or "there"


def numeric_rating(value: str) -> float:
    try:
        return float(value)
    except Exception:
        return 0.0


def numeric_reviews(value: str) -> int:
    digits = re.sub(r"\D", "", value or "")
    return int(digits) if digits else 0


def lead_score(lead: Lead) -> int:
    score = 0
    rating = numeric_rating(lead.rating)
    reviews = numeric_reviews(lead.reviews)
    if rating >= 4.8:
        score += 35
    elif rating >= 4.5:
        score += 25
    elif rating >= 4.0:
        score += 15
    score += min(reviews, 500) // 10
    if not lead.website:
        score += 30
    if lead.demo_url:
        score += 20
    if lead.instagram_url or lead.facebook_url:
        score += 10
    if lead.phone or lead.whatsapp_url:
        score += 10
    return score


def build_message(lead: Lead, template_name: str, language: str) -> str:
    template = TEMPLATES[template_name][language]
    rating_phrase = ""
    if lead.rating and lead.reviews:
        rating_phrase = (
            f" ({lead.rating} yje me {lead.reviews} vlerësime)"
            if language == "sq"
            else f" ({lead.rating} stars with {lead.reviews} reviews)"
        )
    elif lead.rating:
        rating_phrase = f" ({lead.rating} yje)" if language == "sq" else f" ({lead.rating} stars)"

    return template.format(
        contact_name=contact_name_from_business(lead.name),
        name=lead.name,
        goal=infer_goal(lead.category),
        rating_phrase=rating_phrase,
        demo_url=lead.demo_url or "[demo link here]",
    )


def copy_to_clipboard(text: str) -> bool:
    clipboard_commands = []
    if os.environ.get("WAYLAND_DISPLAY"):
        clipboard_commands.append(["wl-copy"])
    clipboard_commands.extend(
        [
            ["xclip", "-selection", "clipboard"],
            ["pbcopy"],
            ["wl-copy"],
        ]
    )
    for command in clipboard_commands:
        binary = shutil.which(command[0])
        if not binary:
            continue
        try:
            subprocess.run([binary, *command[1:]], input=text, text=True, check=True)
            return True
        except Exception:
            continue
    return False


def detect_chrome(explicit_path: str) -> str:
    candidates = [explicit_path] if explicit_path else []
    candidates.extend(
        [
            shutil.which("google-chrome-stable"),
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            shutil.which("chromium-browser"),
        ]
    )
    for candidate in candidates:
        if candidate:
            return candidate
    raise FileNotFoundError("Could not find Chrome or Chromium binary")


def open_in_chrome(chrome_path: str, profile_dir: str, url: str) -> None:
    subprocess.Popen(
        [chrome_path, f"--user-data-dir={profile_dir}", "--new-tab", url],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def normalize_url(url: str) -> str:
    trimmed = (url or "").strip()
    if not trimmed:
        return ""
    if trimmed.startswith(("http://", "https://")):
        return trimmed
    return f"https://{trimmed}"


def build_whatsapp_url(lead: Lead, message: str) -> str:
    if lead.whatsapp_url:
        base = normalize_url(lead.whatsapp_url)
        separator = "&" if "?" in base else "?"
        return f"{base}{separator}text={urllib.parse.quote(message)}"
    if not lead.phone:
        return ""
    return f"https://wa.me/{lead.phone}?text={urllib.parse.quote(message)}"


def default_status_path(csv_path: Path) -> Path:
    return csv_path.with_name(f"{csv_path.stem}.outreach-status.csv")


def lead_key(lead: Lead) -> str:
    return "|".join([lead.name.lower(), lead.phone, lead.website.lower()])


def load_status_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def latest_status_map(path: Path) -> Dict[str, Dict[str, str]]:
    latest: Dict[str, Dict[str, str]] = {}
    for row in load_status_rows(path):
        key = row.get("lead_key", "")
        if key:
            latest[key] = row
    return latest


def parse_status_filter(raw: str) -> set[str]:
    if not raw.strip():
        return set()
    values = {item.strip() for item in raw.split(",") if item.strip()}
    invalid = values - STATUS_CHOICES
    if invalid:
        raise ValueError(f"Unsupported statuses: {', '.join(sorted(invalid))}")
    return values


def append_status(
    path: Path,
    lead: Lead,
    template_name: str,
    language: str,
    status: str,
    note: str = "",
) -> None:
    file_exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "timestamp_utc",
                "lead_key",
                "name",
                "phone",
                "website",
                "template",
                "language",
                "status",
                "note",
            ],
        )
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "lead_key": lead_key(lead),
                "name": lead.name,
                "phone": lead.phone,
                "website": lead.website,
                "template": template_name,
                "language": language,
                "status": status,
                "note": note,
            }
        )


def choose_template(lead: Lead, explicit_template: str, stage: str) -> str:
    if explicit_template != "auto":
        return explicit_template
    if stage == "followup1":
        return "followup_1"
    if stage == "followup2":
        return "followup_2"
    if stage == "reply_positive":
        return "reply_positive"
    if lead.demo_url:
        return "compliment_demo"
    if not lead.website:
        return "no_website"
    if infer_goal(lead.category) == "bookings":
        return "booking"
    if lead.website:
        return "outdated_website"
    return "generic"


def parse_channels(raw: str) -> List[str]:
    supported = {"instagram", "facebook", "website", "whatsapp", "maps"}
    channels = []
    for part in raw.split(","):
        channel = part.strip().lower()
        if not channel:
            continue
        if channel not in supported:
            raise ValueError(f"Unsupported channel: {channel}")
        channels.append(channel)
    if not channels:
        raise ValueError("At least one channel is required")
    return channels


def build_open_targets(lead: Lead, whatsapp_url: str, channels: List[str]) -> List[Tuple[str, str]]:
    targets: List[Tuple[str, str]] = []
    for channel in channels:
        if channel == "instagram" and lead.instagram_url:
            targets.append(("Instagram", normalize_url(lead.instagram_url)))
        elif channel == "facebook" and lead.facebook_url:
            targets.append(("Facebook", normalize_url(lead.facebook_url)))
        elif channel == "website" and lead.website:
            targets.append(("Website", normalize_url(lead.website)))
        elif channel == "whatsapp" and whatsapp_url:
            targets.append(("WhatsApp", whatsapp_url))
        elif channel == "maps" and lead.google_maps_url:
            targets.append(("Google Maps", normalize_url(lead.google_maps_url)))
    return targets


def queue_row(
    lead: Lead,
    template_name: str,
    language: str,
    message: str,
    open_targets: List[Tuple[str, str]],
) -> Dict[str, str]:
    target_map = {label.lower().replace(" ", "_"): url for label, url in open_targets}
    return {
        "lead_key": lead_key(lead),
        "name": lead.name,
        "category": lead.category,
        "city": lead.city,
        "phone": lead.phone,
        "website": normalize_url(lead.website),
        "instagram_url": normalize_url(lead.instagram_url),
        "facebook_url": normalize_url(lead.facebook_url),
        "google_maps_url": normalize_url(lead.google_maps_url),
        "template": template_name,
        "language": language,
        "score": str(lead_score(lead)),
        "message": message,
        "whatsapp_url": target_map.get("whatsapp", ""),
    }


def write_queue_csv(path: Path, rows: List[Dict[str, str]]) -> None:
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_draft_file(path: Path, lead: Lead, message: str, open_targets: List[Tuple[str, str]]) -> None:
    lines = [
        f"Name: {lead.name}",
        f"Category: {lead.category or 'n/a'}",
        f"City: {lead.city or 'n/a'}",
        f"Phone: {lead.phone or 'n/a'}",
        f"Score: {lead_score(lead)}",
        "",
        "Message:",
        message,
        "",
        "Targets:",
    ]
    for label, target in open_targets:
        lines.append(f"- {label}: {target}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def sort_leads(leads: List[Lead], mode: str) -> List[Lead]:
    if mode == "input":
        return leads
    if mode == "score":
        return sorted(leads, key=lambda lead: (-lead_score(lead), lead.name.lower()))
    if mode == "reviews":
        return sorted(leads, key=lambda lead: (-numeric_reviews(lead.reviews), lead.name.lower()))
    if mode == "rating":
        return sorted(leads, key=lambda lead: (-numeric_rating(lead.rating), lead.name.lower()))
    return sorted(leads, key=lambda lead: lead.name.lower())


def print_summary(rows: List[Dict[str, str]]) -> None:
    counts: Dict[str, int] = {}
    for row in rows:
        status = row.get("status", "")
        counts[status] = counts.get(status, 0) + 1
    print("Status Summary")
    print("-" * 40)
    if not counts:
        print("No status data yet.")
        return
    for status in sorted(counts):
        print(f"{status}: {counts[status]}")


def prompt_user() -> Tuple[str, str]:
    raw = input(
        "[Enter]=prepared, s=sent, r=replied, f=followup, w=won, l=lost, k=skip, q=quit > "
    ).strip()
    if ":" in raw:
        action, note = raw.split(":", 1)
        return action.strip().lower(), note.strip()
    return raw.lower(), ""


def latest_status_for_lead(latest: Dict[str, Dict[str, str]], lead: Lead) -> str:
    return latest.get(lead_key(lead), {}).get("status", "")


def main() -> int:
    args = parse_args()
    csv_path = Path(args.csv).expanduser().resolve()
    status_path = Path(args.status_csv).expanduser().resolve() if args.status_csv else default_status_path(csv_path)
    queue_rows: List[Dict[str, str]] = []
    latest = latest_status_map(status_path)
    processed_keys = set(latest.keys())

    if not csv_path.exists():
        print(f"CSV not found: {csv_path}", file=sys.stderr)
        return 1

    try:
        leads = load_leads(csv_path)
        channels = parse_channels(args.channels)
        only_statuses = parse_status_filter(args.only_status)
        skip_statuses = parse_status_filter(args.skip_status)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.summary_only:
        print_summary(load_status_rows(status_path))
        return 0

    chrome_path = ""
    if not args.headless_open:
        try:
            chrome_path = detect_chrome(args.chrome_path)
        except FileNotFoundError as exc:
            print(str(exc), file=sys.stderr)
            return 1

    selected = sort_leads(leads, args.sort_by)
    selected = selected[max(0, args.start_at - 1):]
    if args.limit > 0:
        selected = selected[: args.limit]

    total = 0
    processed_now = 0
    for offset, lead in enumerate(selected, start=args.start_at):
        last_status = latest_status_for_lead(latest, lead)
        if args.resume and not only_statuses and lead_key(lead) in processed_keys:
            continue
        if only_statuses and last_status not in only_statuses:
            continue
        if last_status and last_status in skip_statuses:
            continue

        template_name = choose_template(lead, args.template, args.stage)
        message = build_message(lead, template_name, args.language)
        whatsapp_url = build_whatsapp_url(lead, message)
        open_targets = build_open_targets(lead, whatsapp_url, channels)
        clipboard_ok = copy_to_clipboard(message)
        score = lead_score(lead)

        print()
        print("=" * 72)
        print(f"Lead #{offset}: {lead.name}")
        print(f"Category: {lead.category or 'n/a'}")
        print(f"City: {lead.city or 'n/a'}")
        print(f"Phone: {lead.phone or 'n/a'}")
        print(f"Website: {lead.website or 'n/a'}")
        print(f"Score: {score}")
        print(f"Last status: {last_status or 'none'}")
        print(f"Template: {template_name} ({args.language})")
        print(f"Clipboard: {'ok' if clipboard_ok else 'not available'}")
        print(f"Channels: {', '.join(label for label, _ in open_targets) or 'none available'}")
        print("-" * 72)
        print(message)
        print("-" * 72)
        if open_targets and any(label in {"Instagram", "Facebook"} for label, _ in open_targets):
            print("Paste manually into the DM box after the profile/page opens.")
            print("-" * 72)

        if args.queue_csv:
            queue_rows.append(queue_row(lead, template_name, args.language, message, open_targets))

        if args.draft_dir:
            draft_dir = Path(args.draft_dir).expanduser().resolve()
            draft_dir.mkdir(parents=True, exist_ok=True)
            draft_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", lead.name.lower()).strip("_") or "lead"
            write_draft_file(draft_dir / f"{draft_name}.txt", lead, message, open_targets)

        if args.headless_open:
            for label, target in open_targets:
                print(f"{label} URL: {target}")
            append_status(status_path, lead, template_name, args.language, "prepared")
            latest[lead_key(lead)] = {"status": "prepared"}
            total += 1
            processed_now += 1
            continue

        for _, target in open_targets:
            open_in_chrome(chrome_path, args.profile_dir, target)
            time.sleep(0.8)

        total += 1
        processed_now += 1

        while True:
            action, note = prompt_user()
            if action in {"", "n", "next"}:
                append_status(status_path, lead, template_name, args.language, "prepared", note)
                latest[lead_key(lead)] = {"status": "prepared"}
                break
            if action in {"s", "sent"}:
                append_status(status_path, lead, template_name, args.language, "sent_by_user", note)
                latest[lead_key(lead)] = {"status": "sent_by_user"}
                break
            if action in {"r", "replied"}:
                append_status(status_path, lead, template_name, args.language, "replied", note)
                latest[lead_key(lead)] = {"status": "replied"}
                break
            if action in {"f", "followup"}:
                append_status(status_path, lead, template_name, args.language, "followup_needed", note)
                latest[lead_key(lead)] = {"status": "followup_needed"}
                break
            if action in {"w", "won"}:
                append_status(status_path, lead, template_name, args.language, "closed_won", note)
                latest[lead_key(lead)] = {"status": "closed_won"}
                break
            if action in {"l", "lost"}:
                append_status(status_path, lead, template_name, args.language, "closed_lost", note)
                latest[lead_key(lead)] = {"status": "closed_lost"}
                break
            if action in {"k", "skip"}:
                append_status(status_path, lead, template_name, args.language, "skipped", note)
                latest[lead_key(lead)] = {"status": "skipped"}
                break
            if action in {"q", "quit"}:
                if args.queue_csv and queue_rows:
                    write_queue_csv(Path(args.queue_csv).expanduser().resolve(), queue_rows)
                print(f"Stopped. Processed {processed_now} leads this run.")
                print(f"Status CSV: {status_path}")
                return 0
            print("Use Enter, s, r, f, w, l, k, or q. Add ': note' to save a note.")

    if args.queue_csv and queue_rows:
        write_queue_csv(Path(args.queue_csv).expanduser().resolve(), queue_rows)

    print()
    print(f"Finished. Prepared {processed_now} leads this run.")
    print(f"Status CSV: {status_path}")
    if args.queue_csv and queue_rows:
        print(f"Queue CSV: {Path(args.queue_csv).expanduser().resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
