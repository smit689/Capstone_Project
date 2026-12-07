from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from self_healing_cicd.policy import PolicyDecision


class AuditLog:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS policy_decisions (
                    id INTEGER PRIMARY KEY,
                    recorded_at TEXT NOT NULL,
                    incident_id TEXT NOT NULL,
                    action_id TEXT NOT NULL,
                    allowed INTEGER NOT NULL,
                    reason TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS execution_events (
                    id INTEGER PRIMARY KEY,
                    recorded_at TEXT NOT NULL,
                    incident_id TEXT NOT NULL,
                    action_id TEXT NOT NULL,
                    event TEXT NOT NULL CHECK (
                        event IN ('started', 'succeeded', 'failed', 'validation_failed')
                    )
                )"""
            )

    def record_decision(
        self, incident_id: str, action_id: str, decision: PolicyDecision
    ) -> None:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", incident_id):
            raise ValueError("Invalid incident identifier")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,127}", action_id):
            raise ValueError("Invalid action identifier")
        if not re.fullmatch(r"[a-z][a-z0-9_:]{0,255}", decision.reason):
            raise ValueError("Invalid policy reason")

        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                """INSERT INTO policy_decisions
                   (recorded_at, incident_id, action_id, allowed, reason)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    datetime.now(UTC).isoformat(),
                    incident_id,
                    action_id,
                    int(decision.allowed),
                    decision.reason,
                ),
            )

    def record_execution_event(self, incident_id: str, action_id: str, event: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", incident_id):
            raise ValueError("Invalid incident identifier")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,127}", action_id):
            raise ValueError("Invalid action identifier")
        if event not in {"started", "succeeded", "failed", "validation_failed"}:
            raise ValueError("Invalid execution event")

        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                """INSERT INTO execution_events
                   (recorded_at, incident_id, action_id, event)
                   VALUES (?, ?, ?, ?)""",
                (datetime.now(UTC).isoformat(), incident_id, action_id, event),
            )

    def execution_summary(self) -> tuple[int, int, int, int]:
        with closing(sqlite3.connect(self.path)) as connection:
            row = connection.execute(
                """SELECT COUNT(*),
                          COALESCE(SUM(event = 'started'), 0),
                          COALESCE(SUM(event = 'succeeded'), 0),
                          COALESCE(SUM(event IN ('failed', 'validation_failed')), 0)
                   FROM execution_events"""
            ).fetchone()
        return row[0], row[1], row[2], row[3]

    def decision_summary(self) -> tuple[int, int, int, list[tuple[str, int]]]:
        with closing(sqlite3.connect(self.path)) as connection:
            row = connection.execute(
                """SELECT COUNT(*), COALESCE(SUM(allowed), 0),
                          COUNT(*) - COALESCE(SUM(allowed), 0)
                   FROM policy_decisions"""
            ).fetchone()
            reasons = connection.execute(
                """SELECT reason, COUNT(*) FROM policy_decisions
                   WHERE allowed = 0 GROUP BY reason ORDER BY reason"""
            ).fetchall()
        return row[0], row[1], row[2], [(reason, count) for reason, count in reasons]