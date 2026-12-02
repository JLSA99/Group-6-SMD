"""Asks the products module if a product exists.

Modules talk to each other only through their API, never through each other's
tables or code, so this calls GET /api/products/{id} over HTTP.
It uses only the standard library (urllib), so it adds no dependency.
"""

import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from app import config

TIMEOUT_SECONDS = 5


class ProductsUnavailable(Exception):
    """The products API could not be reached or gave an unexpected answer."""


def product_exists(product_id):
    """True if the product exists, False if products answers that it does not."""
    url = f"{config.API_BASE_URL}/api/products/{int(product_id)}"
    try:
        with urlopen(url, timeout=TIMEOUT_SECONDS):
            return True
    except HTTPError as error:
        # 404 with products' own "Product not found" means there is no such product.
        # A plain 404 "Not Found" means the route is missing (products not deployed).
        if error.code == 404 and _detail(error) == "Product not found":
            return False
        raise ProductsUnavailable(f"products answered {error.code}") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise ProductsUnavailable(str(error)) from error


def _detail(error):
    """The "detail" of a FastAPI error answer, or None if it cannot be read."""
    try:
        return json.load(error).get("detail")
    except (ValueError, AttributeError):
        return None
