"""Asks the prices and stores modules for what the cheapest basket needs.

Modules talk to each other only through their API, never through each other's
tables or code, so this calls them over HTTP:
- prices: GET /api/prices/offers?product_id=  (the price history of a product)
- stores: GET /api/stores                     (each store's shipping cost)
It uses only the standard library (urllib), so it adds no dependency.
"""

import json
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from app import config

TIMEOUT_SECONDS = 5


class DataUnavailable(Exception):
    """The prices or stores API could not be reached or gave an unexpected answer."""


def _get_json(path):
    """GET one route of our own API and return its JSON."""
    try:
        with urlopen(config.API_BASE_URL + path, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response)
    except HTTPError as error:
        raise DataUnavailable(f"{path} answered {error.code}") from error
    except (URLError, TimeoutError, ValueError) as error:
        raise DataUnavailable(str(error)) from error


def get_latest_prices(product_id):
    """Each store's latest price of a product: {store_id: Decimal}. Empty if no prices."""
    offers = _get_json("/api/prices/offers?" + urlencode({"product_id": product_id}))
    try:
        # The list comes oldest first, so a later reading of a store replaces an earlier one.
        return {offer["store_id"]: Decimal(offer["price"]) for offer in offers}
    except (KeyError, TypeError, ArithmeticError) as error:
        raise DataUnavailable(f"unexpected answer from prices: {error}") from error


def get_stores():
    """Every store and its shipping rules.

    Returns {store_id: {name, shipping_cost, free_shipping_threshold}}.
    """
    stores = _get_json("/api/stores")
    try:
        return {
            store["id"]: {
                "name": store["name"],
                "shipping_cost": Decimal(store["shipping_cost"]),
                "free_shipping_threshold": (
                    None
                    if store["free_shipping_threshold"] is None
                    else Decimal(store["free_shipping_threshold"])
                ),
            }
            for store in stores
        }
    except (KeyError, TypeError, ArithmeticError) as error:
        raise DataUnavailable(f"unexpected answer from stores: {error}") from error
