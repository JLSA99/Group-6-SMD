"""Adding, changing and deleting a product needs a signed-in user (any user); reading the
catalogue, searching and matching a store listing are public.

Without the login, anyone on the internet could change or delete the shared catalogue.
The conftest signs Ana in.
"""

import pytest

NEW_PRODUCT = {"name": "iPhone 17 128 GB", "brand": "Apple", "ean": "0195949000001"}

# The write routes: (method, url, body). Product 1 exists (see the `product` fixture).
WRITES = [
    ("post", "/api/products", {"name": "PlayStation 5 Slim"}),
    ("patch", "/api/products/1", {"category": "Tablets"}),
    ("delete", "/api/products/1", None),
]


@pytest.fixture
def product(client):
    """Product 1, saved while signed in."""
    assert client.post("/api/products", json=NEW_PRODUCT).status_code == 201


def call(client, method, url, body, headers=None):
    kwargs = {"headers": headers}
    if body is not None:
        kwargs["json"] = body
    return client.request(method.upper(), url, **kwargs)


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_without_token_is_401_and_changes_nothing(client, product, method, url, body):
    del client.headers["Authorization"]
    assert call(client, method, url, body).status_code == 401
    products = client.get("/api/products").json()
    assert [(p["name"], p["category"]) for p in products] == [("iPhone 17 128 GB", None)]


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_with_a_bad_token_is_401(client, product, method, url, body):
    bad = {"Authorization": "Bearer not-a-token"}
    assert call(client, method, url, body, headers=bad).status_code == 401


@pytest.mark.parametrize(("method", "url", "body"), WRITES)
def test_write_works_for_any_signed_in_user(client, product, method, url, body):
    # The catalogue is shared data, not personal: Bob may change a product Ana added.
    bob = {"email": "bob@example.com", "name": "Bob", "password": "secret123"}
    token = client.post("/api/users", json=bob).json()["token"]
    response = call(client, method, url, body, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code in (200, 201, 204)


def test_without_token_the_login_is_checked_before_the_product(client):
    del client.headers["Authorization"]
    # An unknown id without a token is 401, not 404.
    assert client.patch("/api/products/99", json={"name": "Nope"}).status_code == 401
    assert client.delete("/api/products/99").status_code == 401


@pytest.mark.parametrize(
    "url", ["/api/products", "/api/products/1", "/api/products/search?q=iphone"]
)
def test_reading_products_needs_no_token(client, product, url):
    del client.headers["Authorization"]
    assert client.get(url).status_code == 200


def test_matching_a_listing_needs_no_token(client, product):
    del client.headers["Authorization"]
    response = client.post("/api/products/match", json={"name": "iPhone 17 128 GB"})
    assert response.status_code == 200
    assert response.json()["product"]["id"] == 1


# ---------- image URL: https only ----------

BAD_IMAGES = [
    "http://example.com/iphone.png",
    "javascript:alert(1)",
    "example.com/iphone.png",
    "https://",
    "https://nodot",
    "//example.com/iphone.png",
]


@pytest.mark.parametrize("image_url", BAD_IMAGES)
def test_create_refuses_an_image_that_is_not_https(client, image_url):
    response = client.post("/api/products", json={"name": "Phone", "image_url": image_url})
    assert response.status_code == 422
    assert "https://" in response.text
    assert client.get("/api/products").json() == []


@pytest.mark.parametrize("image_url", BAD_IMAGES)
def test_update_refuses_an_image_that_is_not_https(client, product, image_url):
    response = client.patch("/api/products/1", json={"image_url": image_url})
    assert response.status_code == 422
    assert client.get("/api/products/1").json()["image_url"] is None


@pytest.mark.parametrize("image_url", ["https://example.com/iphone.png", None, ""])
def test_an_https_image_or_no_image_is_accepted(client, image_url):
    created = client.post("/api/products", json={"name": "Phone", "image_url": image_url})
    assert created.status_code == 201
    response = client.patch(f"/api/products/{created.json()['id']}", json={"image_url": image_url})
    assert response.status_code == 200
