"""
run_app.py - Single entry point for the PyInstaller bundle.

Packaged workflow:
  1. Detect runtime directory.
  2. Configure file logging for windowed/hidden execution.
  3. Create runtime DB from the bundled template when missing.
  4. Start Django and open the local web UI.

Initial data import is intentionally exposed in the web UI instead of the
console, because the packaged executable runs without a cmd window.
"""

import logging
import os
import sqlite3
import sys
import threading
import time
import webbrowser


LOG_STREAM = None
EXPECTED_DB_TABLES = ("CoA_extract_rawmaterial", "django_session", "django_migrations")


def get_base_dir():
    """Return the directory that contains MaterialOCR.exe in packaged mode."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def configure_runtime_logging():
    """Write runtime output to a file so the .exe can run without cmd UI."""
    global LOG_STREAM

    base_dir = get_base_dir()
    log_dir = os.path.join(base_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, "MaterialOCR.log")

    logging.basicConfig(
        filename=log_path,
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        encoding="utf-8",
    )

    if getattr(sys, "frozen", False):
        LOG_STREAM = open(log_path, "a", encoding="utf-8", buffering=1)
        sys.stdout = LOG_STREAM
        sys.stderr = LOG_STREAM

    logging.info("MaterialOCR runtime started. base_dir=%s", base_dir)
    return log_path


def setup_environment():
    """Set up Django environment variables."""
    base_dir = get_base_dir()

    if base_dir not in sys.path:
        sys.path.insert(0, base_dir)

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "processing_app.settings")
    os.environ["APP_BASE_DIR"] = base_dir


def runtime_database_is_valid(db_path):
    if not os.path.exists(db_path) or os.path.getsize(db_path) == 0:
        return False

    try:
        with sqlite3.connect(db_path) as connection:
            rows = connection.execute(
                "select name from sqlite_master where type = 'table'"
            ).fetchall()
    except sqlite3.DatabaseError as exc:
        logging.warning("Runtime database cannot be opened: %s", exc)
        return False

    table_names = {row[0] for row in rows}
    missing_tables = [table for table in EXPECTED_DB_TABLES if table not in table_names]
    if missing_tables:
        logging.warning("Runtime database is missing tables: %s", ", ".join(missing_tables))
        return False

    return True


def backup_invalid_database(db_path):
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    backup_path = f"{db_path}.invalid_{timestamp}"
    os.replace(db_path, backup_path)
    logging.warning("Backed up invalid runtime database to: %s", backup_path)


def write_embedded_database_template(db_path):
    try:
        from CoA_extract.services.db_template_blob import get_db_template_bytes
    except Exception as exc:
        logging.exception("Cannot load embedded database template: %s", exc)
        sys.exit(1)

    with open(db_path, "wb") as db_file:
        db_file.write(get_db_template_bytes())

    logging.info("Created local database from embedded template: %s", db_path)


def ensure_runtime_database():
    """Create or repair the runtime DB from an embedded clean template."""
    db_path = os.path.join(get_base_dir(), "db.sqlite3")

    if runtime_database_is_valid(db_path):
        logging.info("Database is ready: %s", db_path)
        return

    if os.path.exists(db_path):
        backup_invalid_database(db_path)

    write_embedded_database_template(db_path)


def open_browser_delayed(url, delay=1.5):
    """Open browser after a short delay so the server can start."""
    def _open():
        time.sleep(delay)
        logging.info("Opening browser: %s", url)
        webbrowser.open(url)

    thread = threading.Thread(target=_open, daemon=True)
    thread.start()


def run_server():
    """Run Django development server for the local desktop app."""
    from django.core.management import execute_from_command_line

    host = "127.0.0.1"
    port = "8000"
    url = f"http://{host}:{port}"

    logging.info("Starting local web server: %s", url)
    open_browser_delayed(url)

    sys.argv = ["manage.py", "runserver", f"{host}:{port}", "--noreload"]
    execute_from_command_line(sys.argv)


def main():
    try:
        configure_runtime_logging()
        setup_environment()
        ensure_runtime_database()

        import django

        django.setup()
        run_server()

    except KeyboardInterrupt:
        logging.info("Server stopped by user.")
        sys.exit(0)
    except Exception as exc:
        logging.exception("Fatal runtime error: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
