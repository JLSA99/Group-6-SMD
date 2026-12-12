"""Signed-in Home: a greeting by local time and one status line from data Home already loads."""

import re


def _home(client):
    return client.get("/static/js/pages/home.js").text


# The greeting is the page title, escaped, with the hours from the brief.
def test_greeting_is_the_escaped_page_title(client):
    js = _home(client)
    assert '<h1 class="page-title">${escapeHTML(greeting())}</h1>' in js
    assert 'h >= 5 && h < 12 ? "Good morning"' in js
    assert 'h >= 12 && h < 18 ? "Good afternoon"' in js
    assert '"Good evening"' in js


# The status line asks for nothing new: each endpoint it reads is requested once in the file.
def test_status_line_reuses_the_blocks_requests(client):
    js = _home(client)
    for endpoint in ("purchases/summary?", "users/alerts/triggered?", "users/alerts?"):
        assert js.count(f"getJSON(`/api/{endpoint}") == 1, endpoint


# Rules in priority order: alerts, budget, saved, spent without budget, followed, fallback.
def test_status_rules_in_priority_order(client):
    js = _home(client)
    body = js[js.index("function statusText") : js.index("let statusRun")]
    order = [
        "reached your target today.",
        "You went over your budget this month.",
        "At this pace you will go over your budget this month.",
        "this month.`;",  # You saved ...
        "Set a budget to track it.",
        "None is at your target yet.",
        "Follow a price to see when to buy.",
    ]
    places = [body.index(text) for text in order]
    assert places == sorted(places)
    assert "money(s.saved, s.currency)" in body


# The empty line keeps its height (no jump) and has no entrance animation.
def test_status_line_reserves_one_line(client):
    css = client.get("/static/css/pages.css").text
    rule = re.search(r"\.pg-status\s*\{([^}]*)\}", css).group(1)
    assert "min-height: 20px" in rule and "line-height: 20px" in rule
    assert "animation" not in rule and "transition" not in rule
