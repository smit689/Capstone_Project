from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path


class IncidentStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL CHECK (status IN ('in_progress', 'resolved', 'escalated'))
                )"""
            )

    @staticmethod
    def _validate_id(incident_id: str) -> None:
        if not isinstance(incident_id, str) or not re.fullmatch(
            r"[A-Za-z0-9._:-]{1,128}", incident_id
        ):
            raise ValueError("Invalid incident identifier")

    def claim(self, incident_id: str) -> bool:
        self._validate_id(incident_id)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            cursor = connection.execute(
                """INSERT INTO incidents (incident_id, status) VALUES (?, 'in_progress')
                   ON CONFLICT (incident_id) DO NOTHING""",
                (incident_id,),
            )
            return cursor.rowcount == 1

    def finish(self, incident_id: str, status: str) -> None:
        self._validate_id(incident_id)
        if status not in ("resolved", "escalated"):
            raise ValueError("Final status must be resolved or escalated")
        with closing(sqlite3.connect(self.path)) as connection, connection:
            cursor = connection.execute(
                "UPDATE incidents SET status = ? WHERE incident_id = ? AND status = 'in_progress'",
                (status, incident_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Incident is not in progress")

    def release(self, incident_id: str) -> None:
        """Release a claim if processing failed before it could be recorded."""
        self._validate_id(incident_id)
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "DELETE FROM incidents WHERE incident_id = ? AND status = 'in_progress'",
                (incident_id,),
            )

    def get_status(self, incident_id: str) -> str | None:
        self._validate_id(incident_id)
        with closing(sqlite3.connect(self.path)) as connection:
            row = connection.execute(
                "SELECT status FROM incidents WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        return row[0] if row else None

    def status_summary(self) -> tuple[int, int, int]:
        with closing(sqlite3.connect(self.path)) as connection:
            row = connection.execute(
                """SELECT COALESCE(SUM(status = 'in_progress'), 0),
                          COALESCE(SUM(status = 'resolved'), 0),
                          COALESCE(SUM(status = 'escalated'), 0)
                   FROM incidents"""
            ).fetchone()
        return row[0], row[1], row[2]