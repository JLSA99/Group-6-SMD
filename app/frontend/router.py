"""Frontend shell (issue #14): serves the pages of the app.

Every page is the same small HTML file that loads one script from
app/frontend/static/js/pages/. The scripts build the page and read the data
from the /api/... endpoints of each module, so the frontend never touches the
database or another module's code.

To add a page for your module: add a script in static/js/pages/ and its name to PAGES.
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


def render(page: str) -> HTMLResponse:
    # Read on each request so template edits show without a restart (the file is tiny).
    template = PAGE_FILE.read_text(encoding="utf-8")
    return HTMLResponse(template.replace("{{page}}", page))


def make_route(page: str):
    def route() -> HTMLResponse:
        return render(page)

    return route


for path, page in PAGES.items():
    router.add_api_route(path, make_route(page), methods=["GET"], response_class=HTMLResponse)


@router.get("/product/{product_id}", response_class=HTMLResponse)
def product_page(product_id: int) -> HTMLResponse:
    if product_id < 1:
        raise HTTPException(status_code=404, detail="Product not found")
    return render("product")
