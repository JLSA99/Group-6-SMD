"""Asks the prices module for the average market price of a product.

Modules talk to each other only through their API, never through each other's
tables or code, so this calls GET /api/prices/offers/stats over HTTP.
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


def get_average_price(product_id, days=30):
    """The average price of a product in the last `days` days, or None if it has no prices."""
    query = urlencode({"product_id": product_id, "days": days})
    url = f"{config.API_BASE_URL}/api/prices/offers/stats?{query}"
    try:
        with urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            stats = json.load(response)
        return Decimal(stats["average"])
    except HTTPError as error:
        # 404 with FastAPI's own "Not Found" means the route is missing (prices not
        # deployed); any other 404 means the product has no prices yet.
        if error.code == 404 and _detail(error) != "Not Found":
            return None
        raise PricesUnavailable(f"prices answered {error.code}") from error
    except (URLError, TimeoutError, ValueError, KeyError, ArithmeticError) as error:
        raise PricesUnavailable(str(error)) from error


def _detail(error):
    """The "detail" of a FastAPI error answer, or None if it cannot be read."""
    try:
        return json.load(error).get("detail")
    except (ValueError, AttributeError):
        return None
