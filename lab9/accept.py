"""Проверка прав на запущенном учебном сервере. Секреты не выводятся."""
import httpx
from app.config import Settings
from tests.helpers import PREFIX, credentials, register, sample


def check(n, response, expected, label=""):
    assert response.status_code == expected, response.status_code
    if expected >= 400:
        label = response.json()["error"]["code"]
    print(f"P{n} {response.request.method} {response.request.url.path}")
    print("  HTTP", response.status_code, label)


def main():
    settings = Settings.load()
    with httpx.Client(base_url="http://127.0.0.1:8080", trust_env=False) as api:
        creds = credentials()
        data = {"fullName": "Test Reader", **creds}
        url = PREFIX + "/auth/register"
        registered = api.post(url, json=data)
        check(1, registered, 201, "fields: " + ", ".join(registered.json()))
        assert "password" not in registered.text.lower()
        check(2, api.post(url, json=data), 409)
        login = PREFIX + "/auth/login"
        check(3, api.post(login, json={**creds, "password": "incorrect"}), 401)
        reply = api.post(login, json=creds)
        check(4, reply, 200, "accessToken received (value omitted)")
        reader = {"Authorization": "Bearer " + reply.json()["accessToken"]}
        mine = PREFIX + "/me/reservations"
        check(5, api.get(mine), 401)
        check(6, api.get(mine, headers={"Authorization": "Bearer invalid.token"}), 401)
        _, admin = register(api, settings, admin=True)
        _, other = register(api, settings)
        book = sample(api, admin)
        check(7, api.post(PREFIX + "/books", json=book, headers=reader), 403)
        saved = api.post(PREFIX + "/books", json=book, headers=admin)
        check(8, saved, 201, "librarian")
        res = api.post(PREFIX + "/reservations", headers=reader,
                       json={"copyId": saved.json()["copies"][0]["id"]})
        assert res.status_code == 201
        check(9, api.get(res.headers["Location"], headers=other), 403)
        check(9, api.delete(res.headers["Location"], headers=other), 403)


if __name__ == "__main__":
    main()
