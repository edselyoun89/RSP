"""Приёмочные проверки ЛР8 на итоговом API. В режиме outage БД должна быть остановлена."""
import sys
from uuid import uuid4

from app.config import Settings
from tests.helpers import PREFIX, demo_client, register


def check(number, response, status, code):
    item = response.json()["error"]
    assert response.status_code == status and item["code"] == code
    assert response.headers["X-Request-ID"] == item["requestId"]
    print(f"P{number} {response.request.method} {response.request.url.raw_path.decode()}")
    print("  HTTP", response.status_code, item["code"], item["message"])
    if item["details"]:
        print("  fields:", ", ".join(x["field"] for x in item["details"]))
    print("  requestId", item["requestId"])


if __name__ == "__main__":
    settings = Settings.load()
    with demo_client() as api:
        if "outage" not in sys.argv:
            _, admin = register(api, settings, admin=True)
            _, reader = register(api, settings)
            api.headers.update(admin)
        api.base_url = str(api.base_url).rstrip("/") + PREFIX + "/"
        if "outage" in sys.argv:
            check(9, api.get("books"), 500, "INTERNAL_ERROR")
        else:
            uid = str(uuid4())
            data = dict(isbn="9780000000000", title="Test", authorIds=[uid],
                        genreIds=[uid], inventoryCode="9780000000000")
            check(1, api.post("books", json={**data, "title": "", "isbn": "bad",
                  "publicationYear": 1200}), 400, "VALIDATION_ERROR")
            check(2, api.post("books", json=data), 400, "VALIDATION_ERROR")
            check(3, api.post("books", json={**data, "role": "admin"}), 400, "MALFORMED_JSON")
            check(4, api.post("books", content='{"name":', headers={"Content-Type": "application/json"}),
                  400, "MALFORMED_JSON")
            check(5, api.get("books?limit=1000"), 400, "VALIDATION_ERROR")
            check(6, api.get("books/abc"), 400, "VALIDATION_ERROR")
            check(7, api.post("reservations", headers=reader, json={"copyId": uid, "hours": 49}),
                  400, "INVALID_INPUT")
            check(8, api.get("books/" + uid), 404, "NOT_FOUND")
