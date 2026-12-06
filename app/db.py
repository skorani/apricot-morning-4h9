"""Open the SQLite database and create the tables."""
import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_connection(db_path: str, read_only: bool = False) -> sqlite3.Connection:
    """Open a connection with foreign keys on and rows readable by column name."""
    # check_same_thread=False: FastAPI may open and use a connection in different worker threads.
    # This is safe here because every request gets its own connection.
    if read_only:
        uri = Path(db_path).resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    else:
        conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create the tables if they do not exist."""
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))