NEW_LIST = {
    "user_id": 1,
    "name": "Christmas gifts",
    "items": [{"product_id": 12, "quantity": 2}, {"product_id": 7}],
}


def test_create_list_with_items(client):
    response = client.post("/api/baskets", json=NEW_LIST)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["name"] == "Christmas gifts"
    assert [(i["product_id"], i["quantity"]) for i in body["items"]] == [(12, 2), (7, 1)]
    assert body["created_at"].endswith("Z")


def test_list_is_read_back_from_the_database(client):
    client.post("/api/baskets", json=NEW_LIST)
    client.post("/api/baskets", json={"user_id": 2, "name": "Groceries"})
    assert len(client.get("/api/baskets").json()) == 2
    mine = client.get("/api/baskets?user_id=1").json()
    assert [b["name"] for b in mine] == ["Christmas gifts"]


def test_quantity_must_be_positive(client):
    bad = {"user_id": 1, "name": "x", "items": [{"product_id": 1, "quantity": 0}]}
    assert client.post("/api/baskets", json=bad).status_code == 422
