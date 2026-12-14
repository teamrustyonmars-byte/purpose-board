"""Load a Purpose Board YAML file."""

from __future__ import annotations

from pathlib import Path

import yaml

KNOWN = {
    "backup_freshness",
    "restic",
    "disk",
    "systemd",
    "http",
    "ping",
    "tls",
    "command",
}


def load_config(path: str | Path) -> dict:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("Config must be a mapping.")
    raw.setdefault("listen", "0.0.0.0:8080")
    raw.setdefault("interval_seconds", 60)
    ntfy = raw.get("ntfy") or {}
    raw["ntfy"] = {
        "enabled": bool(ntfy.get("enabled", False)),
        "url": str(ntfy.get("url") or ""),
        "topic": str(ntfy.get("topic") or ""),
        "token": str(ntfy.get("token") or ""),
    }
    checks = raw.get("checks") or []
    if not isinstance(checks, list):
        raise ValueError("checks must be a list.")
    seen = set()
    for item in checks:
        if not isinstance(item, dict) or "id" not in item or "type" not in item:
            raise ValueError("Each check needs an id and a type.")
        if item["id"] in seen:
            raise ValueError(f"Duplicate check id: {item['id']}")
        seen.add(item["id"])
        if item["type"] not in KNOWN:
            raise ValueError(f"Unknown check type: {item['type']}")
        item.setdefault("name", item["id"])
    raw["checks"] = checks
    return raw


def split_listen(value: str) -> tuple[str, int]:
    host, _, port = str(value).rpartition(":")
    if not host:
        host = "0.0.0.0"
    return host, int(port or "8080")
