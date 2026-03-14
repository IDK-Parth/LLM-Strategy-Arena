"""
database.py - SQLite storage for simulation runs, turns, actions, and LLM usage.

All DB operations are intentionally synchronous and lightweight.
"""

import sqlite3
import json
import logging
import time
from typing import Optional

log = logging.getLogger("database")

DB_PATH = "arena.db"


# ─── Schema ───────────────────────────────────────────────────────────────────

SCHEMA = """
CREATE TABLE IF NOT EXISTS simulation_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    map_seed    INTEGER NOT NULL,
    max_turns   INTEGER NOT NULL,
    general_a   TEXT NOT NULL,
    model_a     TEXT NOT NULL,
    general_b   TEXT NOT NULL,
    model_b     TEXT NOT NULL,
    winner      TEXT,
    started_at  REAL NOT NULL,
    ended_at    REAL
);

CREATE TABLE IF NOT EXISTS turn_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id   INTEGER NOT NULL,
    turn_number     INTEGER NOT NULL,
    general_name    TEXT NOT NULL,
    reasoning       TEXT,
    army_snapshot   TEXT,   -- JSON
    logged_at       REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS actions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id   INTEGER NOT NULL,
    turn_number     INTEGER NOT NULL,
    general_name    TEXT NOT NULL,
    action_type     TEXT NOT NULL,  -- move | build | attack
    action_detail   TEXT NOT NULL,  -- JSON of the raw command
    result_text     TEXT,
    logged_at       REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS llm_usage (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    simulation_id   INTEGER NOT NULL,
    turn_number     INTEGER NOT NULL,
    general_name    TEXT NOT NULL,
    model           TEXT NOT NULL,
    call_duration_s REAL,
    success         INTEGER NOT NULL,  -- 1 = success, 0 = failed
    logged_at       REAL NOT NULL
);
"""


# ─── Public API ───────────────────────────────────────────────────────────────

def init_db(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Create tables if they don't exist; return an open connection."""
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)
    conn.commit()
    log.info("Database initialised at %s", db_path)
    return conn


def insert_simulation(conn: sqlite3.Connection, **kwargs) -> int:
    """Insert a new simulation run record and return its rowid."""
    cur = conn.execute(
        """INSERT INTO simulation_runs
           (map_seed, max_turns, general_a, model_a, general_b, model_b, started_at)
           VALUES (:map_seed, :max_turns, :general_a, :model_a, :general_b, :model_b, :started_at)""",
        {**kwargs, "started_at": time.time()},
    )
    conn.commit()
    return cur.lastrowid


def update_simulation_end(conn: sqlite3.Connection, sim_id: int, winner: Optional[str]) -> None:
    conn.execute(
        "UPDATE simulation_runs SET winner=?, ended_at=? WHERE id=?",
        (winner, time.time(), sim_id),
    )
    conn.commit()


def log_turn(
    conn: sqlite3.Connection,
    sim_id: int,
    turn: int,
    general_name: str,
    reasoning: str,
    army_snapshot: dict,
) -> None:
    conn.execute(
        """INSERT INTO turn_logs (simulation_id, turn_number, general_name, reasoning, army_snapshot, logged_at)
           VALUES (?,?,?,?,?,?)""",
        (sim_id, turn, general_name, reasoning, json.dumps(army_snapshot), time.time()),
    )
    conn.commit()


def log_action(
    conn: sqlite3.Connection,
    sim_id: int,
    turn: int,
    general_name: str,
    action_type: str,
    action_detail: dict,
    result_text: str,
) -> None:
    conn.execute(
        """INSERT INTO actions (simulation_id, turn_number, general_name, action_type, action_detail, result_text, logged_at)
           VALUES (?,?,?,?,?,?,?)""",
        (sim_id, turn, general_name, action_type, json.dumps(action_detail), result_text, time.time()),
    )
    conn.commit()


def log_llm_call(
    conn: sqlite3.Connection,
    sim_id: int,
    turn: int,
    general_name: str,
    model: str,
    duration: float,
    success: bool,
) -> None:
    conn.execute(
        """INSERT INTO llm_usage (simulation_id, turn_number, general_name, model, call_duration_s, success, logged_at)
           VALUES (?,?,?,?,?,?,?)""",
        (sim_id, turn, general_name, model, duration, int(success), time.time()),
    )
    conn.commit()
