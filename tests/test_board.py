"""Purpose Board behaviour. No network beyond 127.0.0.1."""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from purpose_board.app import create_app
from purpose_board.checks import judge_cert, run_check
from purpose_board.config import load_config
from purpose_board.service import run_one, since
from purpose_board.store import ensure_pending


def test_since_words():
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    assert since(None, now) == "never"
    assert since((now - timedelta(minutes=5)).isoformat(), now) == "5 minutes ago"
    assert since((now - timedelta(hours=2)).isoformat(), now) == "2 hours ago"


def test_backup_pass_and_missing(tmp_path: Path):
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    (fresh / "snap.bin").write_text("ok", encoding="utf-8")
    state, reason = run_check(
        {"type": "backup_freshness", "path": str(fresh), "max_age_hours": 26}
    )
    assert state == "pass"
    assert "hours old" in reason
    state, reason = run_check(
        {"type": "backup_freshness", "path": str(tmp_path / "missing"), "max_age_hours": 26}
    )
    assert state == "fail"
    assert reason == "Backup folder is missing."


def test_repeat_then_recovery(tmp_path: Path):
    db = str(tmp_path / "board.db")
    folder = tmp_path / "backups"
    spec = {
        "id": "backups",
        "name": "Backup folder",
        "type": "backup_freshness",
        "path": str(folder),
        "max_age_hours": 26,
    }
    sent = []
    first = run_one(db, spec, sender=lambda *a: sent.append(a))
    second = run_one(db, spec, sender=lambda *a: sent.append(a))
    assert first["state"] == "fail"
    assert first["repeat_count"] == 1
    assert second["repeat_count"] == 2
    assert sent == []
    folder.mkdir()
    (folder / "snap.bin").write_text("ok", encoding="utf-8")
    third = run_one(db, spec, {"enabled": True, "url": "http://127.0.0.1", "topic": "t", "token": ""}, sender=lambda *a: sent.append(a))
    assert third["state"] == "pass"
    assert third["repeat_count"] == 0
    assert len(sent) == 1
    assert "recovered" in sent[0][3]


def test_ntfy_only_on_change(tmp_path: Path):
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            hits.append((self.path, self.rfile.read(size).decode()))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    db = str(tmp_path / "board.db")
    spec = {"id": "cmd", "name": "Sample", "type": "command", "command": ["false"]}
    ntfy = {
        "enabled": True,
        "url": f"http://127.0.0.1:{port}",
        "topic": "purpose-board-demo",
        "token": "",
    }
    try:
        run_one(db, spec, ntfy)
        run_one(db, spec, ntfy)
        spec["command"] = ["true"]
        run_one(db, spec, ntfy)
    finally:
        server.shutdown()
    assert [path for path, _body in hits] == ["/purpose-board-demo", "/purpose-board-demo"]
    assert "failed" in hits[0][1]
    assert "recovered" in hits[1][1]


def test_disk_command_and_ping(monkeypatch):
    fail, reason = run_check({"type": "disk", "mount": "/", "fail_percent": 1})
    assert fail == "fail"
    assert "%" in reason and "free" in reason
    ok, reason = run_check({"type": "disk", "mount": "/", "fail_percent": 101})
    assert ok == "pass"

    assert run_check({"type": "command", "command": ["true"]})[0] == "pass"
    state, reason = run_check({"type": "command", "command": ["false"]})
    assert state == "fail"
    assert "Exit code" in reason

    def fake_run(argv, **_kwargs):
        class Proc:
            returncode = 0 if argv[-1] == "127.0.0.1" else 1
            stdout = ""
            stderr = ""
        return Proc()

    monkeypatch.setattr("purpose_board.checks.subprocess.run", fake_run)
    assert run_check({"type": "ping", "host": "127.0.0.1"})[0] == "pass"
    assert run_check({"type": "ping", "host": "192.0.2.50"})[1] == "No answer."


def test_http_local():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"hello purpose"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    try:
        assert run_check({"type": "http", "url": url, "expect_status": 200, "expect_text": "purpose"})[0] == "pass"
        assert run_check({"type": "http", "url": url, "expect_status": 201})[0] == "fail"
        assert run_check({"type": "http", "url": "file:///tmp/x"})[0] == "fail"
    finally:
        server.shutdown()


def test_systemd_monkeypatch(monkeypatch):
    def fake_run(argv, **_kwargs):
        class Proc:
            returncode = 0
            stdout = "broken.service loaded failed failed boom\n"
            stderr = ""
        return Proc()

    monkeypatch.setattr("purpose_board.checks.subprocess.run", fake_run)
    state, reason = run_check({"type": "systemd"})
    assert state == "fail"
    assert "broken.service" in reason


def test_restic_missing_binary(monkeypatch):
    monkeypatch.setattr("purpose_board.checks.shutil.which", lambda _name: None)
    state, reason = run_check({"type": "restic", "repo": "/var/backups/restic-example", "max_age_hours": 26})
    assert state == "fail"
    assert reason == "restic is not installed."


def test_restic_snapshot_age(monkeypatch):
    recent = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def fake_run(argv, **_kwargs):
        class Proc:
            returncode = 0
            stdout = json.dumps([{"time": recent}])
            stderr = ""
        return Proc()

    monkeypatch.setattr("purpose_board.checks.shutil.which", lambda _name: "/usr/bin/restic")
    monkeypatch.setattr("purpose_board.checks.subprocess.run", fake_run)
    state, reason = run_check({"type": "restic", "repo": "/var/backups/restic-example", "max_age_hours": 26})
    assert state == "pass"
    assert "hours old" in reason


def test_certificate_dates():
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    soon = "Jun 10 00:00:00 2026 GMT"
    later = "Dec  1 00:00:00 2026 GMT"
    old = "May  1 00:00:00 2026 GMT"
    assert judge_cert(soon, 14, now)[0] == "fail"
    assert judge_cert(later, 14, now)[0] == "pass"
    assert "expired" in judge_cert(old, 14, now)[1]


def test_tls_against_local_cert(tmp_path: Path):
    if shutil.which("openssl") is None:
        pytest.skip("openssl is not installed")
    cert = tmp_path / "cert.pem"
    key = tmp_path / "key.pem"
    subprocess.run(
        [
            "openssl", "req", "-x509", "-newkey", "rsa:2048",
            "-keyout", str(key), "-out", str(cert),
            "-days", "40", "-nodes",
            "-subj", "/CN=localhost",
            "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
        ],
        check=True,
        capture_output=True,
    )

    def serve():
        import socket
        import ssl
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        raw = socket.socket()
        raw.bind(("127.0.0.1", 0))
        raw.listen(1)
        port_holder.append(raw.getsockname()[1])
        ready.set()
        wrapped = ctx.wrap_socket(raw, server_side=True)
        try:
            conn, _addr = wrapped.accept()
            conn.recv(64)
            conn.close()
        except Exception:
            pass
        finally:
            wrapped.close()

    port_holder = []
    ready = threading.Event()
    threading.Thread(target=serve, daemon=True).start()
    assert ready.wait(2)
    state, reason = run_check(
        {
            "type": "tls",
            "host": "127.0.0.1",
            "port": port_holder[0],
            "warn_days": 7,
            "ca_file": str(cert),
            "timeout_seconds": 5,
        }
    )
    assert state == "pass"
    assert "expires in" in reason


def test_api_pending_before_run(tmp_path: Path):
    cfg = {
        "listen": "127.0.0.1:8080",
        "interval_seconds": 60,
        "ntfy": {"enabled": False, "url": "", "topic": "", "token": ""},
        "checks": [
            {"id": "backups", "name": "Backup folder", "type": "backup_freshness", "path": str(tmp_path / "nope"), "max_age_hours": 26}
        ],
    }
    db = str(tmp_path / "board.db")
    app = create_app(cfg, db, schedule=False)
    with TestClient(app) as client:
        listed = client.get("/api/checks")
        assert listed.status_code == 200
        body = listed.json()
        assert body[0]["state"] == "pending"
        assert body[0]["repeat_count"] == 0
        assert client.get("/health").json()["ok"] is True
        page = client.get("/")
        assert "Purpose Board" in page.text
        assert "Is it doing its job?" in page.text


def test_example_config_loads():
    cfg = load_config(Path(__file__).resolve().parents[1] / "config.example.yaml")
    assert cfg["ntfy"]["enabled"] is False
    assert cfg["ntfy"]["token"] == ""
    ids = [item["id"] for item in cfg["checks"]]
    assert "backups" in ids
    ensure_pending(":memory:", [])


def test_removed_checks_disappear_and_keep_history(tmp_path):
    db = str(tmp_path / "board.db")
    removed = {"id": "retired", "name": "Retired service", "type": "command", "command": ["false"]}
    active = {"id": "active", "type": "command", "command": ["true"]}
    run_one(db, removed)
    for checks in ([active], [], [removed]):
        with TestClient(create_app({"checks": checks}, db, schedule=False)) as client:
            rows = client.get("/api/checks").json()
            assert [row["id"] for row in rows] == [check["id"] for check in checks]
            assert ("Retired service" in client.get("/").text) == (removed in checks)
            if removed in checks:
                assert rows[0]["repeat_count"] == 1
                assert rows[0]["state"] == "fail"
            else:
                assert client.post("/api/run/retired").status_code == 404
