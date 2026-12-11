import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints


class TicketDraft(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]


class Ticket(TicketDraft):
    id: int
    status: Literal["open"]
    created_at: datetime


class IdempotencyConflict(Exception):
    """The submitted key already belongs to a different request."""


class TicketStore:
    def __init__(self, database_path: Path):
        self.database_path = database_path

    def initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    id INTEGER PRIMARY KEY,
                    request_key TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    def create(self, request_key: str, draft: TicketDraft) -> tuple[Ticket, bool]:
        with closing(sqlite3.connect(self.database_path)) as connection, connection:
            connection.row_factory = sqlite3.Row
            cursor = connection.execute(
                """
                INSERT INTO tickets (request_key, title, description, status, created_at)
                VALUES (?, ?, ?, 'open', ?)
                ON CONFLICT(request_key) DO NOTHING
                """,
                (
                    request_key,
                    draft.title,
                    draft.description,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            created = cursor.rowcount == 1
            row = connection.execute(
                """
                SELECT id, title, description, status, created_at
                FROM tickets WHERE request_key = ?
                """,
                (request_key,),
            ).fetchone()
            if row["title"] != draft.title or row["description"] != draft.description:
                raise IdempotencyConflict
            return Ticket.model_validate(dict(row)), created

    def get(self, ticket_id: int) -> Ticket | None:
        with closing(sqlite3.connect(self.database_path)) as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                """
                SELECT id, title, description, status, created_at
                FROM tickets WHERE id = ?
                """,
                (ticket_id,),
            ).fetchone()
        return Ticket.model_validate(dict(row)) if row else None
