from app.baskets import models
from app.database import SessionLocal

NEW_LIST = {
    "user_id": 1,
    "name": "Christmas gifts",
    "items": [{"product_id": 12, "quantity": 2}, {"product_id": 7}],
}


def create(client, **changes):
    response = client.post("/api/baskets", json={**NEW_LIST, **changes})
    assert response.status_code == 201
    return response.json()


# ---------- Create and list ----------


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
    bobs = {"user_id": 2, "name": "Groceries"}
    assert client.post("/api/baskets", json=bobs, headers=client.bob).status_code == 201
    mine = client.get("/api/baskets?user_id=1").json()
    assert [b["name"] for b in mine] == ["Christmas gifts"]
    his = client.get("/api/baskets?user_id=2", headers=client.bob).json()
    assert [b["name"] for b in his] == ["Groceries"]


def test_the_user_id_is_needed_to_list(client):
    # Nobody can read everyone's lists.
    assert client.get("/api/baskets").status_code == 422


def test_quantity_must_be_positive(client):
    bad = {"user_id": 1, "name": "x", "items": [{"product_id": 1, "quantity": 0}]}
    assert client.post("/api/baskets", json=bad).status_code == 422


def test_a_name_of_only_spaces_is_refused(client):
    response = client.post("/api/baskets", json={"user_id": 1, "name": "   "})
    assert response.status_code == 422


# ---------- One list: read, change, delete ----------


def test_read_one_list(client):
    created = create(client)
    response = client.get(f"/api/baskets/{created['id']}?user_id=1")
    assert response.status_code == 200
    assert response.json()["name"] == "Christmas gifts"


def test_a_list_of_another_user_is_not_found(client):
    created = create(client)
    # Bob, signed in, asks for Ana's list with his own user_id.
    response = client.get(f"/api/baskets/{created['id']}?user_id=2", headers=client.bob)
    assert response.status_code == 404
    assert response.json()["detail"] == "Shopping list not found"


def test_unknown_list_is_not_found(client):
    assert client.get("/api/baskets/999?user_id=1").status_code == 404


def test_patch_changes_only_the_name(client):
    created = create(client)
    response = client.patch(f"/api/baskets/{created['id']}?user_id=1", json={"name": "Gifts"})
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Gifts"
    assert len(body["items"]) == 2  # the items did not change


def test_patch_items_replaces_all_the_items(client):
    created = create(client)
    new_items = {"items": [{"product_id": 5, "quantity": 3}]}
    response = client.patch(f"/api/baskets/{created['id']}?user_id=1", json=new_items)
    assert response.status_code == 200
    assert [(i["product_id"], i["quantity"]) for i in response.json()["items"]] == [(5, 3)]
    # The change is in the database, not only in the answer.
    stored = client.get(f"/api/baskets/{created['id']}?user_id=1").json()
    assert [i["product_id"] for i in stored["items"]] == [5]


def test_patch_of_another_user_is_not_found(client):
    created = create(client)
    url = f"/api/baskets/{created['id']}?user_id=2"
    response = client.patch(url, json={"name": "Mine"}, headers=client.bob)
    assert response.status_code == 404


def test_delete_a_list(client):
    created = create(client)
    response = client.delete(f"/api/baskets/{created['id']}?user_id=1")
    assert response.status_code == 204
    assert client.get(f"/api/baskets/{created['id']}?user_id=1").status_code == 404
    assert client.get("/api/baskets?user_id=1").json() == []


def test_delete_of_another_user_is_not_found(client):
    created = create(client)
    url = f"/api/baskets/{created['id']}?user_id=2"
    assert client.delete(url, headers=client.bob).status_code == 404
    assert client.get(f"/api/baskets/{created['id']}?user_id=1").status_code == 200


# ---------- Delete all my lists (account deletion) ----------


def test_delete_all_my_lists(client):
    create(client)
    create(client, name="Groceries")
    bobs = {"user_id": 2, "name": "Bob's list", "items": [{"product_id": 3}]}
    assert client.post("/api/baskets", json=bobs, headers=client.bob).status_code == 201

    assert client.delete("/api/baskets?user_id=1").status_code == 204
    assert client.get("/api/baskets?user_id=1").json() == []
    # Bob's list and its items are still there.
    his = client.get("/api/baskets?user_id=2", headers=client.bob).json()
    assert [(b["name"], len(b["items"])) for b in his] == [("Bob's list", 1)]


def test_delete_all_my_lists_also_deletes_their_items(client):
    create(client)
    assert client.delete("/api/baskets?user_id=1").status_code == 204
    with SessionLocal() as db:
        assert db.query(models.ShoppingListItem).count() == 0


def test_delete_all_my_lists_when_there_are_none(client):
    # Account deletion can call it even if the user never made a list.
    assert client.delete("/api/baskets?user_id=1").status_code == 204


def test_delete_all_needs_the_user_id(client):
    assert client.delete("/api/baskets").status_code == 422
