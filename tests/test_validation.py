from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from .helpers import register


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as api:
        _, headers = register(api, settings, admin=True)
        api.headers.update(headers)
        yield api


def check(response, status, code):
    assert response.status_code == status
    issue = response.json()["error"]
    assert issue["code"] == code
    assert issue["requestId"] == response.headers["X-Request-ID"]
    assert issue["timestamp"].endswith("Z")
    return issue["details"]


def test_multiple_errors(client):
    res = client.post("/api/v1/books", json={"title": "", "isbn": "bad", "publicationYear": 1100})
    details = check(res, 400, "VALIDATION_ERROR")
    assert {"isbn", "title", "publicationYear"} <= {x["field"] for x in details}


def test_missing(client):
    check(client.get("/api/v1/books/" + str(uuid4())), 404, "NOT_FOUND")
    check(client.get("/api/v1/unknown"), 404, "NOT_FOUND")


def test_internal(client, monkeypatch, caplog):
    def fail(*args):
        raise RuntimeError("internal detail for log only")

    monkeypatch.setattr(client.app.state.service, "search", fail)
    res = client.get("/api/v1/books")
    check(res, 500, "INTERNAL_ERROR")
    assert "internal detail" not in res.text
    assert res.headers["X-Request-ID"] in caplog.text and "internal detail" in caplog.text


def test_malformed(client):
    url = "/api/v1/books"
    check(client.post(url, json={"role": "admin"}), 400, "MALFORMED_JSON")
    check(client.post(url, content='{"title":', headers={"Content-Type": "application/json"}),
          400, "MALFORMED_JSON")


def test_parameters(client):
    check(client.get("/api/v1/books/abc"), 400, "VALIDATION_ERROR")
    details = check(client.get("/api/v1/books?limit=1000&offset=-1"), 400, "VALIDATION_ERROR")
    assert {d["field"] for d in details} == {"limit", "offset"}


def test_cross_field(client):
    data = {"isbn": "9780000000000", "title": "Test", "inventoryCode": "9780000000000",
            "authorIds": [str(uuid4())], "genreIds": [str(uuid4())]}
    check(client.post("/api/v1/books", json=data), 400, "VALIDATION_ERROR")
