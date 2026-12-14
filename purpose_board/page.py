"""The one dashboard page. No external assets."""

from __future__ import annotations

from html import escape

ICONS = {
    "backup_freshness": (
        '<svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path fill="currentColor" d="M4 7h16v12H4z"/>'
        '<path fill="#071422" d="M4 7h16v3H4z"/>'
        '<path fill="currentColor" d="M8 4h8v3H8z"/></svg>'
    ),
    "restic": (
        '<svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path fill="currentColor" d="M4 7h16v12H4z"/>'
        '<path fill="#071422" d="M4 7h16v3H4z"/>'
        '<path fill="currentColor" d="M8 4h8v3H8z"/></svg>'
    ),
    "disk": (
        '<svg viewBox="0 0 24 24" aria-hidden="true">'
        '<ellipse cx="12" cy="7" rx="8" ry="3" fill="currentColor"/>'
        '<path fill="currentColor" d="M4 7v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7"/>'
        '<ellipse cx="12" cy="17" rx="8" ry="3" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>'
    ),
    "systemd": (
        '<svg viewBox="0 0 24 24" aria-hidden="true">'
        '<circle cx="12" cy="12" r="3" fill="currentColor"/>'
        '<path fill="currentColor" d="M11 2h2v4h-2zM11 18h2v4h-2zM2 11h4v2H2zM18 11h4v2h-4z'
        'M4.9 4.9l1.4 1.4 2.1-2.1-1.4-1.4zM15.6 19.8l1.4 1.4 2.1-2.1-1.4-1.4z'
        'M4.9 19.1l2.1-2.1-1.4-1.4-2.1 2.1zM17.7 6.3l2.1-2.1-1.4-1.4-2.1 2.1z"/></svg>'
    ),
    "http": (
        '<svg viewBox="0 0 24 24" aria-hidden="true">'
        '<circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/>'
        '<ellipse cx="12" cy="12" rx="3.5" ry="8" fill="none" stroke="currentColor" stroke-width="2"/>'
        '<path d="M4 12h16" stroke="currentColor" stroke-width="2"/></svg>'
    ),
    "ping": (
        '<svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path fill="none" stroke="currentColor" stroke-width="2" d="M5 15a8 8 0 0 1 14 0"/>'
        '<path fill="none" stroke="currentColor" stroke-width="2" d="M8 15a5 5 0 0 1 8 0"/>'
        '<circle cx="12" cy="17" r="1.6" fill="currentColor"/></svg>'
    ),
    "tls": (
        '<svg viewBox="0 0 24 24" aria-hidden="true">'
        '<rect x="6" y="10" width="12" height="9" rx="1.5" fill="currentColor"/>'
        '<path fill="none" stroke="currentColor" stroke-width="2" d="M8 10V8a4 4 0 0 1 8 0v2"/></svg>'
    ),
    "command": (
        '<svg viewBox="0 0 24 24" aria-hidden="true">'
        '<rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="2"/>'
        '<path d="M7 10l3 2-3 2M12 14h5" stroke="currentColor" stroke-width="2" fill="none"/></svg>'
    ),
}


def render_page(rows: list[dict]) -> str:
    counts = {"pass": 0, "fail": 0, "pending": 0}
    cards = []
    for row in rows:
        state = row.get("state") or "pending"
        if state not in counts:
            state = "pending"
        counts[state] += 1
        icon = ICONS.get(row.get("type"), ICONS["command"])
        repeat = int(row.get("repeat_count") or 0)
        repeat_html = f"<p class='repeat'>Failed {repeat} times</p>" if repeat else ""
        cards.append(
            "<article class='card'>"
            f"<div class='icon'>{icon}</div>"
            f"<h2>{escape(str(row.get('name') or ''))}</h2>"
            f"<p class='state {escape(state)}'>{escape(state)}</p>"
            f"<p class='reason'>{escape(str(row.get('reason') or ''))}</p>"
            f"<p class='meta'>Last pass: {escape(str(row.get('since_last_pass') or 'never'))}</p>"
            f"{repeat_html}"
            "</article>"
        )
    body = "\n".join(cards) or "<p class='reason'>No checks in the config yet.</p>"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Purpose Board</title>
<style>
:root {{
  --bg: #071422;
  --card: #10263d;
  --line: #1e4468;
  --text: #e7f1f8;
  --muted: #93b0c8;
  --accent: #38bdf8;
  --ok: #1faa4a;
  --bad: #e24b4b;
  --pending: #8aa0b4;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font: 18px/1.45 system-ui, sans-serif;
}}
header {{
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: flex-end;
  padding: 28px 32px 8px;
}}
h1 {{ font-size: 40px; margin: 0; letter-spacing: -0.03em; }}
h2 {{ font-size: 22px; margin: 0; }}
.sub {{ color: var(--muted); font-size: 20px; margin: 4px 0 0; }}
button {{
  background: var(--accent);
  color: #071422;
  border: 0;
  border-radius: 10px;
  font-size: 18px;
  font-weight: 700;
  padding: 10px 16px;
  cursor: pointer;
}}
.counts {{ display: flex; gap: 18px; padding: 8px 32px 20px; font-size: 18px; }}
.counts b.pass {{ color: var(--ok); }}
.counts b.fail {{ color: var(--bad); }}
.counts b.pending {{ color: var(--pending); }}
.grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 16px;
  padding: 0 32px 48px;
}}
.card {{
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 18px 18px 14px;
}}
.icon {{ color: var(--accent); width: 36px; height: 36px; }}
.icon svg {{ width: 36px; height: 36px; display: block; }}
.state {{ margin: 8px 0 4px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; }}
.state.pass {{ color: var(--ok); }}
.state.fail {{ color: var(--bad); }}
.state.pending {{ color: var(--pending); }}
.reason, .meta, .repeat {{ margin: 4px 0; }}
.meta, .repeat {{ color: var(--muted); }}
.repeat {{ color: var(--bad); font-weight: 700; }}
@media (max-width: 700px) {{
  header, .counts, .grid {{ padding-left: 16px; padding-right: 16px; }}
  header {{ flex-direction: column; align-items: flex-start; }}
  h1 {{ font-size: 32px; }}
  .grid {{ grid-template-columns: 1fr; }}
}}
</style>
</head>
<body>
<header>
  <div>
    <h1>Purpose Board</h1>
    <p class="sub">Is it doing its job?</p>
  </div>
  <button type="button" id="run">Check now</button>
</header>
<section class="counts">
  <span><b class="pass" id="n-pass">{counts['pass']}</b> passing</span>
  <span><b class="fail" id="n-fail">{counts['fail']}</b> failing</span>
  <span><b class="pending" id="n-pending">{counts['pending']}</b> pending</span>
</section>
<main class="grid" id="cards">
{body}
</main>
<script>
async function paint(rows) {{
  const counts = {{pass: 0, fail: 0, pending: 0}};
  const cards = document.getElementById("cards");
  cards.replaceChildren();
  for (const row of rows) {{
    const state = counts[row.state] === undefined ? "pending" : row.state;
    counts[state] += 1;
    const card = document.createElement("article");
    card.className = "card";
    const icon = document.createElement("div");
    icon.className = "icon";
    icon.innerHTML = ICONS[row.type] || ICONS.command;
    const title = document.createElement("h2");
    title.textContent = row.name || "";
    const pill = document.createElement("p");
    pill.className = "state " + state;
    pill.textContent = state;
    const reason = document.createElement("p");
    reason.className = "reason";
    reason.textContent = row.reason || "";
    const meta = document.createElement("p");
    meta.className = "meta";
    meta.textContent = "Last pass: " + (row.since_last_pass || "never");
    card.append(icon, title, pill, reason, meta);
    if (row.repeat_count) {{
      const repeat = document.createElement("p");
      repeat.className = "repeat";
      repeat.textContent = "Failed " + row.repeat_count + " times";
      card.append(repeat);
    }}
    cards.append(card);
  }}
  document.getElementById("n-pass").textContent = counts.pass;
  document.getElementById("n-fail").textContent = counts.fail;
  document.getElementById("n-pending").textContent = counts.pending;
}}
const ICONS = {icon_js()};
async function refresh() {{
  const response = await fetch("/api/checks");
  paint(await response.json());
}}
document.getElementById("run").addEventListener("click", async () => {{
  await fetch("/api/run", {{method: "POST"}});
  await refresh();
}});
setInterval(refresh, 15000);
</script>
</body>
</html>
"""


def icon_js() -> str:
    import json
    return json.dumps(ICONS)
