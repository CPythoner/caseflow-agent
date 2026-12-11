from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from caseflow_agent.app import create_app


TICKET = {"title": "Access request", "description": "Request access to the demo wiki."}
HEADERS = {"Idempotency-Key": "demo-001"}


def test_create_and_read_ticket(tmp_path: Path) -> None:
    database = tmp_path / "tickets.sqlite3"
    with TestClient(create_app(database)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        created = client.post("/tickets", json=TICKET, headers=HEADERS)
        assert created.status_code == 201
        ticket = created.json()
        assert ticket["status"] == "open"
        assert ticket["title"] == TICKET["title"]

    with TestClient(create_app(database)) as client:
        assert client.get(f"/tickets/{ticket['id']}").json() == ticket


def test_replay_and_conflict(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path / "tickets.sqlite3")) as client:
        created = client.post("/tickets", json=TICKET, headers=HEADERS)
        replay = client.post("/tickets", json=TICKET, headers=HEADERS)
        conflict = client.post("/tickets", json={**TICKET, "title": "Different"}, headers=HEADERS)

    assert replay.status_code == 200
    assert replay.json() == created.json()
    assert conflict.status_code == 409


def test_concurrent_replays_create_one_ticket(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path / "tickets.sqlite3")) as client:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(client.post, "/tickets", json=TICKET, headers=HEADERS)
            second = executor.submit(client.post, "/tickets", json=TICKET, headers=HEADERS)
            responses = [first.result(), second.result()]
        assert sorted(response.status_code for response in responses) == [200, 201]
        assert responses[0].json() == responses[1].json()
        assert client.get(f"/tickets/{responses[0].json()['id'] + 1}").status_code == 404


def test_invalid_input_and_missing_ticket(tmp_path: Path) -> None:
    with TestClient(create_app(tmp_path / "tickets.sqlite3")) as client:
        assert client.post("/tickets", json=TICKET).status_code == 422
        empty_title = client.post("/tickets", json={**TICKET, "title": " "}, headers=HEADERS)
        assert empty_title.status_code == 422
        assert client.get("/tickets/999").status_code == 404
