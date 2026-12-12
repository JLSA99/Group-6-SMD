"""Each user sees and changes only their own purchases and budgets.

401 without a token, 403 when the user_id is someone else's.
Ana (user 1) is signed in by the conftest; client.bob is Bob (user 2).
"""

import pytest

PURCHASE = {"user_id": 1, "product_id": 10, "store_id": 3, "price_paid": "899.00"}
BUDGET = {"user_id": 1, "month": "2026-12", "amount": "500.00"}

# Every route of the module: (method, url, query, body).
ROUTES = [
    ("post", "/api/purchases", None, PURCHASE),
    ("get", "/api/purchases", {"user_id": 1}, None),
    ("get", "/api/purchases/summary", {"user_id": 1, "month": "2026-12"}, None),
    ("post", "/api/purchases/budgets", None, BUDGET),
    ("get", "/api/purchases/budgets", {"user_id": 1}, None),
    ("get", "/api/purchases/budgets/1", {"user_id": 1}, None),
    ("patch", "/api/purchases/budgets/1", {"user_id": 1}, {"amount": "600.00"}),
    ("delete", "/api/purchases/budgets/1", {"user_id": 1}, None),
    ("get", "/api/purchases/1", {"user_id": 1}, None),
    ("patch", "/api/purchases/1", {"user_id": 1}, {"price_paid": "850.00"}),
    ("delete", "/api/purchases/1", {"user_id": 1}, None),
    ("delete", "/api/purchases", {"user_id": 1}, None),
]


def call(client, method, url, query, body, headers=None):
    kwargs = {"params": query, "headers": headers}
    if body is not None:
        kwargs["json"] = body
    return client.request(method.upper(), url, **kwargs)


@pytest.fixture
def anas_data(client):
    """One purchase and one budget of Ana, both with id 1."""
    assert client.post("/api/purchases", json=PURCHASE).status_code == 201
    assert client.post("/api/purchases/budgets", json=BUDGET).status_code == 201


@pytest.mark.parametrize(("method", "url", "query", "body"), ROUTES)
def test_no_token_is_401(client, anas_data, method, url, query, body):
    del client.headers["Authorization"]
    assert call(client, method, url, query, body).status_code == 401


@pytest.mark.parametrize(("method", "url", "query", "body"), ROUTES)
def test_a_bad_token_is_401(client, anas_data, method, url, query, body):
    bad = {"Authorization": "Bearer not-a-token"}
    assert call(client, method, url, query, body, headers=bad).status_code == 401


@pytest.mark.parametrize(("method", "url", "query", "body"), ROUTES)
def test_another_users_data_is_403(client, anas_data, method, url, query, body):
    # Bob signs in and asks for Ana's data (user_id 1).
    assert call(client, method, url, query, body, headers=client.bob).status_code == 403


@pytest.mark.parametrize(("method", "url", "query", "body"), ROUTES)
def test_your_own_data_works(client, anas_data, method, url, query, body):
    expected = {"post": 201, "delete": 204}.get(method, 200)
    if method == "post" and url.endswith("budgets"):
        expected = 409  # Ana already has a budget for this month: the request got through.
    assert call(client, method, url, query, body).status_code == expected


def test_nothing_changed_after_bob_tried(client, anas_data):
    client.patch(
        "/api/purchases/1", params={"user_id": 1}, json={"price_paid": "1.00"}, headers=client.bob
    )
    client.delete("/api/purchases/budgets/1", params={"user_id": 1}, headers=client.bob)
    purchase = client.get("/api/purchases/1", params={"user_id": 1}).json()
    assert purchase["price_paid"] == "899.00"
    assert len(client.get("/api/purchases/budgets", params={"user_id": 1}).json()) == 1


def test_delete_all_removes_only_your_own_data(client, anas_data):
    bobs = {**PURCHASE, "user_id": 2}
    assert client.post("/api/purchases", json=bobs, headers=client.bob).status_code == 201

    assert client.delete("/api/purchases", params={"user_id": 1}).status_code == 204

    assert client.get("/api/purchases", params={"user_id": 1}).json() == []
    assert client.get("/api/purchases/budgets", params={"user_id": 1}).json() == []
    bob_left = client.get("/api/purchases", params={"user_id": 2}, headers=client.bob).json()
    assert len(bob_left) == 1


def test_delete_all_with_nothing_to_delete_is_204(client):
    assert client.delete("/api/purchases", params={"user_id": 1}).status_code == 204
