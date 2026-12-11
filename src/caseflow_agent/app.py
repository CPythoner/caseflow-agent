from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import environ
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Response, status

from caseflow_agent.tickets import IdempotencyConflict, Ticket, TicketDraft, TicketStore


def create_app(database_path: Path) -> FastAPI:
    store = TicketStore(database_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        store.initialize()
        yield

    app = FastAPI(title="Caseflow Agent", version="0.1.0", lifespan=lifespan)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        "/tickets",
        status_code=status.HTTP_201_CREATED,
        responses={
            200: {"model": Ticket, "description": "Previously created ticket"},
            409: {"description": "Idempotency key already used with a different payload"},
        },
    )
    def create_ticket(
        draft: TicketDraft,
        response: Response,
        idempotency_key: Annotated[
            str, Header(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9._:-]+$")
        ],
    ) -> Ticket:
        try:
            ticket, created = store.create(idempotency_key, draft)
        except IdempotencyConflict as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key already used with a different payload.",
            ) from error
        if not created:
            response.status_code = status.HTTP_200_OK
        return ticket

    @app.get("/tickets/{ticket_id}")
    def get_ticket(ticket_id: int) -> Ticket:
        ticket = store.get(ticket_id)
        if ticket is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")
        return ticket

    return app


app = create_app(Path(environ.get("CASEFLOW_DB_PATH", "data/caseflow.sqlite3")))
