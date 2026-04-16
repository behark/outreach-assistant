# Outreach Assistant

Semi-automated outreach helper for your local workflow.

What it does:
- reads leads from a CSV file
- scores and sorts leads so the best ones can be contacted first
- generates first-touch, follow-up, and reply messages
- includes a local web UI for browsing leads, previewing messages, and updating statuses
- opens Chrome with your chosen profile
- copies the message to your clipboard
- opens Instagram, Facebook, website, WhatsApp, or Maps targets for review
- writes status history so you can resume and target follow-ups cleanly
- can export a queue CSV and per-lead draft files

What it does not do:
- it does not click `Send`
- it does not log into accounts for you
- it does not send bulk messages automatically

## Requirements

- `python3`
- Google Chrome or Chromium
- `wl-copy`, `xclip`, or `pbcopy` for clipboard support

## Quick Start

Web UI:

```bash
python3 /home/behar/outreach-assistant/outreach_ui.py \
  --csv /home/behar/wolt_scraper/gmaps_parallel_20260224_031156.csv
```

Then open:

```text
http://127.0.0.1:8765
```

Initial outreach:

```bash
python3 /home/behar/outreach-assistant/outreach_assistant.py \
  --csv /home/behar/wolt_scraper/gmaps_parallel_20260224_031156.csv \
  --profile-dir /home/behar/.whatsapp-bot-profile-chrome \
  --language sq \
  --stage initial \
  --channels instagram,facebook,website,whatsapp,maps \
  --sort-by score
```

Follow-up run for leads you already marked as sent:

```bash
python3 /home/behar/outreach-assistant/outreach_assistant.py \
  --csv /home/behar/wolt_scraper/gmaps_parallel_20260224_031156.csv \
  --profile-dir /home/behar/.whatsapp-bot-profile-chrome \
  --language sq \
  --stage followup1 \
  --only-status sent_by_user,followup_needed
```

Positive reply handling:

```bash
python3 /home/behar/outreach-assistant/outreach_assistant.py \
  --csv /home/behar/wolt_scraper/gmaps_parallel_20260224_031156.csv \
  --language sq \
  --stage reply_positive \
  --only-status replied \
  --headless-open
```

## Useful Options

```bash
python3 /home/behar/outreach-assistant/outreach_assistant.py --help
```

Common flags:
- `--stage initial|followup1|followup2|reply_positive`
- `--template auto|generic|no_website|outdated_website|booking|compliment_demo|followup_1|followup_2|reply_positive`
- `--channels instagram,facebook,website,whatsapp,maps`
- `--sort-by score|reviews|rating|name|input`
- `--only-status sent_by_user,followup_needed`
- `--skip-status closed_won,closed_lost,skipped`
- `--resume`
- `--queue-csv /path/outreach-queue.csv`
- `--draft-dir /path/drafts`
- `--summary-only`

Web UI flags:
- `--host 127.0.0.1`
- `--port 8765`
- `--profile-dir /home/behar/.whatsapp-bot-profile-chrome`
- `--channels instagram,facebook,website,whatsapp,maps`

## Status Workflow

Interactive prompt:

- `Enter`: `prepared`
- `s`: `sent_by_user`
- `r`: `replied`
- `f`: `followup_needed`
- `w`: `closed_won`
- `l`: `closed_lost`
- `k`: `skipped`
- `q`: quit

You can also attach a note:

```text
s: sent from WhatsApp
r: owner asked for prices
f: follow up next week
```

Print a status summary:

```bash
python3 /home/behar/outreach-assistant/outreach_assistant.py \
  --csv /home/behar/wolt_scraper/gmaps_parallel_20260224_031156.csv \
  --summary-only
```

## Queue And Draft Exports

Export a queue CSV with resolved messages and channel URLs:

```bash
python3 /home/behar/outreach-assistant/outreach_assistant.py \
  --csv /home/behar/wolt_scraper/gmaps_parallel_20260224_031156.csv \
  --language sq \
  --headless-open \
  --queue-csv /home/behar/outreach-assistant/queue.csv
```

Write one draft file per lead:

```bash
python3 /home/behar/outreach-assistant/outreach_assistant.py \
  --csv /home/behar/wolt_scraper/gmaps_parallel_20260224_031156.csv \
  --language sq \
  --headless-open \
  --draft-dir /home/behar/outreach-assistant/drafts
```

## Supported CSV Columns

The script tries common aliases automatically. These work well:

- `Name`
- `Phone`
- `Website`
- `Emails`
- `Category`
- `City`
- `Rating`
- `Reviews`
- `DemoURL`
- `InstagramURL`
- `FacebookURL`
- `WhatsAppURL`
- `GoogleMapsURL`

If some fields are missing, the script falls back gracefully.

## Notes

- Your current `wolt_scraper/gmaps_parallel_20260224_031156.csv` includes useful business metadata, phone numbers, ratings, review counts, and Google Maps URLs.
- If you add `InstagramURL` and `FacebookURL` columns, the same script will open those first in the channel order you choose.
- The web UI lets you filter by stage and status, edit/copy the generated message, open targets in Chrome, and mark each lead without using terminal prompts.
- The safe boundary stays the same: the assistant can prepare drafts and queue tabs, but not send messages automatically.
