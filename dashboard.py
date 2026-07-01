"""
dashboard.py — Reads structured.json and generates index.html.
Features:
  - Topic grouping (lessons grouped by theme/subject)
  - Real-time search bar
  - Mobile-responsive design
  - Collapsible sources for fact-checking
"""

import json
import os
from config import STRUCTURED_JSON, DASHBOARD_HTML


def urgency_color(urgency):
    return {
        "high": "#ff4d4d",
        "medium": "#ffaa00",
        "low": "#4caf50"
    }.get((urgency or "low").lower(), "#888")


def source_block(sources):
    if not sources:
        return ""
    items = ""
    for s in sources:
        meta = s.get("meta", "").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
        text = s.get("text", "").replace("<", "&lt;").replace(">", "&gt;")
        sid = s.get("id", "?")
        items += (
            '<div class="src-item">'
            '<span class="src-id">#' + sid + '</span>'
            '<span class="src-meta">' + meta + '</span>'
            '<span class="src-text">' + text + '</span>'
            '</div>'
        )
    return (
        '<details class="sources">'
        '<summary>🔍 View sources</summary>'
        '<div class="src-list">' + items + '</div>'
        '</details>'
    )


def card(title, tags_html, sources, border_color="#333", icon="", search_text=""):
    src = source_block(sources)
    return (
        '<div class="card" data-search="' + search_text.replace('"', '&quot;').replace('<', '&lt;').replace('>', '&gt;') + '" '
        'style="border-left:4px solid ' + border_color + '">'
        '<div class="card-title">' + icon + title + '</div>'
        '<div class="card-meta">' + tags_html + '</div>'
        + src +
        '</div>'
    )


def tag(text, cls=""):
    return '<span class="tag ' + cls + '">' + text + '</span>'


def group_lessons_by_topic(lessons):
    """Group lessons into thematic categories."""
    groups = {}
    for item in lessons:
        subject = item.get("subject") or "Sonstiges"
        # Extract the main topic from subject
        parts = [p.strip() for p in subject.split("|")]
        # Use the most specific part as group key
        main_topic = parts[-1] if len(parts) > 1 else parts[0]
        # Normalize common topics
        main_topic = main_topic.strip()
        if main_topic not in groups:
            groups[main_topic] = []
        groups[main_topic].append(item)

    # Sort groups by number of items (largest first)
    sorted_groups = sorted(groups.items(), key=lambda x: -len(x[1]))
    return sorted_groups


def generate_dashboard(structured_file=None) -> str:
    """Generate index.html from structured.json. Returns the output path."""
    src = structured_file or STRUCTURED_JSON
    print(f"[dashboard] Reading structured data from {src}")

    if not os.path.exists(str(src)):
        print(f"[dashboard] No data file found. Generating empty dashboard.")
        data = {"deadlines": [], "lessons": [], "events": [], "warnings": [], "_meta": {}}
    else:
        with open(str(src), "r", encoding="utf-8") as f:
            data = json.load(f)

    deadlines    = data.get("deadlines", [])
    lessons      = data.get("lessons", [])
    events       = data.get("events", [])
    warnings     = data.get("warnings", [])
    meta         = data.get("_meta", {})

    processed_at = meta.get("processed_at", meta.get("generated_at", "unknown"))
    group_name   = meta.get("group_name", "Study Group")
    msg_count    = meta.get("message_count", 0)

    # Group lessons by topic
    lesson_groups = group_lessons_by_topic(lessons)

    # ── Card builders ──

    def deadline_cards(items):
        if not items:
            return '<p class="empty">No deadlines found</p>'
        order = {"high": 0, "medium": 1, "low": 2}
        items = sorted(items, key=lambda x: order.get((x.get("urgency") or "low").lower(), 2))
        out = []
        for item in items:
            color = urgency_color(item.get("urgency"))
            urg_label = (item.get("urgency") or "?").upper()
            subj = item.get("subject") or "?"
            tags = (
                tag(subj, "subject") +
                tag("📅 " + (item.get("due_date") or "?"), "date") +
                '<span class="tag urgency" style="background:' + color + '22;color:' + color + '">' + urg_label + '</span>'
            )
            search_text = " ".join([
                item.get("title") or "",
                item.get("subject") or "",
                item.get("due_date") or "",
                item.get("details") or "",
                item.get("urgency") or "",
            ]).lower()
            out.append(card(item.get("title") or "—", tags, item.get("sources") or [], color, "⏰ ", search_text))
        return "\n".join(out)

    def lesson_cards_grouped(groups):
        if not groups:
            return '<p class="empty">No lessons found</p>'
        out = []
        for group_name, items in groups:
            # Group header
            out.append(
                '<div class="group-header" data-group="' + group_name.replace('"', '&quot;') + '">'
                '<span class="group-icon">📂</span>'
                '<span class="group-name">' + group_name + '</span>'
                '<span class="group-count">' + str(len(items)) + '</span>'
                '</div>'
            )
            # Cards within group
            out.append('<div class="group-body">')
            for item in items:
                subj = item.get("subject") or ""
                card_title = item.get("topic") or item.get("title") or "—"
                # Only show subject tag if it's meaningful
                item_date = item.get("date")
                has_date = item_date and item_date.strip() and item_date != "?"
                tags_parts = []
                if subj and subj != "?" and subj.lower() not in ("unknown", "unspecified"):
                    tags_parts.append(tag(subj, "subject"))
                if has_date:
                    tags_parts.append(tag("📅 " + item_date, "date"))
                tags = "".join(tags_parts)
                search_text = " ".join([
                    item.get("topic") or "",
                    item.get("title") or "",
                    item.get("subject") or "",
                    item.get("date") or "",
                    item.get("details") or "",
                ]).lower()
                out.append(card(card_title, tags, item.get("sources") or [], "#4a90d9", "📚 ", search_text))
            out.append('</div>')
        return "\n".join(out)

    def event_cards(items):
        if not items:
            return '<p class="empty">No events found</p>'
        # Sort by date (newest first)
        items = sorted(items, key=lambda x: x.get("date") or "00.00.0000", reverse=True)
        out = []
        for item in items:
            loc = item.get("location") or ""
            tags = (
                tag("📅 " + (item.get("date") or "?"), "date") +
                (tag("📍 " + loc) if loc and loc != "unspecified" else "")
            )
            search_text = " ".join([
                item.get("title") or "",
                item.get("date") or "",
                item.get("location") or "",
                item.get("details") or "",
            ]).lower()
            out.append(card(item.get("title") or "—", tags, item.get("sources") or [], "#a855f7", "📣 ", search_text))
        return "\n".join(out)

    def warning_cards(items):
        if not items:
            return ""
        order = {"high": 0, "medium": 1, "low": 2}
        items = sorted(items, key=lambda x: order.get((x.get("urgency") or "low").lower(), 2))
        out = []
        for item in items:
            color = urgency_color(item.get("urgency"))
            urg_label = (item.get("urgency") or "?").upper()
            subj = item.get("subject") or "allgemein"
            tags = (
                tag(subj, "subject") +
                '<span class="tag urgency" style="background:' + color + '22;color:' + color + '">' + urg_label + '</span>'
            )
            src = source_block(item.get("sources") or [])
            message = item.get("message") or item.get("text") or "—"
            search_text = " ".join([
                message,
                item.get("subject") or "",
                item.get("urgency") or "",
            ]).lower()
            out.append(
                '<div class="card warning" data-search="' + search_text.replace('"', '&quot;') + '" '
                'style="border-left:4px solid ' + color + '">'
                '<div class="card-title">⚠️ ' + message + '</div>'
                '<div class="card-meta">' + tags + '</div>'
                + src +
                '</div>'
            )
        return "\n".join(out)

    # ── Build HTML ──

    critical = [d for d in deadlines if (d.get("urgency") or "").lower() == "high"]
    deadline_col = deadline_cards(deadlines)
    lesson_col   = lesson_cards_grouped(lesson_groups)
    event_col    = event_cards(events)
    warning_section = warning_cards(warnings)

    critical_html = ""
    if critical:
        items_html = ""
        for item in critical:
            due = item.get("due_date") or item.get("date") or "?"
            src = source_block(item.get("sources") or [])
            items_html += (
                '<div class="critical-item">'
                '<div class="critical-icon">🚨</div>'
                '<div class="critical-body">'
                '<div class="critical-title">' + (item.get("title") or "—") + '</div>'
                '<div class="critical-meta">📅 ' + due + ' &nbsp;·&nbsp; ' + tag(item.get("subject") or "?") + '</div>'
                + src +
                '</div></div>'
            )
        critical_html = (
            '<div class="critical-banner">'
            '<div class="critical-header">🔴 CRITICAL DEADLINES — HANDLE ASAP</div>'
            + items_html +
            '</div>'
        )

    warnings_html = (
        '<div class="section-warnings"><h2>⚠️ Warnings</h2>' + warning_section + '</div>'
        if warning_section else ""
    )

    # Stats
    total_items = len(deadlines) + len(lessons) + len(events) + len(warnings)

    html = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>WA Group Dashboard</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Segoe UI',system-ui,-apple-system,sans-serif;background:#0f1117;color:#e0e0e0;padding:20px;min-height:100vh}
header{margin-bottom:24px}
header h1{font-size:1.4rem;font-weight:700;color:#fff;display:flex;align-items:center;gap:8px}
header p{font-size:0.78rem;color:#555;margin-top:4px}
.stats{display:flex;gap:12px;margin-top:12px;flex-wrap:wrap}
.stat{background:#1a1d27;border-radius:8px;padding:8px 14px;display:flex;align-items:center;gap:6px}
.stat-num{font-size:1.2rem;font-weight:700;color:#fff}
.stat-label{font-size:0.7rem;color:#666;text-transform:uppercase;letter-spacing:0.5px}

/* Search */
.search-bar{position:sticky;top:0;z-index:100;background:#0f1117;padding:12px 0;margin-bottom:20px;border-bottom:1px solid #1e1e1e}
.search-input{width:100%;padding:12px 16px 12px 42px;background:#1a1d27;border:1px solid #2a2d3a;border-radius:10px;color:#e0e0e0;font-size:0.9rem;outline:none;transition:border-color 0.2s}
.search-input:focus{border-color:#4a90d9}
.search-input::placeholder{color:#555}
.search-icon{position:absolute;left:14px;top:50%;transform:translateY(-50%);color:#555;font-size:1rem}
.search-hint{font-size:0.7rem;color:#444;margin-top:6px;text-align:center}
.search-count{font-size:0.75rem;color:#4a90d9;text-align:center;margin-top:4px;min-height:18px}

/* Tab navigation */
.tabs{display:flex;gap:4px;margin-bottom:20px;overflow-x:auto;padding-bottom:4px}
.tab{padding:8px 16px;border-radius:8px;background:#1a1d27;color:#888;font-size:0.8rem;font-weight:500;cursor:pointer;border:none;white-space:nowrap;transition:all 0.2s}
.tab:hover{color:#ccc;background:#252836}
.tab.active{color:#fff;background:#2a5298}
.tab-count{font-size:0.65rem;background:#252836;padding:2px 6px;border-radius:10px;margin-left:4px}

/* Grid */
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:20px}
.column{min-width:0}
.column h2{font-size:0.78rem;text-transform:uppercase;letter-spacing:1px;color:#666;margin-bottom:14px;padding-bottom:8px;border-bottom:1px solid #1e1e1e}
.column.hidden{display:none}

/* Cards */
.card{background:#1a1d27;border-radius:10px;padding:14px 16px;margin-bottom:10px;border-left:4px solid #333;transition:transform 0.1s,opacity 0.2s}
.card:hover{transform:translateX(2px)}
.card.warning{background:#1d1212}
.card.search-hidden{display:none}
.card-title{font-size:0.92rem;font-weight:600;color:#fff;margin-bottom:8px;line-height:1.4}
.card-meta{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:6px}
.tag{font-size:0.68rem;padding:3px 8px;border-radius:20px;background:#252836;color:#aaa}
.tag.subject{background:#1e2a3a;color:#6fb3f2}
.tag.date{background:#1a2a1a;color:#7ecb7e}

/* Lesson groups */
.group-header{display:flex;align-items:center;gap:8px;padding:10px 0;margin-top:16px;cursor:pointer;user-select:none}
.group-header:first-child{margin-top:0}
.group-icon{font-size:0.9rem}
.group-name{font-size:0.88rem;font-weight:600;color:#6fb3f2;flex:1}
.group-count{font-size:0.7rem;color:#555;background:#252836;padding:2px 8px;border-radius:12px}
.group-header.collapsed .group-icon{transform:rotate(-90deg)}
.group-body{overflow:hidden;transition:max-height 0.3s ease}
.group-body.collapsed{max-height:0!important;padding:0}
.group-body .card{margin-bottom:8px}

/* Sources */
details.sources{margin-top:8px}
details.sources summary{font-size:0.7rem;color:#555;cursor:pointer;list-style:none;display:inline-flex;align-items:center;gap:4px;padding:3px 6px;border-radius:6px;background:#1e1e2e;transition:color 0.15s}
details.sources summary:hover{color:#aaa}
details.sources[open] summary{color:#aaa}
.src-list{margin-top:8px;display:flex;flex-direction:column;gap:6px}
.src-item{background:#12131c;border-radius:7px;padding:8px 10px;display:grid;grid-template-columns:auto 1fr;grid-template-rows:auto auto;gap:2px 8px}
.src-id{font-size:0.65rem;color:#444;font-family:monospace;grid-row:1;grid-column:1;align-self:center}
.src-meta{font-size:0.65rem;color:#445;grid-row:1;grid-column:2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.src-text{font-size:0.75rem;color:#888;font-style:italic;line-height:1.4;grid-row:2;grid-column:1/-1}

.empty{color:#333;font-size:0.82rem;font-style:italic}

/* Warnings */
.section-warnings{margin-top:28px;padding-top:20px;border-top:1px solid #1a1a1a}
.section-warnings h2{font-size:0.75rem;color:#444;text-transform:uppercase;letter-spacing:1px;margin-bottom:12px}

/* Critical banner */
.critical-banner{background:#2a0a0a;border:2px solid #ff3333;border-radius:12px;padding:16px 20px;margin-bottom:24px}
.critical-header{font-size:0.85rem;font-weight:800;color:#ff4444;letter-spacing:1px;margin-bottom:12px;text-transform:uppercase}
.critical-item{display:flex;gap:12px;padding:10px 0;border-top:1px solid #3a1515}
.critical-item:first-child{border-top:none}
.critical-icon{font-size:1.5rem;flex-shrink:0;line-height:1}
.critical-body{flex:1;min-width:0}
.critical-title{font-size:1rem;font-weight:700;color:#fff;margin-bottom:4px}
.critical-meta{font-size:0.78rem;color:#ff8888;margin-bottom:4px}
.critical-banner .sources summary{color:#ff6666}
.critical-banner .sources summary:hover{color:#ff9999}
.critical-banner .src-item{background:#1f0a0a}

/* Footer */
.footer{margin-top:32px;padding-top:16px;border-top:1px solid #1a1a1e;text-align:center;font-size:0.7rem;color:#333}

/* ── Mobile ── */
@media (max-width: 768px) {
    body{padding:12px}
    .grid{grid-template-columns:1fr!important}
    .tabs{gap:2px}
    .tab{padding:6px 12px;font-size:0.75rem}
    .stat{padding:6px 10px}
    .stat-num{font-size:1rem}
    header h1{font-size:1.2rem}
    .card{padding:12px}
}
@media (max-width: 480px) {
    .stats{gap:6px}
    .stat{flex:1;min-width:0;justify-content:center}
    .search-input{font-size:0.85rem;padding:10px 14px 10px 38px}
}
</style>
</head>
<body>

<header>
  <h1>📋 WA Group Dashboard</h1>
  <p>''' + group_name + ''' &nbsp;·&nbsp; Updated ''' + processed_at + '''</p>
  <div class="stats">
    <div class="stat"><span class="stat-num">''' + str(msg_count) + '''</span><span class="stat-label">Messages</span></div>
    <div class="stat"><span class="stat-num">''' + str(len(deadlines)) + '''</span><span class="stat-label">Deadlines</span></div>
    <div class="stat"><span class="stat-num">''' + str(len(lessons)) + '''</span><span class="stat-label">Lessons</span></div>
    <div class="stat"><span class="stat-num">''' + str(len(events)) + '''</span><span class="stat-label">Events</span></div>
    <div class="stat"><span class="stat-num">''' + str(len(warnings)) + '''</span><span class="stat-label">Warnings</span></div>
  </div>
</header>

<div class="search-bar">
  <span class="search-icon">🔍</span>
  <input type="text" class="search-input" placeholder="Search deadlines, lessons, events, warnings..." id="searchInput" autocomplete="off">
  <div class="search-count" id="searchCount"></div>
</div>

''' + critical_html + '''

<div class="tabs" id="tabs">
  <button class="tab active" data-tab="all">All</button>
  <button class="tab" data-tab="deadlines">⏰ Deadlines <span class="tab-count">''' + str(len(deadlines)) + '''</span></button>
  <button class="tab" data-tab="lessons">📚 Lessons <span class="tab-count">''' + str(len(lessons)) + '''</span></button>
  <button class="tab" data-tab="events">📣 Events <span class="tab-count">''' + str(len(events)) + '''</span></button>
  <button class="tab" data-tab="warnings">⚠️ Warnings <span class="tab-count">''' + str(len(warnings)) + '''</span></button>
</div>

<div class="grid">
  <div class="column" data-column="deadlines"><h2>⏰ Deadlines</h2>
''' + deadline_col + '''
  </div>
  <div class="column" data-column="lessons"><h2>📚 Lessons</h2>
''' + lesson_col + '''
  </div>
  <div class="column" data-column="events"><h2>📣 Events</h2>
''' + event_col + '''
  </div>
</div>

''' + warnings_html + '''

<div class="footer">
  Generated by WA Group Dashboard &nbsp;·&nbsp; ''' + str(total_items) + ''' items extracted from ''' + str(msg_count) + ''' messages
</div>

<script>
// ── Search ──
const searchInput = document.getElementById('searchInput');
const searchCount = document.getElementById('searchCount');
const allCards = document.querySelectorAll('.card[data-search]');

searchInput.addEventListener('input', function() {
  const q = this.value.toLowerCase().trim();
  let shown = 0;
  let total = allCards.length;

  allCards.forEach(card => {
    const text = card.getAttribute('data-search') || '';
    if (!q || text.includes(q)) {
      card.classList.remove('search-hidden');
      shown++;
    } else {
      card.classList.add('search-hidden');
    }
  });

  // Also hide/show group headers based on whether they have visible cards
  document.querySelectorAll('.group-header').forEach(header => {
    const body = header.nextElementSibling;
    if (body && body.classList.contains('group-body')) {
      const visibleCards = body.querySelectorAll('.card:not(.search-hidden)');
      if (q && visibleCards.length === 0) {
        header.classList.add('search-hidden');
        body.classList.add('search-hidden');
      } else {
        header.classList.remove('search-hidden');
        body.classList.remove('search-hidden');
      }
    }
  });

  if (q) {
    searchCount.textContent = shown + ' of ' + total + ' items match "' + q + '"';
  } else {
    searchCount.textContent = '';
  }
});

// ── Tab filtering ──
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', function() {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    this.classList.add('active');
    const target = this.getAttribute('data-tab');

    document.querySelectorAll('.column').forEach(col => {
      if (target === 'all' || col.getAttribute('data-column') === target) {
        col.classList.remove('hidden');
      } else {
        col.classList.add('hidden');
      }
    });

    // Warnings section
    const warnings = document.querySelector('.section-warnings');
    if (warnings) {
      if (target === 'all' || target === 'warnings') {
        warnings.style.display = '';
      } else {
        warnings.style.display = 'none';
      }
    }
  });
});

// ── Group collapse/expand ──
document.querySelectorAll('.group-header').forEach(header => {
  header.addEventListener('click', function() {
    this.classList.toggle('collapsed');
    const body = this.nextElementSibling;
    if (body && body.classList.contains('group-body')) {
      body.classList.toggle('collapsed');
    }
  });
});
</script>

</body>
</html>'''

    output_path = str(DASHBOARD_HTML)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"[dashboard] Generated {output_path}")
    print(f"   Open: file://{os.path.abspath(output_path)}")
    return output_path


if __name__ == "__main__":
    generate_dashboard()
