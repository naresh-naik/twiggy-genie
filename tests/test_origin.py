"""The browser must load our script through a TLS proxy while foreign sites stay blocked."""

import pytest
from fastapi.testclient import TestClient

from twiggy.main import app


@pytest.mark.parametrize(
    "origin,status",
    [
        (None, 200),
        ("http://localhost:8000", 200),
        ("https://localhost:8000", 200),  # As rewritten by the GitHub Codespaces tunnel.
        ("https://evil.example", 403),
        ("https://localhost:8000.evil.example", 403),
        ("https://localhost:9999", 403),
        ("null", 403),
    ],
)
def test_origin(origin, status):
    # Without a context manager the lifespan, and so the database, is not started.
    client = TestClient(app, base_url="http://localhost:8000")
    headers = {"Origin": origin} if origin else {}
    assert client.get("/static/app.js", headers=headers).status_code == status
