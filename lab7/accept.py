"""Приёмка запущенного API на этапе lab7 (до добавления JWT)."""
from uuid import uuid4

import httpx
import psycopg
from app.config import Settings


def main():
    uid = uuid4().hex[:8]
    with psycopg.connect(**Settings.load().connection) as db:
        row = db.execute("""INSERT INTO users(full_name,email,password_hash)
                         VALUES ('Demo',%s,'disabled') RETURNING id""", (uid + "@example.org",))
        reader = str(row.fetchone()[0])
    with httpx.Client(base_url="http://127.0.0.1:8080/api/v1/", trust_env=False) as api:
        author = api.post("authors", json={"name": "Author " + uid}).raise_for_status().json()
        genre = api.post("genres", json={"name": "Genre " + uid}).raise_for_status().json()
        book = dict(isbn="978" + str(int(uid, 16)).zfill(10), title="Library",
                    inventoryCode=uid, authorIds=[author["id"]], genreIds=[genre["id"]])
        response = api.post("books", json=book)
        assert response.status_code == 201, response.text
        item = response.json()
        assert response.headers["location"].endswith(item["id"])
        print("P1 POST /books", response.status_code, "Location", response.headers["location"])
        print("   id", item["id"], "title", item["title"])
        response = api.get("books?limit=2")
        assert response.status_code == 200 and len(response.json()["items"]) <= 2
        print("P2 GET /books?limit=2", response.status_code, "count", len(response.json()["items"]))
        path = "books/" + item["id"]
        response = api.put(path, json={**book, "title": "Library II"})
        assert response.status_code == 200 and response.json()["title"] == "Library II"
        print("P3 PUT /books/{id}", response.status_code, response.json()["title"])
        response = api.get("books/" + str(uuid4()))
        assert response.status_code == 404
        print("P4 GET missing book", response.status_code)
        data = {"copyId": item["copies"][0]["id"], "readerId": reader}
        response = api.post("reservations", json=data)
        assert response.status_code == 201
        key = response.json()["id"]
        assert api.get("reservations/" + key).json()["status"] == "active"
        print("P5 POST /reservations", response.status_code, response.json()["status"])
        for n, hours, expected in [(6, 49, 400), (7, 48, 409)]:
            response = api.post("reservations", json={**data, "hours": hours})
            assert response.status_code == expected
            print(f"P{n} POST /reservations hours={hours}", expected, response.json()["code"])
        for expected in [200, 409]:
            response = api.post("reservations/" + key + "/cancel")
            assert response.status_code == expected
            print("P8 POST /reservations/{id}/cancel", response.status_code)
        free = {**book, "isbn": "979" + book["isbn"][3:], "inventoryCode": uid + "B"}
        key = api.post("books", json=free).raise_for_status().json()["id"]
        response = api.delete("books/" + key)
        assert response.status_code == 204 and not response.content
        print("P9 DELETE unused book", response.status_code, "bytes", len(response.content))


if __name__ == "__main__":
    main()
