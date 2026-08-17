import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "monitor.db"


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            calls INTEGER NOT NULL,
            channels INTEGER NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def insert_snapshot(timestamp, calls, channels):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO snapshots (timestamp, date, time, calls, channels) VALUES (?, ?, ?, ?, ?)",
        (
            timestamp.isoformat(timespec="seconds"),
            timestamp.strftime("%Y-%m-%d"),
            timestamp.strftime("%H:%M:%S"),
            calls,
            channels,
        ),
    )
    conn.commit()
    conn.close()


def get_latest_snapshot():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT timestamp, date, time, calls, channels FROM snapshots ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_snapshots_since(cutoff_timestamp):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT timestamp, date, time, calls, channels FROM snapshots
        WHERE timestamp >= ?
        ORDER BY timestamp ASC
        """,
        (cutoff_timestamp,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_snapshots(start_date, end_date):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """
        SELECT timestamp, date, time, calls, channels FROM snapshots
        WHERE date BETWEEN ? AND ?
        ORDER BY timestamp ASC
        """,
        (start_date, end_date),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]
