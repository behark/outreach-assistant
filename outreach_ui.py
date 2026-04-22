#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import subprocess
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List

from templates import TEMPLATES
from outreach_assistant import (
    Lead,
    append_status,
    build_message,
    build_open_targets,
    build_whatsapp_url,
    choose_template,
    copy_to_clipboard,
    default_status_path,
    detect_chrome,
    latest_status_map,
    lead_key,
    lead_score,
    load_leads,
    normalize_url,
    numeric_rating,
    numeric_reviews,
    open_in_chrome,
)


HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Outreach Assistant</title>
  <style>
    :root {
      --bg: #f5efe3;
      --panel: #fff9ee;
      --line: #d8c9ab;
      --text: #26190b;
      --muted: #6d5b45;
      --accent: #166534;
      --accent-2: #9a3412;
      --danger: #991b1b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      background:
        radial-gradient(circle at top left, rgba(154,52,18,.12), transparent 28%),
        radial-gradient(circle at top right, rgba(22,101,52,.12), transparent 30%),
        linear-gradient(180deg, #f7f1e5, #efe5d1);
      color: var(--text);
    }
    .app {
      display: grid;
      grid-template-columns: 360px 1fr;
      min-height: 100vh;
    }
    .sidebar, .main {
      padding: 20px;
    }
    .sidebar {
      border-right: 1px solid var(--line);
      background: rgba(255, 249, 238, 0.92);
      backdrop-filter: blur(6px);
    }
    .main {
      padding-bottom: 40px;
    }
    h1, h2, h3 { margin: 0 0 12px; }
    h1 { font-size: 28px; letter-spacing: .02em; }
    .sub { color: var(--muted); margin-bottom: 18px; }
    .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 14px;
      margin-bottom: 14px;
      box-shadow: 0 10px 30px rgba(38, 25, 11, 0.06);
    }
    label {
      display: block;
      font-size: 13px;
      color: var(--muted);
      margin-bottom: 6px;
    }
    input, select, textarea, button {
      font: inherit;
    }
    input, select, textarea {
      width: 100%;
      padding: 10px 12px;
      border-radius: 12px;
      border: 1px solid var(--line);
      background: #fffdf8;
      color: var(--text);
      margin-bottom: 12px;
    }
    textarea {
      min-height: 220px;
      resize: vertical;
      line-height: 1.45;
    }
    .row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .toolbar, .actions, .status-row {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    button {
      border: 0;
      padding: 10px 14px;
      border-radius: 999px;
      cursor: pointer;
      background: #eadab8;
      color: var(--text);
    }
    button.primary { background: var(--accent); color: #fff; }
    button.secondary { background: var(--accent-2); color: #fff; }
    button.danger { background: var(--danger); color: #fff; }
    .lead-list {
      display: grid;
      gap: 12px;
    }
    .lead {
      background: rgba(255, 249, 238, 0.95);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 14px;
      cursor: pointer;
      transition: transform .12s ease, box-shadow .12s ease;
    }
    .lead:hover, .lead.active {
      transform: translateY(-1px);
      box-shadow: 0 12px 28px rgba(38, 25, 11, 0.08);
      border-color: #b89b62;
    }
    .lead-top {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      align-items: center;
      margin-bottom: 8px;
    }
    .badge {
      display: inline-block;
      padding: 4px 8px;
      border-radius: 999px;
      background: #f2e5c7;
      color: #5e4317;
      font-size: 12px;
      margin-right: 6px;
      margin-top: 6px;
    }
    .muted { color: var(--muted); font-size: 14px; }
    .detail-grid {
      display: grid;
      grid-template-columns: 1.2fr .8fr;
      gap: 16px;
    }
    .empty {
      border: 1px dashed var(--line);
      border-radius: 18px;
      padding: 30px;
      color: var(--muted);
      background: rgba(255,255,255,0.4);
    }
    a.inline-link {
      color: var(--accent);
      text-decoration: none;
      margin-right: 10px;
    }
    .summary {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 16px;
    }
    .summary .panel { margin-bottom: 0; }
    @media (max-width: 980px) {
      .app, .detail-grid { grid-template-columns: 1fr; }
      .sidebar { border-right: 0; border-bottom: 1px solid var(--line); }
      .summary { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="app">
    <aside class="sidebar">
      <h1>Outreach Desk</h1>
      <div class="sub">Local lead manager with manual-review workflow.</div>

      <div class="panel">
        <label for="search">Search</label>
        <input id="search" placeholder="Name, city, category">

        <div class="row">
          <div>
            <label for="stage">Stage</label>
            <select id="stage">
              <option value="initial">Initial</option>
              <option value="followup1">Follow-up 1</option>
              <option value="followup2">Follow-up 2</option>
              <option value="reply_positive">Reply Positive</option>
            </select>
          </div>
          <div>
            <label for="language">Language</label>
            <select id="language">
              <option value="sq">Albanian</option>
              <option value="en">English</option>
            </select>
          </div>
        </div>

        <div class="row">
          <div>
            <label for="statusFilter">Latest Status</label>
            <select id="statusFilter">
              <option value="">All</option>
              <option value="prepared">prepared</option>
              <option value="sent_by_user">sent_by_user</option>
              <option value="automated_sent">automated_sent</option>
              <option value="replied">replied</option>
              <option value="followup_needed">followup_needed</option>
              <option value="closed_won">closed_won</option>
              <option value="closed_lost">closed_lost</option>
              <option value="skipped">skipped</option>
            </select>
          </div>
          <div>
            <label for="sort">Sort By</label>
            <select id="sort">
              <option value="score">Score</option>
              <option value="reviews">Reviews</option>
              <option value="rating">Rating</option>
              <option value="name">Name</option>
            </select>
          </div>
        </div>

        <div class="toolbar">
          <button class="primary" id="refreshBtn">Refresh</button>
          <button id="copyBtn">Copy Message</button>
          <button class="secondary" id="openBtn">Open Targets</button>
          <button style="background: #25d366; color: white;" id="autoSendBtn">Auto Send</button>
        </div>
      </div>

      <div id="summary" class="summary"></div>
      <div id="leadList" class="lead-list"></div>
    </aside>

    <main class="main">
      <div id="emptyState" class="empty">Choose a lead to preview the message, open targets, and update the status.</div>
      <div id="detail" style="display:none;">
        <div class="detail-grid">
          <section>
            <div class="panel">
              <h2 id="leadName"></h2>
              <div id="leadMeta" class="muted"></div>
              <div id="leadBadges"></div>
            </div>

            <div class="panel">
              <h3>Message</h3>
              <textarea id="messageBox"></textarea>
              <div class="actions">
                <button id="copyDetailBtn">Copy</button>
                <button class="secondary" id="openDetailBtn">Open Targets</button>
                <button style="background: #25d366; color: white;" id="autoSendDetailBtn">Auto Send</button>
              </div>
            </div>
          </section>

          <aside>
            <div class="panel">
              <h3>Targets</h3>
              <div id="targetLinks"></div>
            </div>

            <div class="panel">
              <h3>Status</h3>
              <div class="muted" id="lastStatus">No status yet.</div>
              <div class="status-row" style="margin-top:12px;">
                <button data-status="prepared">Prepared</button>
                <button data-status="sent_by_user">Sent Manual</button>
                <button data-status="automated_sent">Sent Auto</button>
                <button data-status="replied">Replied</button>
                <button data-status="followup_needed">Follow-up</button>
                <button data-status="closed_won">Won</button>
                <button class="danger" data-status="closed_lost">Lost</button>
              </div>
              <label for="noteBox" style="margin-top:12px;">Note</label>
              <textarea id="noteBox" style="min-height:100px;"></textarea>
            </div>
          </aside>
        </div>
      </div>
    </main>
  </div>

  <script>
    const state = { leads: [], selectedKey: null };
    const el = id => document.getElementById(id);

    async function fetchJson(url, options = {}) {
      const response = await fetch(url, options);
      if (!response.ok) throw new Error(await response.text());
      return response.json();
    }

    function currentQuery() {
      const params = new URLSearchParams();
      if (el('search').value.trim()) params.set('search', el('search').value.trim());
      if (el('stage').value) params.set('stage', el('stage').value);
      if (el('language').value) params.set('language', el('language').value);
      if (el('statusFilter').value) params.set('status', el('statusFilter').value);
      if (el('sort').value) params.set('sort', el('sort').value);
      return params.toString();
    }

    function summaryCard(label, value) {
      return `<div class="panel"><div class="muted">${label}</div><h2>${value}</h2></div>`;
    }

    function renderSummary(summary) {
      el('summary').innerHTML =
        summaryCard('Visible Leads', summary.visible) +
        summaryCard('Total Leads', summary.total) +
        summaryCard('Won', summary.closed_won || 0);
    }

    function renderLeadList() {
      const container = el('leadList');
      if (!state.leads.length) {
        container.innerHTML = '<div class="empty">No leads match the current filters.</div>';
        return;
      }
      container.innerHTML = state.leads.map(lead => `
        <div class="lead ${lead.lead_key === state.selectedKey ? 'active' : ''}" data-key="${lead.lead_key}">
          <div class="lead-top">
            <strong>${lead.name}</strong>
            <span class="badge">Score ${lead.score}</span>
          </div>
          <div class="muted">${lead.category || 'local business'}${lead.city ? ' · ' + lead.city : ''}</div>
          <div>
            <span class="badge">${lead.last_status || 'new'}</span>
            ${lead.rating ? `<span class="badge">${lead.rating}★</span>` : ''}
            ${lead.reviews ? `<span class="badge">${lead.reviews} reviews</span>` : ''}
          </div>
        </div>
      `).join('');
      container.querySelectorAll('.lead').forEach(node => {
        node.addEventListener('click', () => selectLead(node.dataset.key));
      });
    }

    function selectLead(key) {
      state.selectedKey = key;
      renderLeadList();
      const lead = state.leads.find(item => item.lead_key === key);
      if (!lead) return;
      el('emptyState').style.display = 'none';
      el('detail').style.display = 'block';
      el('leadName').textContent = lead.name;
      el('leadMeta').textContent = [lead.category, lead.city, lead.phone].filter(Boolean).join(' · ');
      el('leadBadges').innerHTML = `
        <span class="badge">${lead.template}</span>
        <span class="badge">${lead.last_status || 'new'}</span>
        ${lead.demo_url ? '<span class="badge">demo</span>' : ''}
      `;
      el('messageBox').value = lead.message;
      el('noteBox').value = lead.last_note || '';
      el('lastStatus').textContent = lead.last_status ? `Latest: ${lead.last_status}` : 'No status yet.';
      el('targetLinks').innerHTML = lead.targets.map(target =>
        `<div style="margin-bottom:8px;"><a class="inline-link" href="${target.url}" target="_blank">${target.label}</a></div>`
      ).join('') || '<div class="muted">No targets available.</div>';
    }

    async function loadLeads() {
      const data = await fetchJson('/api/leads?' + currentQuery());
      state.leads = data.leads;
      renderSummary(data.summary);
      if (!state.selectedKey || !state.leads.find(item => item.lead_key === state.selectedKey)) {
        state.selectedKey = state.leads[0] ? state.leads[0].lead_key : null;
      }
      renderLeadList();
      if (state.selectedKey) selectLead(state.selectedKey);
      else {
        el('emptyState').style.display = 'block';
        el('detail').style.display = 'none';
      }
    }

    async function withSelected(callback) {
      const lead = state.leads.find(item => item.lead_key === state.selectedKey);
      if (!lead) return;
      await callback(lead);
    }

    async function copyMessage() {
      await withSelected(async lead => {
        await fetchJson('/api/copy', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ message: el('messageBox').value })
        });
      });
    }

    async function openTargets() {
      await withSelected(async lead => {
        await fetchJson('/api/open', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ lead_key: lead.lead_key, message: el('messageBox').value })
        });
      });
    }

    async function autoSend() {
      const btn = el('autoSendDetailBtn');
      const originalText = btn.textContent;
      btn.textContent = 'Sending...';
      btn.disabled = true;
      try {
        await withSelected(async lead => {
          await fetchJson('/api/send_automated', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ lead_key: lead.lead_key, message: el('messageBox').value })
          });
          alert('Message sent successfully!');
          await updateStatus('automated_sent');
        });
      } catch (e) {
        alert('Error: ' + e.message);
      } finally {
        btn.textContent = originalText;
        btn.disabled = false;
      }
    }

    async function updateStatus(status) {
      await withSelected(async lead => {
        await fetchJson('/api/status', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            lead_key: lead.lead_key,
            status,
            note: el('noteBox').value,
            stage: el('stage').value,
            language: el('language').value
          })
        });
        await loadLeads();
      });
    }

    ['search', 'stage', 'language', 'statusFilter', 'sort'].forEach(id => {
      el(id).addEventListener(id === 'search' ? 'input' : 'change', () => loadLeads());
    });
    el('refreshBtn').addEventListener('click', loadLeads);
    el('copyBtn').addEventListener('click', copyMessage);
    el('copyDetailBtn').addEventListener('click', copyMessage);
    el('openBtn').addEventListener('click', openTargets);
    el('openDetailBtn').addEventListener('click', openTargets);
    el('autoSendBtn').addEventListener('click', autoSend);
    el('autoSendDetailBtn').addEventListener('click', autoSend);
    document.querySelectorAll('[data-status]').forEach(btn => {
      btn.addEventListener('click', () => updateStatus(btn.dataset.status));
    });

    loadLeads().catch(error => {
      el('leadList').innerHTML = `<div class="empty">${error.message}</div>`;
    });
  </script>
</body>
</html>
"""


class OutreachApp:
    def __init__(self, csv_path: Path, status_path: Path, profile_dir: str, chrome_path: str, channels: List[str]):
        self.csv_path = csv_path
        self.status_path = status_path
        self.profile_dir = profile_dir
        self.chrome_path = detect_chrome(chrome_path)
        self.channels = channels

    def load_view(self, stage: str, language: str, search: str, status_filter: str, sort: str) -> Dict[str, object]:
        leads = load_leads(self.csv_path)
        latest = latest_status_map(self.status_path)
        items = []
        query = search.strip().lower()
        for lead in leads:
            key = lead_key(lead)
            row = latest.get(key, {})
            last_status = row.get("status", "")
            last_note = row.get("note", "")
            if status_filter and last_status != status_filter:
                continue
            haystack = " ".join([lead.name, lead.city, lead.category]).lower()
            if query and query not in haystack:
                continue
            template = choose_template(lead, "auto", stage)
            message = build_message(lead, template, language)
            whatsapp_url = build_whatsapp_url(lead, message)
            targets = [{"label": label, "url": url} for label, url in build_open_targets(lead, whatsapp_url, self.channels)]
            items.append(
                {
                    "lead_key": key,
                    "name": lead.name,
                    "category": lead.category,
                    "city": lead.city,
                    "phone": lead.phone,
                    "rating": lead.rating,
                    "reviews": lead.reviews,
                    "website": normalize_url(lead.website),
                    "demo_url": normalize_url(lead.demo_url),
                    "score": lead_score(lead),
                    "template": template,
                    "message": message,
                    "last_status": last_status,
                    "last_note": last_note,
                    "targets": targets,
                }
            )
        if sort == "score":
            items.sort(key=lambda item: (-item["score"], item["name"].lower()))
        elif sort == "reviews":
            items.sort(key=lambda item: (-numeric_reviews(item["reviews"]), item["name"].lower()))
        elif sort == "rating":
            items.sort(key=lambda item: (-numeric_rating(item["rating"]), item["name"].lower()))
        elif sort == "name":
            items.sort(key=lambda item: item["name"].lower())
        summary = {"visible": len(items), "total": len(leads)}
        for item in items:
            status = item["last_status"]
            if status:
              summary[status] = summary.get(status, 0) + 1
        return {"leads": items, "summary": summary}

    def get_lead(self, lead_id: str) -> Lead:
        for lead in load_leads(self.csv_path):
            if lead_key(lead) == lead_id:
                return lead
        raise KeyError("Lead not found")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local outreach web UI")
    parser.add_argument("--csv", required=True, help="Path to leads CSV")
    parser.add_argument("--status-csv", default="", help="Optional status CSV path")
    parser.add_argument("--profile-dir", default=str(Path.home() / ".whatsapp-bot-profile-chrome"))
    parser.add_argument("--chrome-path", default="", help="Chrome/Chromium binary path")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--channels", default="instagram,facebook,website,whatsapp,maps")
    return parser.parse_args()


def parse_channels(raw: str) -> List[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def make_handler(app: OutreachApp):
    class Handler(BaseHTTPRequestHandler):
        def _send_json(self, payload: Dict[str, object], status: int = 200) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json_body(self) -> Dict[str, object]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            return json.loads(raw.decode("utf-8"))

        def log_message(self, format: str, *args) -> None:
            return

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/":
                self._send_html(HTML)
                return
            if parsed.path == "/api/leads":
                query = urllib.parse.parse_qs(parsed.query)
                payload = app.load_view(
                    stage=query.get("stage", ["initial"])[0],
                    language=query.get("language", ["sq"])[0],
                    search=query.get("search", [""])[0],
                    status_filter=query.get("status", [""])[0],
                    sort=query.get("sort", ["score"])[0],
                )
                self._send_json(payload)
                return
            self._send_json({"error": "Not found"}, status=404)

        def do_POST(self) -> None:
            try:
                if self.path == "/api/copy":
                    data = self._json_body()
                    ok = copy_to_clipboard(str(data.get("message", "")))
                    self._send_json({"ok": ok})
                    return
                if self.path == "/api/open":
                    data = self._json_body()
                    lead = app.get_lead(str(data.get("lead_key", "")))
                    stage = "initial"
                    language = "sq"
                    template = choose_template(lead, "auto", stage)
                    message = str(data.get("message", "")) or build_message(lead, template, language)
                    whatsapp_url = build_whatsapp_url(lead, message)
                    for _, url in build_open_targets(lead, whatsapp_url, app.channels):
                        open_in_chrome(app.chrome_path, app.profile_dir, url)
                    self._send_json({"ok": True})
                    return
                if self.path == "/api/send_automated":
                    data = self._json_body()
                    lead = app.get_lead(str(data.get("lead_key", "")))
                    message = str(data.get("message", ""))
                    if not lead.phone:
                        raise ValueError("No phone number for this lead")
                    
                    # Launch the standalone sender script
                    # We use the virtualenv python to ensure playwright is available
                    python_bin = str(Path("/home/behar/outreach-assistant/.venv/bin/python"))
                    script_path = str(Path("/home/behar/outreach-assistant/whatsapp_sender.py"))
                    
                    subprocess.run([
                        python_bin, script_path, 
                        app.profile_dir, lead.phone, message
                    ], check=True)
                    
                    self._send_json({"ok": True})
                    return
                if self.path == "/api/status":
                    data = self._json_body()
                    lead = app.get_lead(str(data.get("lead_key", "")))
                    stage = str(data.get("stage", "initial"))
                    language = str(data.get("language", "sq"))
                    template = choose_template(lead, "auto", stage)
                    append_status(
                        app.status_path,
                        lead,
                        template,
                        language,
                        str(data.get("status", "prepared")),
                        str(data.get("note", "")),
                    )
                    self._send_json({"ok": True})
                    return
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json({"error": "Not found"}, status=404)

    return Handler


def main() -> int:
    args = parse_args()
    csv_path = Path(args.csv).expanduser().resolve()
    status_path = Path(args.status_csv).expanduser().resolve() if args.status_csv else default_status_path(csv_path)
    app = OutreachApp(csv_path, status_path, args.profile_dir, args.chrome_path, parse_channels(args.channels))
    server = ThreadingHTTPServer((args.host, args.port), make_handler(app))
    print(f"Outreach UI running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
