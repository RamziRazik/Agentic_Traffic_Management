"""SQLite storage: simulation runs, incidents and the agent message log (Plan v4, Section 3)."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at           TEXT NOT NULL,
    scenario             TEXT NOT NULL,
    mode                 TEXT NOT NULL CHECK (mode IN ('fixed', 'adaptive')),
    seed                 INTEGER NOT NULL,
    ticks                INTEGER NOT NULL DEFAULT 0,
    average_wait         REAL,
    max_queue            INTEGER,
    throughput           INTEGER,
    blocked_by_spillback INTEGER
);

CREATE TABLE IF NOT EXISTS incidents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        INTEGER REFERENCES runs(id),
    created_at    TEXT NOT NULL,
    raw_text      TEXT,
    intersection  TEXT NOT NULL CHECK (intersection IN ('A', 'B')),
    approach      TEXT NOT NULL CHECK (approach IN ('N', 'S', 'E', 'W')),
    lanes_blocked INTEGER NOT NULL DEFAULT 1,
    severity      TEXT NOT NULL,
    source        TEXT NOT NULL CHECK (source IN ('gemini', 'fallback', 'scenario', 'manual')),
    active        INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS agent_messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          INTEGER REFERENCES runs(id),
    created_at      TEXT NOT NULL,
    tick            INTEGER,
    sender          TEXT NOT NULL,
    receiver        TEXT NOT NULL,
    performative    TEXT NOT NULL,
    conversation_id TEXT,
    content         TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path | str = config.DB_PATH) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # WAL + NORMAL sync: far fewer disk flushes per commit (each full flush took ~0.5 s on this disk)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(SCHEMA)
    return conn


def create_run(conn: sqlite3.Connection, scenario: str, mode: str, seed: int) -> int:
    cur = conn.execute(
        "INSERT INTO runs (created_at, scenario, mode, seed) VALUES (?, ?, ?, ?)",
        (_now(), scenario, mode, seed),
    )
    conn.commit()
    return cur.lastrowid


def save_run_summary(conn: sqlite3.Connection, run_id: int, summary: dict) -> None:
    conn.execute(
        """UPDATE runs SET ticks = ?, average_wait = ?, max_queue = ?, throughput = ?,
           blocked_by_spillback = ? WHERE id = ?""",
        (summary["ticks"], summary["average_wait"], summary["max_queue"],
         summary["throughput"], summary["blocked_by_spillback"], run_id),
    )
    conn.commit()


def add_incident(conn: sqlite3.Connection, run_id: int, intersection: str, approach: str,
                 lanes_blocked: int, severity: str, source: str, raw_text: str | None = None) -> int:
    cur = conn.execute(
        """INSERT INTO incidents (run_id, created_at, raw_text, intersection, approach, lanes_blocked,
           severity, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (run_id, _now(), raw_text, intersection, approach, lanes_blocked, severity, source),
    )
    conn.commit()
    return cur.lastrowid


def active_incidents(conn: sqlite3.Connection, run_id: int) -> list[dict]:
    rows = conn.execute("SELECT * FROM incidents WHERE run_id = ? AND active = 1 ORDER BY id", (run_id,))
    return [dict(r) for r in rows.fetchall()]


def get_incident(conn: sqlite3.Connection, incident_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
    return dict(row) if row else None


def clear_incident(conn: sqlite3.Connection, incident_id: int) -> None:
    conn.execute("UPDATE incidents SET active = 0 WHERE id = ?", (incident_id,))
    conn.commit()


def log_message(conn: sqlite3.Connection, run_id: int | None, tick: int | None, sender: str,
                receiver: str, performative: str, conversation_id: str | None, content: dict,
                commit: bool = True) -> int:
    cur = conn.execute(
        """INSERT INTO agent_messages (run_id, created_at, tick, sender, receiver, performative,
           conversation_id, content) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (run_id, _now(), tick, sender, receiver, performative, conversation_id, json.dumps(content)),
    )
    if commit:
        conn.commit()
    return cur.lastrowid
