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

import mimetypes
import re
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.exception_handlers import http_exception_handler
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

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "frame-ancestors 'none'",
}

router = APIRouter(include_in_schema=False)
# Windows' Python does not know .webp (our product pictures) and would send it as
# application/octet-stream; this keeps the right type on every machine.
mimetypes.add_type("image/webp", ".webp")
static_files = StaticFiles(directory=STATIC_DIR)


def render(status_code: int = 200) -> HTMLResponse:
    # The same file for every page: main.js picks the page script from the address.
    # Read on each request so edits show without a restart (the file is tiny).
    # The same security headers as nginx.conf, so both ways of serving the pages match.
    return HTMLResponse(
        PAGE_FILE.read_text(encoding="utf-8"), status_code=status_code, headers=SECURITY_HEADERS
    )


def page() -> HTMLResponse:
    return render()


for path in PAGES:
    router.add_api_route(path, page, methods=["GET"], response_class=HTMLResponse)


# Product ids as the app writes them: 1, 2, 3... (not 0, 007 or +7), at most 10 digits.
# The same rule as main.js and nginx.conf, so every mode shows the same page for the same address.
PRODUCT_ID = re.compile(r"[1-9][0-9]{0,9}")
MAX_ID = 2_147_483_647  # the largest id the database stores


@router.get("/product/{product_id}", response_class=HTMLResponse)
def product_page(product_id: str) -> HTMLResponse:
    if not PRODUCT_ID.fullmatch(product_id) or int(product_id) > MAX_ID:
        return render(status_code=404)  # main.js shows the "Page not found" page
    return render()


async def not_found_page(request: Request, exc):
    """Error handler (main.py): an address the app does not have gets the app's own
    "Page not found" page, with status 404.

    Everything else keeps FastAPI's usual JSON answer: errors of the /api/... routes
    (their 404 "Product not found", 405, ...) and of /static files.
    """
    path = request.url.path
    if exc.status_code != 404 or request.method != "GET" or path.startswith(("/api", "/static")):
        return await http_exception_handler(request, exc)
    return render(status_code=404)
