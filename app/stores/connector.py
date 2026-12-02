"""Sample price connector of the stores module.

Sara F. (issue #10). A real connector would ask each store for its prices every day.
Here we read them from a sample file instead (sample_prices.json): real prices of popular
electronics in Spanish stores, copied once from price comparison sites (a snapshot from
autumn 2026), because real scraping is not required. The rest of the app does not notice
the difference.
"""

# Step 1: Import the tools we need.
# json reads the sample file. Path finds the file next to this one, wherever the app runs.
# base64, Decimal and urllib (all part of Python) are for the live eBay prices below,
# and config gives us the eBay keys.
import base64
import json
from decimal import Decimal
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app import config

# Step 2: Where the sample file is: in the same folder as this file (app/stores/).
SAMPLE_FILE = Path(__file__).parent / "sample_prices.json"


# Step 3: Read the prices of one store from the sample file.
# The file is a dictionary: store name -> list of prices.
# Each price has the product's barcode (ean), the price as text, and a link to the
# product in that store (or to the store's search for that barcode).
# If the store is not in the file, we give back an empty list.
def read_sample_prices(store_name: str):
    """The prices of `store_name` from the sample file, or [] if it is not there."""
    with open(SAMPLE_FILE, encoding="utf-8") as file:
        all_prices = json.load(file)
    return all_prices.get(store_name, [])


# Live prices (optional): the eBay Browse API, eBay's official and free way to read
# its offers. We only use Python's own tools (urllib), like the users module does,
# so we add no new dependency. The keys come from app/config.py (environment variables),
# so they are never written in the code or on GitHub.

# Step 4: eBay's addresses: one to get a pass (token), one to search offers.
EBAY_TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
EBAY_SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
TIMEOUT_SECONDS = 10


# Step 5: The error we raise when eBay can't be used: no keys, no internet,
# or an answer we don't understand. The route turns it into a clear 503 answer.
class LivePricesUnavailable(Exception):
    """eBay could not be reached, or the keys are missing."""


# Step 6: Send a request to eBay and read its JSON answer.
# Any problem becomes our own LivePricesUnavailable error, so the rest of the app
# only has to deal with one kind of error.
def read_json(request: Request):
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response)
    except (URLError, TimeoutError, ValueError) as error:
        raise LivePricesUnavailable(str(error)) from error


# Step 7: Ask eBay for a pass (an "access token") with our two keys.
# eBay wants the keys joined as "id:secret" and coded in base64 (a standard way to
# write text in a header). The answer has the pass in "access_token".
def get_ebay_token():
    if not config.EBAY_CLIENT_ID or not config.EBAY_CLIENT_SECRET:
        raise LivePricesUnavailable("The eBay keys are not set")
    keys = f"{config.EBAY_CLIENT_ID}:{config.EBAY_CLIENT_SECRET}"
    body = urlencode(
        {"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"}
    )
    request = Request(
        EBAY_TOKEN_URL,
        data=body.encode(),
        headers={
            "Authorization": "Basic " + base64.b64encode(keys.encode()).decode(),
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    answer = read_json(request)
    if "access_token" not in answer:
        raise LivePricesUnavailable("eBay did not give us a token")
    return answer["access_token"]


# Step 8: Read the cheapest new offer on eBay Spain for each barcode.
# 1. We get the pass once (Step 7).
# 2. For each barcode we search eBay Spain for new products with that barcode (gtin),
#    cheapest first, and keep the first one if it is in euros.
# 3. We give back the same kind of list as read_sample_prices, so fetch_prices
#    does not care where the prices came from.
def read_ebay_prices(eans: list[str]):
    """The cheapest new offer on eBay Spain for each barcode."""
    token = get_ebay_token()
    rows = []
    for ean in eans:
        query = urlencode({"gtin": ean, "filter": "conditions:{NEW}", "sort": "price"})
        request = Request(
            f"{EBAY_SEARCH_URL}?{query}",
            headers={"Authorization": f"Bearer {token}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_ES"},
        )
        # If the search of one barcode fails, we skip that product and go on with the
        # others, so one bad answer does not lose all the prices.
        try:
            answer = read_json(request)
        except LivePricesUnavailable:
            continue
        for item in answer.get("itemSummaries", []):
            price = item.get("price", {})
            if price.get("currency") == "EUR":
                value = Decimal(price["value"]).quantize(Decimal("0.01"))
                rows.append({"ean": ean, "price": str(value), "url": item.get("itemWebUrl")})
                break  # cheapest first, so the first one in euros is the one we want
    return rows
