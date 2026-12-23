"""Visitors must stay separate, including behind a tunnel that shares cookies."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

URL = os.getenv("BASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Requires a live test server")


def signup(city):
    client = httpx.Client(base_url=URL, timeout=30)
    account = {
        "email": secrets.token_hex(10) + "@example.invalid",
        "password": secrets.token_urlsafe(18),
        "profile": {"city": city, "diet": "veg", "budget": 500},
    }
    token = client.post("/api/signup", json=account).raise_for_status().json()["token"]
    client.headers["Authorization"] = "Bearer " + token
    return client


def test_visitors_never_share_a_session():
    people = {city: signup(city) for city in ("Pune", "Delhi", "Mumbai")}

    def visit(n):
        city = list(people)[n % 3]
        seen = people[city].get("/api/profile").json()["city"]
        return seen == city and httpx.get(URL + "/api/profile", timeout=30).status_code == 401

    with ThreadPoolExecutor(6) as pool:
        assert all(pool.map(visit, range(60)))
    for client in people.values():
        client.post("/api/logout").raise_for_status()
        assert client.get("/api/profile").status_code == 401
        client.close()
