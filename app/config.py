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
