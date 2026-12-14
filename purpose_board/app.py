"""HTTP app. The scheduler is a daemon thread, off in tests."""

from __future__ import annotations

import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

from purpose_board.service import rows_as_dicts, run_many, run_one
from purpose_board.page import render_page
from purpose_board.store import ensure_pending, fetch_all


def create_app(cfg: dict, db_path: str, schedule: bool = True) -> FastAPI:
    checks = cfg.get("checks") or []
    configured = {spec["id"]: spec for spec in checks}
    ensure_pending(db_path, checks)
    stop = threading.Event()

    def loop() -> None:
        while not stop.is_set():
            try:
                run_many(db_path, checks, cfg.get("ntfy"))
            except Exception:
                pass
            stop.wait(timeout=max(5, int(cfg.get("interval_seconds") or 60)))

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        worker = None
        if schedule:
            worker = threading.Thread(target=loop, name="purpose-board", daemon=True)
            worker.start()
        yield
        stop.set()
        if worker is not None:
            worker.join(timeout=1)

    app = FastAPI(title="Purpose Board", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.cfg = cfg
    app.state.db_path = db_path
    app.state.schedule = schedule

    def current_rows() -> list[dict]:
        return rows_as_dicts(row for row in fetch_all(db_path) if row["id"] in configured)

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.get("/api/checks")
    def api_checks():
        return current_rows()

    @app.post("/api/run")
    def api_run():
        return run_many(db_path, checks, cfg.get("ntfy"))

    @app.post("/api/run/{check_id}")
    def api_run_one(check_id: str):
        spec = configured.get(check_id)
        if spec is None:
            return JSONResponse({"error": "No such check."}, status_code=404)
        return run_one(db_path, spec, cfg.get("ntfy"))

    @app.get("/", response_class=HTMLResponse)
    def home() -> str:
        return render_page(current_rows())

    return app
