from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path


class AttemptStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS remediation_attempts (
                    incident_id TEXT NOT NULL,
                    action_id TEXT NOT NULL,
                    attempts INTEGER NOT NULL CHECK (attempts >= 0),
                    PRIMARY KEY (incident_id, action_id)
                )"""
            )

    def get_attempts(self, incident_id: str, action_id: str) -> int:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", incident_id):
            raise ValueError("Invalid incident identifier")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,127}", action_id):
            raise ValueError("Invalid action identifier")

        with closing(sqlite3.connect(self.path)) as connection:
            row = connection.execute(
                """SELECT attempts FROM remediation_attempts
                   WHERE incident_id = ? AND action_id = ?""",
                (incident_id, action_id),
            ).fetchone()
        return row[0] if row else 0

    def reserve(self, incident_id: str, action_id: str, limit: int) -> int | None:
        if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", incident_id):
            raise ValueError("Invalid incident identifier")
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,127}", action_id):
            raise ValueError("Invalid action identifier")
        if type(limit) is not int or limit < 1:
            raise ValueError("Attempt limit must be a positive integer")

        with closing(sqlite3.connect(self.path)) as connection, connection:
            row = connection.execute(
                """INSERT INTO remediation_attempts (incident_id, action_id, attempts)
                   VALUES (?, ?, 1)
                   ON CONFLICT (incident_id, action_id) DO UPDATE
                   SET attempts = attempts + 1
                   WHERE attempts < ?
                   RETURNING attempts""",
                (incident_id, action_id, limit),
            ).fetchone()
        return row[0] if row else None