"""Asks the products and stores modules if a product or a store exists.

Modules talk to each other only through their API, never through each other's
tables or code, so this calls them over HTTP:
- products: GET /api/products/{id}
- stores:   GET /api/stores/{id}
It uses only the standard library (urllib), so it adds no dependency.
"""

import json
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from app import config

TIMEOUT_SECONDS = 5


class LookupUnavailable(Exception):
    """The products or stores API could not be reached or gave an unexpected answer."""


def product_exists(product_id):
    """True if the product exists, False if products answers that it does not."""
    return _exists(f"/api/products/{int(product_id)}", "Product not found")


def store_exists(store_id):
    """True if the store exists, False if stores answers that it does not."""
    return _exists(f"/api/stores/{int(store_id)}", "Store not found")


def _exists(path, not_found_detail):
    try:
        with urlopen(config.API_BASE_URL + path, timeout=TIMEOUT_SECONDS):
            return True
    except HTTPError as error:
        # A 404 with the module's own message means there is no such item.
        # A plain 404 "Not Found" means the route is missing (module not deployed).
        if error.code == 404 and _detail(error) == not_found_detail:
            return False
        raise LookupUnavailable(f"{path} answered {error.code}") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise LookupUnavailable(str(error)) from error


def _detail(error):
    """The "detail" of a FastAPI error answer, or None if it cannot be read."""
    try:
        return json.load(error).get("detail")
    except (ValueError, AttributeError):
        return None
