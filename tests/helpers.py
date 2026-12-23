"""Новые тестовые пользователи, одноразовые пароли и отдельный ISBN."""
from secrets import token_hex
from uuid import uuid4

import psycopg

PREFIX = "/api/v1"


def credentials():
    return {"email": uuid4().hex + "@example.org", "password": token_hex(16)}


def register(client, settings, admin=False):
    data = credentials()
    reply = client.post(PREFIX + "/auth/register", json={"fullName": "Новый читатель", **data})
    assert reply.status_code == 201, reply.text
    user = reply.json()
    assert "password" not in reply.text.lower() and user["role"] == "reader"
    if admin:
        with psycopg.connect(**settings.connection) as db:
            db.execute("UPDATE users SET role='librarian' WHERE id=%s", (user["id"],))
    reply = client.post(PREFIX + "/auth/login", json=data)
    assert reply.status_code == 200
    return user["id"], {"Authorization": "Bearer " + reply.json()["accessToken"]}


def sample(client, admin):
    uid = uuid4().hex[:8]
    refs = []
    for path in ["authors", "genres"]:
        res = client.post(PREFIX + "/" + path, headers=admin, json={"name": path + uid})
        assert res.status_code == 201, res.text
        refs.append(res.json()["id"])
    return dict(title="Тестовая книга", isbn="978" + str(int(uid, 16)).zfill(10),
                authorIds=[refs[0]], genreIds=[refs[1]], inventoryCode=uid)
