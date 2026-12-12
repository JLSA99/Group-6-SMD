"""Shared frontend pieces other pages build on: the quantity stepper and the link style."""

import re


def test_qty_module_is_served(client):
    response = client.get("/static/js/qty.js")
    assert response.status_code == 200
    assert "javascript" in response.headers["content-type"]
    for name in ("qtyStepper", "wireQty", "clampQty"):
        assert re.search(rf"export function {name}\b", response.text)


def test_qty_styles_are_in_the_shared_css(client):
    css = client.get("/static/css/app.css").text
    for selector in (".qty {", ".qty-btn", ".qty-add", ".qty:focus-within"):
        assert selector in css


# Links and row actions read as text; the accent is kept for focus and the pressed state.
def test_links_are_not_accent_coloured(client):
    css = client.get("/static/css/app.css").text
    rule = re.search(r"\n\.link \{([^}]*)\}", css)
    assert rule is not None
    assert "var(--accent)" not in rule.group(1)
