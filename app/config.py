"""Settings read from environment variables.

Shared job: containers and configuration (Blas G.).
Every setting has a default so the app also runs without Docker.
In Docker Compose the values come from the .env file (see .env.example).
"""

import os

# Address of the database.
# Default: a local SQLite file, so `uv run uvicorn app.main:app --reload` works
# without installing PostgreSQL. Docker Compose sets a PostgreSQL address.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./shopping_detective.db")

# Address where the modules reach each other's API (/api/...).
# Modules talk only through their API, so users asks prices for the current lowest
# price over HTTP. The app calls itself: in Docker and locally it listens on port 8000.
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

# Secret used to sign the login tokens (app/security.py). The default only exists so the app
# runs on a laptop, and it is public on GitHub: anyone could sign a token with it. So in Azure
# Container Apps (which sets CONTAINER_APP_NAME itself) the app refuses to start without its
# own long random SECRET_KEY. If the key changes, every signed-in user has to sign in again.
DEV_SECRET_KEY = "dev-only-secret-change-me-in-production"
SECRET_KEY = os.getenv("SECRET_KEY") or DEV_SECRET_KEY
if SECRET_KEY == DEV_SECRET_KEY and os.getenv("CONTAINER_APP_NAME"):
    raise RuntimeError("Set SECRET_KEY: the default one is public (see app/config.py)")

# Addresses of web pages that may call this API from another address (CORS), separated by
# commas. Needed only when the pages run apart from the API (the nginx web container):
# the default is that container on a laptop. In Azure put the address of the web app, for
# example CORS_ORIGINS=https://<web-app>.azurecontainerapps.io. When FastAPI serves the pages
# itself (same address), the browser does not use this at all.
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:8080").split(",")
    if origin.strip()
]

# Keys of the eBay Browse API, for the live prices of the stores module (Sara F.).
# They are empty on purpose: we never write keys in the code or on GitHub.
# Anyone can get them for free at https://developer.ebay.com (Developers Program,
# "Production" keyset) and put them in .env. Without them, live prices answer 503.
EBAY_CLIENT_ID = os.getenv("EBAY_CLIENT_ID", "")
EBAY_CLIENT_SECRET = os.getenv("EBAY_CLIENT_SECRET", "")
