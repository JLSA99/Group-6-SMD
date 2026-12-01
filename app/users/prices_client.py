"""Asks the prices module for the current lowest price of a product.

Modules talk to each other only through their API, never through each other's
tables or code, so this calls GET /api/prices/offers/lowest over HTTP.
It uses only the standard library (urllib), so it adds no dependency.
"""

import json
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from app import config

TIMEOUT_SECONDS = 5


class PricesUnavailable(Exception):
    """The prices API could not be reached or gave an unexpected answer."""


def get_lowest_offer(product_id):
    """The cheapest current offer of a product, or None if it has no prices yet.

    Returns a dict with at least price (Decimal), store_id, currency and observed_at.
    """
    query = urlencode({"product_id": product_id})
    url = f"{config.API_BASE_URL}/api/prices/offers/lowest?{query}"
    try:
        with urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            offer = json.load(response)
    except HTTPError as error:
        # 404 with FastAPI's own "Not Found" means the route is missing (prices not
        # deployed); any other 404 means the product has no prices yet.
        if error.code == 404 and _detail(error) != "Not Found":
            return None
        raise PricesUnavailable(f"prices answered {error.code}") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise PricesUnavailable(str(error)) from error

    offer["price"] = Decimal(offer["price"])
    return offer


def _detail(error):
    """The "detail" of a FastAPI error answer, or None if it cannot be read."""
    try:
        return json.load(error).get("detail")
    except (ValueError, AttributeError):
        return None
