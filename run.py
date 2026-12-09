"""Top-level entry point for Local Farmer Market and Information System."""

import argparse
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from config.db import init_db, load_env_file, resolve_db_path


def main():
    parser = argparse.ArgumentParser(description="Local Farmer Market and Information System")
    parser.add_argument("--init-db", action="store_true", help="Initialize SQLite database and seed initial data")
    parser.add_argument("--port", type=int, default=None, help="Port to run the Flask server on")
    args = parser.parse_args()

    load_env_file(BACKEND_DIR / ".env")
    load_env_file(ROOT_DIR / ".env")

    if args.init_db:
        db_path = resolve_db_path()
        init_db(str(db_path), seed=True)
        print(f"Database initialized successfully at: {db_path}")
        return

    app = create_app()
    port = args.port or int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")
    print("=" * 60)
    print("  Local Farmer Market and Information System")
    print(f"  Running on: http://127.0.0.1:{port}")
    print("=" * 60)
    app.run(host="127.0.0.1", port=port, debug=debug)


if __name__ == "__main__":
    main()
