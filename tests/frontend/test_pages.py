"""The frontend shell serves every page and its static files."""

import re
from pathlib import Path

import pytest

from app.frontend.router import PAGES


@pytest.mark.parametrize("path", [*PAGES, "/product/1"])
def test_page_is_served(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<script src="/static/js/config.js"></script>' in response.text
    assert '<script type="module" src="/static/js/main.js"></script>' in response.text


# main.js picks the page script from the address: it must know the same pages as the router.
def test_main_js_knows_every_page(client):
    script = client.get("/static/js/main.js").text
    for path, page in PAGES.items():
        assert f'"{path}": "{page}"' in script


# config.js says where the API is; "" = the same address, as when FastAPI serves the pages.
def test_config_js_defaults_to_same_address(client):
    response = client.get("/static/js/config.js")
    assert response.status_code == 200
    assert 'window.API_BASE = "";' in response.text


@pytest.mark.parametrize("page", [*PAGES.values(), "product"])
def test_page_script_exists(client, page):
    response = client.get(f"/static/js/pages/{page}.js")
    assert response.status_code == 200


@pytest.mark.parametrize("path", ["css/app.css", "js/api.js", "js/shell.js", "js/prices.js"])
def test_shared_file_exists(client, path):
    assert client.get(f"/static/{path}").status_code == 200


# The font is served by the app itself: no page loads anything from Google Fonts.
@pytest.mark.parametrize(
    "font", ["inter-latin-wght-normal.woff2", "inter-latin-ext-wght-normal.woff2"]
)
def test_font_is_self_hosted(client, font):
    assert client.get(f"/static/fonts/{font}").status_code == 200
    assert "fonts.googleapis.com" not in client.get("/").text


# Slots: small pieces of one module inside another page, one file per owner.
@pytest.mark.parametrize(
    "slot", ["search-suggest.js", "alert-button.js", "list-button.js", "purchase-button.js"]
)
def test_slot_file_exists(client, slot):
    assert client.get(f"/static/js/slots/{slot}").status_code == 200


@pytest.mark.parametrize("product_id", ["0", "007", "+7", "abc", "100000000000000000000"])
def test_unknown_product_id_is_404(client, product_id):
    response = client.get(f"/product/{product_id}")
    assert response.status_code == 404
    assert "text/html" in response.headers["content-type"]  # the app's own page, not JSON


@pytest.mark.parametrize("path", ["/nope", "/lists/extra", "/product"])
def test_unknown_page_is_the_apps_404_page(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert "/static/js/main.js" in response.text


def test_unknown_api_address_stays_json(client):
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_static_files_are_not_hidden_by_the_404_page(client):
    assert client.get("/static/js/pages/notfound.js").status_code == 200
    assert client.get("/static/js/nope.js").status_code == 404


# The web container (nginx) serves the same pages: nginx.conf must list every page.
def test_nginx_serves_every_page():
    conf = (Path(__file__).parents[2] / "app" / "frontend" / "nginx.conf").read_text()
    pages = re.search(r"location ~ \^/\((.+?)\)/\?\$", conf).group(1).split("|")
    assert "location = / {" in conf
    assert sorted(pages) == sorted(path.lstrip("/") for path in PAGES if path != "/")


def test_api_routes_still_win(client):
    assert client.get("/health").json() == {"status": "ok"}


# The stores page (Sara F., #10) is built and reads the stores endpoints,
# including the basket cost.
def test_stores_page_reads_the_stores_api(client):
    script = client.get("/static/js/pages/stores.js").text
    assert "comingSoonPage" not in script
    assert "/api/stores/competitiveness" in script
    assert "/api/stores/basket-cost" in script


# The lists page (Susana P., baskets) is built: it reads the lists, changes and deletes them,
# and shows the cheapest basket. The "Add to list" button adds a product to a list.
def test_lists_page_reads_the_baskets_api(client):
    script = client.get("/static/js/pages/lists.js").text
    assert "comingSoonPage" not in script
    assert "/api/baskets?user_id=" in script
    assert "/cheapest?user_id=" in script
    assert "patchJSON" in script and "deleteJSON" in script


def test_add_to_list_button_saves_to_a_list(client):
    script = client.get("/static/js/slots/list-button.js").text
    assert "comingSoonSheet" not in script
    assert "/api/baskets" in script


# Security headers: the same on the FastAPI pages and in the nginx web container.
def test_pages_send_security_headers(client):
    headers = client.get("/").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in headers["content-security-policy"]


def test_nginx_sends_security_headers():
    conf = (Path(__file__).parents[2] / "app" / "frontend" / "nginx.conf").read_text()
    for header in (
        "X-Content-Type-Options",
        "Referrer-Policy",
        "X-Frame-Options",
        "frame-ancestors",
    ):
        # Once for the server, once again in the config.js block (its own add_header resets them).
        assert conf.count(header) >= 2
    assert "server_tokens off;" in conf


def test_nginx_patterns_with_braces_are_quoted():
    # nginx reads the { } of a pattern like [0-9]{0,9} as a block and does not start,
    # unless the pattern is in quotes.
    conf = (Path(__file__).parents[2] / "app" / "frontend" / "nginx.conf").read_text()
    for line in conf.splitlines():
        line = line.strip()
        if line.startswith("location ~"):
            pattern = line.removeprefix("location ~").removesuffix("{").strip()
            if "{" in pattern:
                assert pattern.startswith('"') and pattern.endswith('"'), line
