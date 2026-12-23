import jwt
import pytest

from .helpers import PREFIX, credentials, register, sample


def test_registration_and_login(api, settings):
    _, headers = register(api, settings)
    assert api.get(PREFIX + "/me/loans", headers=headers).status_code == 200


def test_duplicate_and_unknown_login(api):
    login = credentials()
    path = PREFIX + "/auth/register"
    body = {"fullName": "Николай", **login}
    assert api.post(path, json={**body, "role": "librarian"}).status_code == 400
    assert api.post(path, json=body).status_code == 201
    assert api.post(path, json=body).status_code == 409
    wrong = api.post(PREFIX + "/auth/login", json={**login, "password": "unrelated"})
    unknown = api.post(PREFIX + "/auth/login", json=credentials())
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


@pytest.mark.parametrize("value", ["", "Bearer invalid.token", "Basic hello"])
def test_missing_or_bad_token(api, value):
    res = api.get(PREFIX + "/me/reservations", headers={"Authorization": value})
    assert res.status_code == 401 and res.json()["error"]["code"] == "UNAUTHORIZED"


def test_expired(api, settings):
    user, _ = register(api, settings)
    expired = jwt.encode({"userId": user, "role": "reader", "iat": 1, "exp": 2},
                         api.app.state.auth.settings.secret, algorithm="HS256")
    headers = {"Authorization": "Bearer " + expired}
    assert api.get(PREFIX + "/me/loans", headers=headers).status_code == 401


def test_roles_and_ownership(api, settings):
    _, admin = register(api, settings, admin=True)
    _, owner = register(api, settings)
    _, stranger = register(api, settings)
    data = sample(api, admin)
    path = PREFIX + "/books"
    assert api.post(path, headers=owner, json=data).status_code == 403
    item = api.post(path, headers=admin, json=data).json()
    payload = {"copyId": item["copies"][0]["id"]}
    result = api.post(PREFIX + "/reservations", headers=owner, json=payload)
    assert result.status_code == 201, result.text
    address = result.headers["Location"]
    assert api.get(address, headers=stranger).status_code == 403
    assert api.delete(address, headers=stranger).status_code == 403
    assert api.get(address, headers=owner).status_code == 200
    assert api.delete(address, headers=admin).status_code == 204
