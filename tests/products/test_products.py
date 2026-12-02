NEW_PRODUCT = {
    "name": "iPhone 17 128 GB",
    "brand": "Apple",
    "ean": "0195949000001",
    "category": "Phones",
    "image_url": "https://example.com/iphone17.png",
}


def test_create_product(client):
    response = client.post("/api/products", json=NEW_PRODUCT)
    assert response.status_code == 201
    assert response.json() == {"id": 1, **NEW_PRODUCT}


def test_list_is_read_back_from_the_database(client):
    assert client.get("/api/products").json() == []
    client.post("/api/products", json=NEW_PRODUCT)
    client.post("/api/products", json={"name": "PlayStation 5 Slim"})
    products = client.get("/api/products").json()
    assert [p["name"] for p in products] == ["iPhone 17 128 GB", "PlayStation 5 Slim"]
    assert products[1]["ean"] is None


def test_same_ean_twice_is_a_409(client):
    client.post("/api/products", json=NEW_PRODUCT)
    response = client.post("/api/products", json={**NEW_PRODUCT, "name": "Other"})
    assert response.status_code == 409
    assert "EAN" in response.json()["detail"]
    assert len(client.get("/api/products").json()) == 1


def test_products_without_ean_do_not_clash(client):
    assert client.post("/api/products", json={"name": "A"}).status_code == 201
    assert client.post("/api/products", json={"name": "B", "ean": ""}).status_code == 201
    assert client.post("/api/products", json={"name": "C", "ean": ""}).status_code == 201


def test_name_cannot_be_empty(client):
    assert client.post("/api/products", json={"name": ""}).status_code == 422
    assert client.post("/api/products", json={"name": "   "}).status_code == 422
    assert client.post("/api/products", json={}).status_code == 422


def test_read_one_product(client):
    created = client.post("/api/products", json=NEW_PRODUCT).json()
    response = client.get(f"/api/products/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_read_an_unknown_product_is_404(client):
    response = client.get("/api/products/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Product not found"}


def test_a_word_after_products_is_not_read_as_a_product_id(client):
    # The list keeps working next to /api/products/{id}.
    assert client.get("/api/products").status_code == 200
