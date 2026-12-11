from sqlalchemy.dialects import mssql, postgresql, sqlite
from sqlalchemy.schema import CreateIndex

from app.products import models, service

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


def test_several_products_without_ean_and_a_repeated_ean_is_still_refused(client):
    for name in ("A", "B", "C"):
        assert client.post("/api/products", json={"name": name}).status_code == 201
    assert client.post("/api/products", json=NEW_PRODUCT).status_code == 201
    assert client.post("/api/products", json={**NEW_PRODUCT, "name": "D"}).status_code == 409
    assert len(client.get("/api/products").json()) == 4


def test_ean_uniqueness_is_a_filtered_index_in_every_database():
    # Azure SQL (SQL Server) only allows one NULL in a plain UNIQUE constraint, so the
    # uniqueness must be an index that ignores the products without EAN.
    index = next(i for i in models.Product.__table__.indexes if i.name == "ix_products_ean_unique")
    assert index.unique
    for dialect in (mssql.dialect(), postgresql.dialect(), sqlite.dialect()):
        ddl = str(CreateIndex(index).compile(dialect=dialect))
        assert "CREATE UNIQUE INDEX ix_products_ean_unique" in ddl
        assert "WHERE ean IS NOT NULL" in ddl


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


# ---------- update and delete ----------


def test_update_changes_only_what_was_sent(client):
    created = client.post("/api/products", json=NEW_PRODUCT).json()
    response = client.patch(f"/api/products/{created['id']}", json={"category": "Tablets"})
    assert response.status_code == 200
    updated = response.json()
    assert updated["category"] == "Tablets"
    assert updated["name"] == NEW_PRODUCT["name"]
    assert updated["ean"] == NEW_PRODUCT["ean"]
    assert updated["brand"] == NEW_PRODUCT["brand"]


def test_update_can_clear_the_barcode(client):
    created = client.post("/api/products", json=NEW_PRODUCT).json()
    response = client.patch(f"/api/products/{created['id']}", json={"ean": ""})
    assert response.status_code == 200
    assert response.json()["ean"] is None
    # A second product can now use that barcode, and two empty barcodes do not clash.
    again = client.post("/api/products", json=NEW_PRODUCT)
    assert again.status_code == 201


def test_update_cannot_take_another_products_barcode(client):
    first = client.post("/api/products", json=NEW_PRODUCT).json()
    second = client.post("/api/products", json={"name": "Other", "ean": "2222222222222"}).json()
    response = client.patch(f"/api/products/{second['id']}", json={"ean": first["ean"]})
    assert response.status_code == 409
    assert "EAN" in response.json()["detail"]
    assert client.get(f"/api/products/{second['id']}").json()["ean"] == "2222222222222"


def test_update_rejects_an_empty_name(client):
    created = client.post("/api/products", json=NEW_PRODUCT).json()
    assert client.patch(f"/api/products/{created['id']}", json={"name": "   "}).status_code == 422
    assert client.get(f"/api/products/{created['id']}").json()["name"] == NEW_PRODUCT["name"]


def test_update_unknown_product_is_404(client):
    response = client.patch("/api/products/99", json={"name": "Nope"})
    assert response.status_code == 404
    assert response.json() == {"detail": "Product not found"}


def test_delete_product(client):
    created = client.post("/api/products", json=NEW_PRODUCT).json()
    response = client.delete(f"/api/products/{created['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/products/{created['id']}").status_code == 404
    assert client.delete(f"/api/products/{created['id']}").status_code == 404
    assert client.get("/api/products").json() == []


def test_delete_unknown_product_is_404(client):
    response = client.delete("/api/products/99")
    assert response.status_code == 404
    assert response.json() == {"detail": "Product not found"}


# ---------- calculated result: search ranking and matching one product ----------


def test_same_words_rank_the_same_when_only_punctuation_changes():
    product = models.Product(name="iPhone 17", brand="Apple", category="Phones")
    plain = service.rank_product(product, "iPhone 17")
    dashed = service.rank_product(product, "iphone-17")
    assert plain == dashed
    assert plain == {"score": 90, "matched_on": "name"}


def test_exact_name_ranks_above_a_longer_name():
    exact = models.Product(name="iPhone 17")
    longer = models.Product(name="iPhone 17 case")
    exact_score = service.rank_product(exact, "iPhone 17")["score"]
    longer_score = service.rank_product(longer, "iPhone 17")["score"]
    assert exact_score > longer_score


def test_same_barcode_scores_100_even_when_the_title_differs():
    product = models.Product(name="iPhone 17 128 GB", ean="0195949000001")
    ranked = service.rank_product(product, "01959 49000001")
    assert ranked == {"score": 100, "matched_on": "ean"}


def test_search_ranks_the_closer_name_first(client):
    client.post("/api/products", json={"name": "iPhone 17 case"})
    client.post("/api/products", json={"name": "iPhone 17"})
    client.post("/api/products", json={"name": "PlayStation 5"})
    hits = client.get("/api/products/search", params={"q": "iPhone 17"}).json()
    assert [hit["product"]["name"] for hit in hits] == ["iPhone 17", "iPhone 17 case"]
    assert hits[0]["score"] == 90
    assert hits[0]["matched_on"] == "name"
    assert hits[1]["score"] == 80


def test_search_by_barcode_is_the_best_match(client):
    created = client.post("/api/products", json=NEW_PRODUCT).json()
    client.post("/api/products", json={"name": "iPhone 17"})
    hits = client.get("/api/products/search", params={"q": "01959 49000001"}).json()
    assert len(hits) == 1
    assert hits[0]["product"]["id"] == created["id"]
    assert hits[0]["score"] == 100
    assert hits[0]["matched_on"] == "ean"


def test_search_can_match_brand_or_category(client):
    client.post(
        "/api/products",
        json={"name": "WH-1000XM6", "brand": "Sony", "category": "Headphones"},
    )
    client.post("/api/products", json={"name": "Kindle", "brand": "Amazon", "category": "Ereaders"})
    by_brand = client.get("/api/products/search", params={"q": "Sony"}).json()
    assert [hit["product"]["name"] for hit in by_brand] == ["WH-1000XM6"]
    assert by_brand[0]["matched_on"] == "brand"
    assert by_brand[0]["score"] == 50
    by_category = client.get("/api/products/search", params={"q": "Ereaders"}).json()
    assert [hit["product"]["name"] for hit in by_category] == ["Kindle"]
    assert by_category[0]["matched_on"] == "category"
    assert by_category[0]["score"] == 30


def test_blank_search_lists_the_catalogue_by_name(client):
    client.post("/api/products", json={"name": "PlayStation 5"})
    client.post("/api/products", json={"name": "AirPods"})
    hits = client.get("/api/products/search", params={"q": "   "}).json()
    assert [hit["product"]["name"] for hit in hits] == ["AirPods", "PlayStation 5"]
    assert hits[0]["score"] == 0
    assert hits[0]["matched_on"] == "catalogue"


def test_match_finds_the_product_by_barcode_when_the_title_is_different(client):
    created = client.post("/api/products", json=NEW_PRODUCT).json()
    response = client.post(
        "/api/products/match",
        json={"name": "IPHONE17 black listing", "ean": "01959 49000001"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["product"]["id"] == created["id"]
    assert body["score"] == 100
    assert body["matched_on"] == "ean"


def test_match_accepts_a_title_that_is_the_same_after_normalization(client):
    created = client.post("/api/products", json={"name": "iPhone 17 128 GB"}).json()
    response = client.post("/api/products/match", json={"name": "iphone-17 128 gb"})
    assert response.status_code == 200
    body = response.json()
    assert body["product"]["id"] == created["id"]
    assert body["score"] == 90
    assert body["matched_on"] == "name"


def test_match_does_not_treat_a_different_variant_as_the_same_product(client):
    client.post("/api/products", json={"name": "Apple iPhone 17 256GB"})
    response = client.post("/api/products/match", json={"name": "iPhone 17 128GB"})
    assert response.status_code == 404
    assert response.json() == {"detail": "No matching product"}


def test_match_uses_the_brand_when_two_names_tie(client):
    client.post("/api/products", json={"name": "Galaxy", "brand": "Samsung"})
    sony = client.post("/api/products", json={"name": "Galaxy", "brand": "Sony"}).json()
    response = client.post("/api/products/match", json={"name": "Galaxy", "brand": "Sony"})
    assert response.status_code == 200
    assert response.json()["product"]["id"] == sony["id"]
    assert response.json()["score"] == 90


def test_match_without_a_brand_keeps_the_lower_id(client):
    first = client.post("/api/products", json={"name": "Galaxy"}).json()
    client.post("/api/products", json={"name": "Galaxy", "brand": "Sony"})
    response = client.post("/api/products/match", json={"name": "Galaxy"})
    assert response.status_code == 200
    assert response.json()["product"]["id"] == first["id"]


def test_search_page_uses_the_products_api(client):
    script = client.get("/static/js/pages/search.js").text
    assert "comingSoonPage" not in script
    assert "/api/products/search" in script
    assert "/api/products/match" in script
    assert "patchJSON" in script
    assert "deleteJSON" in script
