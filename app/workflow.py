"""Persisted state machine for human-reviewed, simulated operations tasks."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

DEFAULT_DB = Path(__file__).resolve().parents[1] / "state" / "operations.sqlite3"

# The model recommends, but never chooses or invokes executable operations.
# Only these predefined, fictional task types may be created.
ACTION_BY_STATUS = {
    "delayed": "Review latest scan and tracing status",
    "damaged": "Refer documented damage for claims review",
    "unlocated": "Refer case for specialist tracing review",
    "located": "Review pickup or delivery coordination",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
    proposal_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    recommendation_json TEXT NOT NULL,
    planned_action TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending', 'approved', 'rejected', 'executed')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id TEXT NOT NULL REFERENCES proposals(proposal_id),
    event_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT NOT NULL,
    occurred_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS simulated_tasks (
    task_id TEXT PRIMARY KEY,
    proposal_id TEXT NOT NULL UNIQUE REFERENCES proposals(proposal_id),
    case_id TEXT NOT NULL,
    action TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class WorkflowError(Exception):
    def __init__(self, message: str, status_code: int):
        super().__init__(message)
        self.status_code = status_code


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProposalStore:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connection(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript(SCHEMA)
            with conn:
                yield conn
        finally:
            conn.close()

    @staticmethod
    def _event(conn, proposal_id, event_type, actor, note):
        conn.execute(
            "INSERT INTO audit_events (proposal_id, event_type, actor, note, occurred_at) "
            "VALUES (?, ?, ?, ?, ?)", (proposal_id, event_type, actor, note, now()),
        )

    @staticmethod
    def _lookup(conn, proposal_id):
        row = conn.execute("SELECT * FROM proposals WHERE proposal_id = ?", (proposal_id,)).fetchone()
        if row is None:
            raise WorkflowError("Proposal not found.", 404)
        return row

    @staticmethod
    def _view(conn, row):
        view = dict(row)
        view["recommendation"] = json.loads(view.pop("recommendation_json"))
        task = conn.execute("SELECT * FROM simulated_tasks WHERE proposal_id = ?", (row["proposal_id"],)).fetchone()
        view["simulated_task"] = dict(task) if task else None
        view["simulation_only"] = True
        return view

    def create(self, recommendation: dict, case_status: str) -> dict:
        proposal_id = str(uuid4())
        timestamp = now()
        action = ACTION_BY_STATUS[case_status]
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO proposals VALUES (?, ?, ?, ?, 'pending', ?, ?)",
                (proposal_id, recommendation["case_id"], json.dumps(recommendation), action, timestamp, timestamp),
            )
            self._event(conn, proposal_id, "proposal_created", "ai-agent", "Recommendation awaits operator review.")
            return self._view(conn, self._lookup(conn, proposal_id))

    def get(self, proposal_id: str) -> dict:
        with self.connection() as conn:
            return self._view(conn, self._lookup(conn, proposal_id))

    def list(self, status: str | None = None) -> list[dict]:
        with self.connection() as conn:
            if status:
                rows = conn.execute("SELECT * FROM proposals WHERE status = ? ORDER BY created_at DESC", (status,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM proposals ORDER BY created_at DESC").fetchall()
            return [self._view(conn, row) for row in rows]

    def decide(self, proposal_id: str, decision: str, actor: str, note: str) -> dict:
        status = {"approve": "approved", "reject": "rejected"}.get(decision)
        if status is None or not actor.strip():
            raise WorkflowError("A valid decision and reviewer are required.", 422)
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            proposal = self._lookup(conn, proposal_id)
            if proposal["status"] != "pending":
                raise WorkflowError("Only a pending proposal can be approved or rejected.", 409)
            conn.execute(
                "UPDATE proposals SET status = ?, updated_at = ? WHERE proposal_id = ?",
                (status, now(), proposal_id),
            )
            self._event(conn, proposal_id, status, actor.strip(), note)
            return self._view(conn, self._lookup(conn, proposal_id))

    def execute(self, proposal_id: str, actor: str) -> dict:
        if not actor.strip():
            raise WorkflowError("An operator is required.", 422)
        with self.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            proposal = self._lookup(conn, proposal_id)
            if proposal["status"] != "approved":
                raise WorkflowError("Only an approved proposal can be executed; no action was taken.", 409)
            conn.execute(
                "INSERT INTO simulated_tasks VALUES (?, ?, ?, ?, ?)",
                (str(uuid4()), proposal_id, proposal["case_id"], proposal["planned_action"], now()),
            )
            conn.execute("UPDATE proposals SET status = 'executed', updated_at = ? WHERE proposal_id = ?", (now(), proposal_id))
            self._event(conn, proposal_id, "simulation_executed", actor.strip(), "A simulated task was created locally. No external action occurred.")
            return self._view(conn, self._lookup(conn, proposal_id))

    def audit(self, proposal_id: str) -> list[dict]:
        with self.connection() as conn:
            self._lookup(conn, proposal_id)
            rows = conn.execute(
                "SELECT * FROM audit_events WHERE proposal_id = ? ORDER BY event_id", (proposal_id,),
            ).fetchall()
            return [dict(row) for row in rows]


def get_store() -> ProposalStore:
    return ProposalStore(Path(os.environ.get("AIRLINE_DB_PATH", str(DEFAULT_DB))))
