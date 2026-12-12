"""The team's own product pictures (static/img/products): one per sample product, two sizes.

media.js finds a picture by the product's exact catalogue name, so a renamed product or a
missing file would quietly fall back to the icon. These tests catch that.
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MEDIA_JS = ROOT / "app/frontend/static/js/media.js"
CATALOGUE = ROOT / "app/sample_products.json"


def own_photos():
    """The OWN_PHOTOS map of media.js: catalogue name -> file name start."""
    block = re.search(r"const OWN_PHOTOS = \{(.*?)\n\};", MEDIA_JS.read_text(), re.S).group(1)
    return dict(re.findall(r'^\s*"(.+)": "([a-z0-9-]+)",$', block, re.M))


def test_every_sample_product_has_a_picture_and_no_other():
    names = {product["name"] for product in json.loads(CATALOGUE.read_text())}
    assert set(own_photos()) == names


@pytest.mark.parametrize("width", [160, 720])
def test_every_picture_is_served_in_both_sizes(client, width):
    for slug in own_photos().values():
        response = client.get(f"/static/img/products/{slug}-{width}.webp")
        assert response.status_code == 200, slug
        assert response.headers["content-type"] == "image/webp"
