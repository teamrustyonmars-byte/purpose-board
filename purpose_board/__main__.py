"""python -m purpose_board"""

from __future__ import annotations

import os
import sys

import uvicorn

from purpose_board.app import create_app
from purpose_board.config import load_config, split_listen


def main() -> None:
    path = os.environ.get("PURPOSE_BOARD_CONFIG", "config.yaml")
    if not os.path.isfile(path):
        print(f"Config file not found: {path}", file=sys.stderr)
        print("Copy config.example.yaml to config.yaml and edit it.", file=sys.stderr)
        raise SystemExit(1)
    cfg = load_config(path)
    db_path = os.environ.get("PURPOSE_BOARD_DB", "data/purpose-board.db")
    host, port = split_listen(cfg.get("listen") or "0.0.0.0:8080")
    app = create_app(cfg, db_path, schedule=True)
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
