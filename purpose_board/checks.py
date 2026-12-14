"""One run of each check. Returns pass or fail, plus a plain sentence."""

from __future__ import annotations

import shutil
import socket
import ssl
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path


def run_check(spec: dict) -> tuple[str, str]:
    kind = spec.get("type")
    try:
        if kind == "backup_freshness":
            return backup_freshness(spec)
        if kind == "restic":
            return restic(spec)
        if kind == "disk":
            return disk(spec)
        if kind == "systemd":
            return systemd(spec)
        if kind == "http":
            return http_check(spec)
        if kind == "ping":
            return ping(spec)
        if kind == "tls":
            return tls(spec)
        if kind == "command":
            return command(spec)
    except Exception:
        return "fail", "The check could not finish."
    return "fail", "This check type is not known."


def backup_freshness(spec: dict) -> tuple[str, str]:
    folder = Path(spec.get("path") or "")
    max_hours = float(spec.get("max_age_hours") or 24)
    if not folder.is_dir():
        return "fail", "Backup folder is missing."
    files = [p for p in folder.rglob("*") if p.is_file()]
    if not files:
        return "fail", "Backup folder is empty."
    newest = max(files, key=lambda p: p.stat().st_mtime)
    age_hours = (time.time() - newest.stat().st_mtime) / 3600
    sentence = f"Newest backup is {age_hours:.1f} hours old."
    if age_hours > max_hours:
        return "fail", sentence
    return "pass", sentence


def restic(spec: dict) -> tuple[str, str]:
    repo = spec.get("repo") or ""
    if not repo:
        return "fail", "No restic repository is set."
    if shutil.which("restic") is None:
        return "fail", "restic is not installed."
    argv = ["restic", "-r", str(repo), "snapshots", "--json", "--latest", "1"]
    env = None
    password_file = spec.get("password_file") or ""
    if password_file:
        import os
        env = os.environ.copy()
        env["RESTIC_PASSWORD_FILE"] = str(password_file)
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=60, env=env)
    except FileNotFoundError:
        return "fail", "restic is not installed."
    if proc.returncode != 0:
        return "fail", "Could not read restic snapshots."
    import json
    try:
        snaps = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError:
        return "fail", "Restic did not return a snapshot list."
    if not snaps:
        return "fail", "Restic repository has no snapshots."
    newest = snaps[-1].get("time") or ""
    try:
        when = datetime.fromisoformat(newest.replace("Z", "+00:00"))
    except ValueError:
        return "fail", "Restic snapshot time could not be read."
    age_hours = (datetime.now(timezone.utc) - when).total_seconds() / 3600
    max_hours = float(spec.get("max_age_hours") or 24)
    sentence = f"Newest snapshot is {age_hours:.1f} hours old."
    if age_hours > max_hours:
        return "fail", sentence
    return "pass", sentence


def disk(spec: dict) -> tuple[str, str]:
    mount = spec.get("mount") or "/"
    fail_at = float(spec.get("fail_percent") or 90)
    try:
        usage = shutil.disk_usage(mount)
    except OSError:
        return "fail", "That disk is not mounted."
    pct = 100.0 * usage.used / usage.total if usage.total else 100.0
    free_gb = usage.free / (1024 ** 3)
    sentence = f"{pct:.0f}% used, {free_gb:.1f} GB free."
    if pct >= fail_at:
        return "fail", sentence
    return "pass", sentence


def systemd(spec: dict) -> tuple[str, str]:
    if spec.get("ssh_host"):
        host = str(spec["ssh_host"])
        user = str(spec.get("ssh_user") or "admin")
        port = str(spec.get("ssh_port") or 22)
        argv = [
            "ssh",
            "-p",
            port,
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=yes",
        ]
        key = spec.get("ssh_key") or ""
        if key:
            argv.extend(["-i", str(key)])
        argv.extend([f"{user}@{host}", "systemctl", "--failed", "--no-legend"])
        missing = "ssh is not available on this machine."
    else:
        argv = ["systemctl", "--failed", "--no-legend"]
        missing = "systemctl is not available on this machine."
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    except FileNotFoundError:
        return "fail", missing
    lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if proc.returncode != 0 and not lines:
        return "fail", "Could not read failed units."
    if not lines:
        return "pass", "No failed units."
    names = ", ".join(ln.split()[0] for ln in lines[:8])
    extra = "" if len(lines) <= 8 else f" and {len(lines) - 8} more"
    return "fail", f"Failed units: {names}{extra}."


def http_check(spec: dict) -> tuple[str, str]:
    url = str(spec.get("url") or "")
    if not (url.startswith("http://") or url.startswith("https://")):
        return "fail", "Only http and https addresses are checked."
    timeout = float(spec.get("timeout_seconds") or 5)
    expect = int(spec.get("expect_status") or 200)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            status = int(resp.status)
            body = resp.read(20000).decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
        body = exc.read(20000).decode("utf-8", "replace")
    except Exception:
        return "fail", "Could not reach the address."
    if status != expect:
        return "fail", f"Status {status}, expected {expect}."
    text = spec.get("expect_text") or ""
    if text and text not in body:
        return "fail", "The page did not contain the expected text."
    return "pass", f"Status {status}."


def ping(spec: dict) -> tuple[str, str]:
    host = str(spec.get("host") or "").strip()
    if not host or any(ch.isspace() for ch in host) or host.startswith("-"):
        return "fail", "Ping needs a host name or address."
    try:
        proc = subprocess.run(
            ["ping", "-c", "1", "-W", "2", host],
            capture_output=True,
            text=True,
            timeout=8,
        )
    except FileNotFoundError:
        return "fail", "ping is not available on this machine."
    if proc.returncode == 0:
        return "pass", "It answers."
    return "fail", "No answer."


def judge_cert(not_after: str, warn_days: int, now: datetime | None = None) -> tuple[str, str]:
    end = parsedate_to_datetime(not_after)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    days = int((end - current).total_seconds() // 86400)
    if days < 0:
        return "fail", f"Certificate expired {abs(days)} days ago."
    if days < warn_days:
        return "fail", f"Certificate expires in {days} days."
    return "pass", f"Certificate expires in {days} days."


def tls(spec: dict) -> tuple[str, str]:
    host = str(spec.get("host") or "").strip()
    port = int(spec.get("port") or 443)
    warn = int(spec.get("warn_days") or 14)
    timeout = float(spec.get("timeout_seconds") or 10)
    if not host:
        return "fail", "TLS check needs a host."
    ctx = ssl.create_default_context()
    ca_file = spec.get("ca_file") or ""
    if ca_file:
        ctx.load_verify_locations(cafile=str(ca_file))
    try:
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with ctx.wrap_socket(raw, server_hostname=host) as secure:
                cert = secure.getpeercert()
    except ssl.SSLCertVerificationError:
        return "fail", "Certificate is not trusted."
    except Exception:
        return "fail", "Could not read the certificate."
    not_after = (cert or {}).get("notAfter")
    if not not_after:
        return "fail", "Could not read the certificate."
    return judge_cert(not_after, warn)


def command(spec: dict) -> tuple[str, str]:
    argv = spec.get("command")
    if not isinstance(argv, list) or not argv or not all(isinstance(p, str) for p in argv):
        return "fail", "Command must be a list of words."
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        return "fail", "Command was not found."
    except subprocess.TimeoutExpired:
        return "fail", "Command timed out."
    if proc.returncode == 0:
        return "pass", "Exit code 0."
    return "fail", f"Exit code {proc.returncode}."
