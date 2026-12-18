def create_item(client, **overrides):
    payload = {
        "title": "Настольная лампа",
        "description": "Рабочая лампа для стола",
        "category": "Дом",
        "condition": "Хорошее",
        "owner_name": "Анна",
    }
    payload.update(overrides)
    return client.post("/items", json=payload)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_get_item(client):
    created = create_item(client)
    assert created.status_code == 201
    item_id = created.json()["id"]

    fetched = client.get(f"/items/{item_id}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Настольная лампа"
    assert fetched.json()["status"] == "available"


def test_search_items(client):
    create_item(client)
    create_item(client, title="Детский велосипед", category="Спорт")

    response = client.get("/items", params={"search": "велосипед"})
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["title"] == "Детский велосипед"


def test_update_and_delete_item(client):
    item_id = create_item(client).json()["id"]

    updated = client.patch(f"/items/{item_id}", json={"title": "Лампа настольная"})
    assert updated.status_code == 200
    assert updated.json()["title"] == "Лампа настольная"

    deleted = client.delete(f"/items/{item_id}")
    assert deleted.status_code == 204
    assert client.get(f"/items/{item_id}").status_code == 404


def test_owner_cannot_request_own_item(client):
    item_id = create_item(client).json()["id"]
    response = client.post(
        f"/items/{item_id}/requests",
        json={"requester_name": "Анна", "message": "Хочу забрать"},
    )
    assert response.status_code == 400


def test_accepting_request_reserves_item_and_rejects_others(client):
    item_id = create_item(client).json()["id"]
    first = client.post(
        f"/items/{item_id}/requests",
        json={"requester_name": "Борис", "message": "Могу предложить книги"},
    ).json()
    second = client.post(
        f"/items/{item_id}/requests",
        json={"requester_name": "Вера", "message": "Тоже интересно"},
    ).json()

    accepted = client.patch(f"/requests/{first['id']}/status", json={"status": "accepted"})
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"

    item = client.get(f"/items/{item_id}").json()
    assert item["status"] == "reserved"

    requests = {request["id"]: request for request in client.get("/requests").json()}
    assert requests[second["id"]]["status"] == "rejected"


def test_cannot_request_reserved_item(client):
    item_id = create_item(client).json()["id"]
    request_id = client.post(
        f"/items/{item_id}/requests",
        json={"requester_name": "Борис"},
    ).json()["id"]
    client.patch(f"/requests/{request_id}/status", json={"status": "accepted"})

    response = client.post(
        f"/items/{item_id}/requests",
        json={"requester_name": "Вера"},
    )
    assert response.status_code == 409


def test_update_rejects_null_required_field(client):
    item_id = create_item(client).json()["id"]
    response = client.patch(f"/items/{item_id}", json={"title": None})
    assert response.status_code == 422
