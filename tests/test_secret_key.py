"""The public default SECRET_KEY is refused in Azure Container Apps (app/config.py)."""

import os
import subprocess
import sys

import pytest

DEFAULT = "dev-only-secret-change-me-in-production"


def start(**settings):
    """Import the settings in a new Python process, with only these two variables changed."""
    env = {k: v for k, v in os.environ.items() if k not in ("SECRET_KEY", "CONTAINER_APP_NAME")}
    command = [sys.executable, "-c", "import app.config"]
    return subprocess.run(command, env=env | settings, capture_output=True, text=True)


@pytest.mark.parametrize("key", [{}, {"SECRET_KEY": ""}, {"SECRET_KEY": DEFAULT}])
def test_azure_needs_its_own_key(key):
    result = start(CONTAINER_APP_NAME="shopping-api", **key)
    assert result.returncode != 0
    assert "Set SECRET_KEY" in result.stderr


def test_azure_with_its_own_key_starts():
    assert start(CONTAINER_APP_NAME="shopping-api", SECRET_KEY="a-long-random-key").returncode == 0


def test_a_laptop_starts_with_the_default():
    assert start().returncode == 0
