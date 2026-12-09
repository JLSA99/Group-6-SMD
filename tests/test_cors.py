"""CORS: the web pages, running at their own address, may call the API (including the token)."""

from app import config

WEB = "http://localhost:8080"


def preflight(client, origin, method="GET", headers="authorization,content-type"):
    """What the browser asks before a call with an Authorization header."""
    return client.options(
        "/api/users/alerts",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": headers,
        },
    )


def test_the_default_web_address_is_allowed():
    assert WEB in config.CORS_ORIGINS


def test_the_web_address_may_send_the_login_token(client):
    response = preflight(client, WEB)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == WEB
    allowed = response.headers["access-control-allow-headers"].lower()
    assert "authorization" in allowed
    assert "content-type" in allowed


def test_the_methods_the_pages_use_are_allowed(client):
    for method in ["GET", "POST", "PATCH", "DELETE"]:
        response = preflight(client, WEB, method)
        assert response.status_code == 200, method
        assert method in response.headers["access-control-allow-methods"]


def test_another_address_is_refused(client):
    response = preflight(client, "https://evil.example.com")
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_other_headers_and_methods_are_refused(client):
    assert preflight(client, WEB, headers="x-custom").status_code == 400
    assert preflight(client, WEB, method="PUT").status_code == 400


def test_a_real_call_from_the_web_address_gets_the_header_back(client):
    response = client.get("/health", headers={"Origin": WEB})
    assert response.headers["access-control-allow-origin"] == WEB


def test_cookies_are_not_allowed(client):
    # The token travels in a header, so credentials (cookies) are never needed.
    response = client.get("/health", headers={"Origin": WEB})
    assert "access-control-allow-credentials" not in response.headers
