"""Run checks, count repeats, and alert only when the state changes."""

from __future__ import annotations

import urllib.request
from datetime import datetime, timezone

from purpose_board.checks import run_check
from purpose_board.store import connect


def since(iso: str | None, now: datetime | None = None) -> str:
    if not iso:
        return "never"
    then = datetime.fromisoformat(iso)
    if then.tzinfo is None:
        then = then.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    seconds = int((current - then).total_seconds())
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        minutes = seconds // 60
        unit = "minute" if minutes == 1 else "minutes"
        return f"{minutes} {unit} ago"
    if seconds < 86400:
        hours = seconds // 3600
        unit = "hour" if hours == 1 else "hours"
        return f"{hours} {unit} ago"
    days = seconds // 86400
    unit = "day" if days == 1 else "days"
    return f"{days} {unit} ago"


def send_ntfy(url: str, topic: str, token: str, message: str) -> None:
    target = f"{url.rstrip('/')}/{topic}"
    req = urllib.request.Request(target, data=message.encode("utf-8"), method="POST")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=5) as resp:
        resp.read()


def _notify(ntfy: dict, message: str, sender) -> None:
    if not ntfy or not ntfy.get("enabled"):
        return
    url = ntfy.get("url") or ""
    topic = ntfy.get("topic") or ""
    if not url or not topic:
        return
    try:
        sender(url, topic, ntfy.get("token") or "", message)
    except Exception:
        return


def run_one(db_path: str, spec: dict, ntfy: dict | None = None, sender=send_ntfy) -> dict:
    state, reason = run_check(spec)
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    with connect(db_path) as conn:
        prev = conn.execute("SELECT * FROM checks WHERE id = ?", (spec["id"],)).fetchone()
        prev_state = prev["state"] if prev else "pending"
        prev_repeat = int(prev["repeat_count"]) if prev else 0
        prev_pass = prev["last_pass"] if prev else None
        if state == "fail":
            repeat = (prev_repeat if prev_state == "fail" else 0) + 1
            last_pass = prev_pass
            if prev_state != "fail":
                _notify(ntfy or {}, f"{spec.get('name') or spec['id']} failed. {reason}", sender)
        else:
            repeat = 0
            last_pass = now
            if prev_state == "fail":
                _notify(ntfy or {}, f"{spec.get('name') or spec['id']} recovered. {reason}", sender)
        conn.execute(
            """
            INSERT INTO checks
            (id, name, type, state, reason, last_run, last_pass, repeat_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                type = excluded.type,
                state = excluded.state,
                reason = excluded.reason,
                last_run = excluded.last_run,
                last_pass = excluded.last_pass,
                repeat_count = excluded.repeat_count
            """,
            (
                spec["id"],
                spec.get("name") or spec["id"],
                spec["type"],
                state,
                reason,
                now,
                last_pass,
                repeat,
            ),
        )
        conn.commit()
    return {
        "id": spec["id"],
        "name": spec.get("name") or spec["id"],
        "type": spec["type"],
        "state": state,
        "reason": reason,
        "last_run": now,
        "last_pass": last_pass,
        "repeat_count": repeat,
        "since_last_pass": since(last_pass),
    }


def run_many(db_path: str, checks: list[dict], ntfy: dict | None = None, sender=send_ntfy) -> list[dict]:
    return [run_one(db_path, spec, ntfy, sender) for spec in checks]


def rows_as_dicts(rows) -> list[dict]:
    out = []
    for row in rows:
        item = dict(row)
        item["since_last_pass"] = since(item.get("last_pass"))
        out.append(item)
    return out


