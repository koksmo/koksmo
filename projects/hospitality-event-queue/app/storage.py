"""SQLite receipt store. Unique event IDs make redelivery idempotent."""
import os
import sqlite3
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from app.domain import validate_event

DB_PATH = os.getenv('DB_PATH', '/data/events.db')

@contextmanager
def connect(path=DB_PATH):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()

def init(path=DB_PATH):
    with connect(path) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('''CREATE TABLE IF NOT EXISTS receipts (
            event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, reference TEXT NOT NULL,
            source TEXT NOT NULL, received_at TEXT NOT NULL, processed_at TEXT NOT NULL
        )''')

def record(event, path=DB_PATH):
    event = validate_event(event)
    with connect(path) as db:
        cur = db.execute('INSERT INTO receipts VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(event_id) DO NOTHING',
            (event['event_id'], event['event_type'], event['reference'], event['source'], event['received_at'], datetime.now(timezone.utc).isoformat()))
        return cur.rowcount == 1

def get(event_id, path=DB_PATH):
    with connect(path) as db:
        row = db.execute('SELECT * FROM receipts WHERE event_id = ?', (event_id,)).fetchone()
        return dict(row) if row else None

def recent(path=DB_PATH, limit=30):
    with connect(path) as db:
        return [dict(row) for row in db.execute('SELECT * FROM receipts ORDER BY processed_at DESC LIMIT ?', (limit,))]
