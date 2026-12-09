"""Logic of the products module (no HTTP here; the router handles that)."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.products import models, schemas


class DuplicateEan(Exception):
    """Another product already has this EAN."""


# A store listing is treated as the same catalogue product only from this score up.
# 70 means every word of the title is in the catalogue name (or the names are equal).
MIN_MATCH_SCORE = 70


def create_product(db: Session, data: schemas.ProductCreate):
    new_product = models.Product(
        name=data.name,
        brand=data.brand,
        # An empty EAN means "no EAN": store NULL, because the EAN is unique.
        ean=data.ean or None,
        category=data.category,
        image_url=data.image_url,
    )
    db.add(new_product)
    try:
        db.commit()
    except IntegrityError as error:
        # The database refused a repeated EAN (also if two requests arrive together).
        db.rollback()
        raise DuplicateEan from error
    db.refresh(new_product)
    return new_product


def list_products(db: Session):
    return db.query(models.Product).order_by(models.Product.id).all()


def get_product(db: Session, product_id: int):
    """One product, or None if there is no product with this id."""
    return db.get(models.Product, product_id)


def update_product(db: Session, product, data: schemas.ProductUpdate):
    """Change only the fields that were sent.

    An empty barcode, brand, category or image clears that field.
    A missing name is left as it is: a product always has a name.
    """
    changes = data.model_dump(exclude_unset=True)
    if changes.get("name"):
        product.name = changes["name"]
    if "brand" in changes:
        product.brand = changes["brand"] or None
    if "ean" in changes:
        # Empty means "no EAN", same as when the product is created.
        product.ean = changes["ean"] or None
    if "category" in changes:
        product.category = changes["category"] or None
    if "image_url" in changes:
        product.image_url = changes["image_url"] or None
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise DuplicateEan from error
    db.refresh(product)
    return product


def delete_product(db: Session, product):
    db.delete(product)
    db.commit()


# ---------- Calculated result: one product, then search ranking ----------
# The same product is often written differently in each store ("iPhone-17",
# "iphone 17"). We compare words, not the raw text. The barcode (EAN) wins:
# the same digits are the same product, whatever the title says.
#
# Score (search ranking):
#   100  same barcode
#    90  same name, once capitals and punctuation are ignored
#    80  the catalogue name starts with the search
#    70  every word of the search is in the name
#    40 to 60  only some of the words are in the name
#    50  the brand
#    30  the category


def normalized_words(text):
    """The words of a text: lowercase, punctuation turned into spaces.

    "iPhone-17" and "iphone 17" become the same two words.
    """
    if not text:
        return []
    letters = []
    for char in text.lower():
        letters.append(char if char.isalnum() else " ")
    return [word for word in "".join(letters).split() if word]


def barcode_digits(value):
    """Only the digits of a barcode, so "01959 49000001" matches "0195949000001"."""
    if not value:
        return ""
    return "".join(char for char in value if char.isdigit())


def rank_product(product, query):
    """How well one product matches a search.

    Returns a dict with "score" (0 to 100) and "matched_on"
    (ean, name, brand, category, or catalogue when there is nothing to rank).
    """
    words = normalized_words(query)
    query_text = " ".join(words)
    if not query_text:
        return {"score": 0, "matched_on": "catalogue"}

    name_words = normalized_words(product.name)
    name_text = " ".join(name_words)
    brand_words = normalized_words(product.brand)
    category_words = normalized_words(product.category)
    product_digits = barcode_digits(product.ean)
    query_digits = barcode_digits(query)

    # The barcode is the reliable link between stores.
    if product_digits and query_digits == product_digits:
        return {"score": 100, "matched_on": "ean"}
    if name_text == query_text:
        return {"score": 90, "matched_on": "name"}
    if name_text.startswith(query_text):
        return {"score": 80, "matched_on": "name"}
    if words and all(word in name_words for word in words):
        return {"score": 70, "matched_on": "name"}
    # Some words are in the name: 40 for the first one, up to 60.
    shared = sum(1 for word in words if word in name_words)
    if shared:
        return {"score": 40 + (20 * shared) // len(words), "matched_on": "name"}
    if words and all(word in brand_words for word in words):
        return {"score": 50, "matched_on": "brand"}
    if words and all(word in category_words for word in words):
        return {"score": 30, "matched_on": "category"}
    return {"score": 0, "matched_on": "catalogue"}


def _search_hit(product, score, matched_on):
    return {
        "product": schemas.ProductOut.model_validate(product),
        "score": score,
        "matched_on": matched_on,
    }


def search_products(db: Session, query):
    """Catalogue products that match a search, best score first.

    With no search text, every product is returned in name order and the
    score is 0: that is the catalogue, not a ranking.
    """
    products = list_products(db)
    text = (query or "").strip()
    if not text:
        hits = [_search_hit(product, 0, "catalogue") for product in products]
        # Stable sort: id first, then name, so equal names keep the smaller id.
        hits.sort(key=lambda hit: hit["product"].id)
        hits.sort(key=lambda hit: hit["product"].name.lower())
        return hits

    hits = []
    for product in products:
        ranked = rank_product(product, text)
        if ranked["score"] == 0:
            continue
        hits.append(_search_hit(product, ranked["score"], ranked["matched_on"]))
    hits.sort(key=lambda hit: hit["product"].id)
    hits.sort(key=lambda hit: hit["product"].name.lower())
    hits.sort(key=lambda hit: hit["score"], reverse=True)
    return hits


def _same_brand(product_brand, listing_brand):
    left = " ".join(normalized_words(product_brand))
    right = " ".join(normalized_words(listing_brand))
    return bool(left) and left == right


def _better_match(candidate, best):
    """True if candidate should replace the match kept so far."""
    if candidate["score"] != best["score"]:
        return candidate["score"] > best["score"]
    # Same score: the listing's brand picks the product, then the smaller id.
    if candidate["same_brand"] != best["same_brand"]:
        return candidate["same_brand"]
    return candidate["product"].id < best["product"].id


def match_listing(products, name, brand, ean):
    """The one catalogue product a store listing is, or None.

    Same barcode wins, even when the store's title is different. Without a
    barcode we keep the best name match, and only if it scores at least
    MIN_MATCH_SCORE, so a weak overlap is not called the same product.
    """
    digits = barcode_digits(ean)
    if digits:
        for product in products:
            if barcode_digits(product.ean) == digits:
                return _search_hit(product, 100, "ean")

    best = None
    for product in products:
        ranked = rank_product(product, name)
        if ranked["score"] < MIN_MATCH_SCORE:
            continue
        candidate = {
            "product": product,
            "score": ranked["score"],
            "matched_on": ranked["matched_on"],
            "same_brand": _same_brand(product.brand, brand),
        }
        if best is None or _better_match(candidate, best):
            best = candidate
    if best is None:
        return None
    return _search_hit(best["product"], best["score"], best["matched_on"])


def match_product(db: Session, data: schemas.ProductMatchIn):
    """match_listing against the products saved in the database."""
    return match_listing(list_products(db), data.name, data.brand, data.ean)
