"""Frontend shell (issue #14): serves the pages of the app.

Every page is the same static HTML file (pages/page.html). It loads static/js/config.js
(where the API is) and static/js/main.js, which picks the page script in static/js/pages/
from the address. The scripts build the page and read the data from the /api/... endpoints
of each module, so the frontend never touches the database or another module's code.

The same files also run without Python, in their own nginx container (Dockerfile and
nginx.conf in this folder), with the API at another address set by API_BASE.

To add a page for your module: add a script in static/js/pages/ and its address to PAGES
here, to PAGES in static/js/main.js and to the page list in nginx.conf.
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

FRONTEND_DIR = Path(__file__).parent
STATIC_DIR = FRONTEND_DIR / "static"
PAGE_FILE = FRONTEND_DIR / "pages" / "page.html"

# URL -> script name in static/js/pages/
PAGES = {
    "/": "home",
    "/search": "search",
    "/lists": "lists",
    "/purchases": "purchases",
    "/alerts": "alerts",
    "/stores": "stores",
    "/account": "account",
    "/architecture": "architecture",
}

router = APIRouter(include_in_schema=False)
static_files = StaticFiles(directory=STATIC_DIR)


def render() -> HTMLResponse:
    # The same file for every page: main.js picks the page script from the address.
    # Read on each request so edits show without a restart (the file is tiny).
    return HTMLResponse(PAGE_FILE.read_text(encoding="utf-8"))


for path in PAGES:
    router.add_api_route(path, render, methods=["GET"], response_class=HTMLResponse)


@router.get("/product/{product_id}", response_class=HTMLResponse)
def product_page(product_id: int) -> HTMLResponse:
    if product_id < 1:
        raise HTTPException(status_code=404, detail="Product not found")
    return render()
