"""Quiet micro-interactions in the shared frontend: sheets, save check, hover and press."""

import re


def _rule(css, selector):
    """The body of the first CSS rule whose selector is exactly `selector`."""
    match = re.search(rf"(?:^|\n|\}})\s*{re.escape(selector)}\s*\{{([^}}]*)\}}", css)
    assert match is not None, selector
    return match.group(1)


# Sheets slide and fade with transform and opacity only, and wait for the close before hiding.
def test_sheet_moves_with_transform_and_opacity_only(client):
    css = client.get("/static/css/app.css").text
    for selector in (".sheet", "body.sheet-open .sheet"):
        transition = re.search(r"transition:([^;]*);", _rule(css, selector)).group(1)
        moved = {part.split()[0] for part in transition.split(",")}
        assert moved <= {"transform", "opacity", "visibility"}, moved


# "Reduce motion" also drops delays, so a closing sheet hides at once.
def test_reduced_motion_drops_delays_too(client):
    css = client.get("/static/css/app.css").text
    block = css[css.index("@media (prefers-reduced-motion: reduce)") :]
    assert "transition-delay: 0ms !important" in block[: block.index("}")]


# A form's submit button shows a check after a save that worked; the toast gets one too.
def test_save_check_is_shared(client):
    api = client.get("/static/js/api.js").text
    assert 'addEventListener(\n  "submit"' in api
    assert "e.submitter" in api
    assert "export const justSaved" in api
    css = client.get("/static/css/app.css").text
    assert "html .btn.is-saved::after" in css
    assert "justSaved()" in client.get("/static/js/shell.js").text


# Row hover tints only on devices that can hover, so a tap on a phone leaves no grey row.
def test_row_hover_only_on_hover_devices(client):
    for path, selector in (
        ("css/app.css", "a.item:hover"),
        ("css/pages.css", "a.pg-row:hover"),
        ("css/pages.css", ".pg-tile:hover::before"),
        ("css/pages.css", "a.pg-alert:hover"),
        ("css/product.css", "a.offer:hover"),
    ):
        css = client.get(f"/static/{path}").text
        at = css.index(selector)
        start = css.rfind("@media", 0, at)
        assert css.startswith("@media (hover: hover)", start), selector
        between = css[start:at]
        assert between.count("{") > between.count("}"), selector  # still inside that block
