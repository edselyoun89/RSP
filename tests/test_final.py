"""Приёмка с PostgreSQL, включая возврат и начисление штрафа."""
import json
import logging
from pathlib import Path
from datetime import datetime, timezone, timedelta

import yaml
from openapi_spec_validator import validate

from app.spec import schema
from .helpers import PREFIX, register, sample


def test_catalog_end_to_end(api, settings):
    _, admin = register(api, settings, admin=True)
    data = sample(api, admin)
    for kind in ("author", "genre"):
        url = PREFIX + "/" + kind + "s/" + data[kind + "Ids"][0]
        assert api.get(url).status_code == 200
    res = api.post(PREFIX + "/books", headers=admin, json=data)
    assert res.status_code == 201
    url = res.headers["Location"]
    assert api.get(url).json() == res.json()
    page = api.get(PREFIX + "/books", params={"q": data["isbn"], "limit": 1})
    assert page.json()["items"][0]["id"] == res.json()["id"]
    assert api.post(PREFIX + "/books", headers=admin, json=data).status_code == 409
    updated = api.put(url, headers=admin, json={**data, "title": "Издание 2"})
    assert updated.json()["title"] == "Издание 2"
    deleted = api.delete(url, headers=admin)
    assert deleted.status_code == 204 and deleted.content == b""
    assert api.get(url).status_code == 404


def test_loan_return_fine_and_ownership(api, settings, monkeypatch):
    _, admin = register(api, settings, True)
    reader_id, reader = register(api, settings)
    _, other = register(api, settings)
    profile = PREFIX + "/users/" + reader_id
    assert api.get(profile, headers=other).status_code == 403
    assert "password" not in api.get(profile, headers=reader).text.lower()
    book = api.post(PREFIX + "/books", headers=admin, json=sample(api, admin))
    copy = book.json()["copies"][0]["id"]
    start = datetime.now(timezone.utc)
    monkeypatch.setattr(api.app.state.service, "clock", lambda: start)
    res_url = PREFIX + "/reservations"
    res = api.post(res_url, headers=reader, json={"copyId": copy})
    assert res.status_code == 201
    assert api.post(res_url, headers=reader, json={"copyId": copy}).status_code == 409
    assert api.get(PREFIX + "/me/reservations", headers=reader).json()[0]["status"] == "active"
    data = {"readerId": reader_id, "copyId": copy, "reservationId": res.json()["id"]}
    loan = api.post(PREFIX + "/loans", headers=admin, json=data)
    assert loan.status_code == 201, loan.text
    path = loan.headers["Location"]
    assert api.get(path, headers=other).status_code == 403
    assert api.get(res.headers["Location"], headers=reader).json()["status"] == "fulfilled"
    assert api.get(book.headers["Location"]).json()["availableCopies"] == 0
    monkeypatch.setattr(api.app.state.service, "clock", lambda: start + timedelta(days=33))
    assert api.get(path, headers=reader).json()["status"] == "overdue"
    returned = api.post(path + "/return", headers=admin)
    assert returned.json()["fineAmount"] == 150
    assert api.post(path + "/return", headers=admin).status_code == 409
    assert api.get(book.headers["Location"]).json()["availableCopies"] == 1
    assert api.get(PREFIX + "/me/loans", headers=reader).json()[0]["status"] == "returned"
    fines = api.get(PREFIX + "/fines", headers=admin).json()
    assert [f["amount"] for f in fines if f["readerId"] == reader_id] == [150]
    assert api.delete(book.headers["Location"], headers=admin).status_code == 409


def test_expiry(api, settings, monkeypatch):
    _, admin = register(api, settings, True)
    _, user = register(api, settings)
    book = api.post(PREFIX + "/books", headers=admin, json=sample(api, admin)).json()
    payload = {"copyId": book["copies"][0]["id"]}
    res = api.post(PREFIX + "/reservations", headers=user, json=payload)
    end = datetime.fromisoformat(res.json()["expiresAt"])
    monkeypatch.setattr(api.app.state.service, "clock", lambda: end)
    assert api.get(res.headers["Location"], headers=user).json()["status"] == "expired"
    assert api.post(PREFIX + "/reservations", headers=user, json=payload).status_code == 201


def test_health_and_logging(api, caplog, monkeypatch):
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    for route in ["/health", PREFIX + "/health"]:
        res = api.get(route + "?private=hidden-value", headers={"Authorization": "Bearer private-token"})
        assert res.status_code == 200 and res.json() == {"status": "UP", "db": "UP"}
        row = json.loads(caplog.records[-1].getMessage())
        assert row["requestId"] == res.headers["X-Request-ID"]
        assert row["method"] == "GET" and row["status"] == 200
        assert row["path"] == route and row["durationMs"] >= 0
    assert "private-token" not in caplog.text and "hidden-value" not in caplog.text
    monkeypatch.setattr("app.main.available", lambda pool: False)
    res = api.get(PREFIX + "/health")
    assert res.status_code == 503 and res.json() == {"status": "DOWN", "db": "DOWN"}


def test_openapi_contract():
    doc = yaml.safe_load(Path("openapi.yaml").read_text(encoding="utf-8"))
    validate(doc)
    assert doc == schema()
    assert doc["components"]["securitySchemes"]["bearerAuth"]["scheme"] == "bearer"
    for path in doc["paths"].values():
        for op in path.values():
            assert "422" not in op["responses"]
            if op.get("security"):
                assert {"401", "403"} <= op["responses"].keys()
