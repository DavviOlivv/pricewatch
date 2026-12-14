"""Shared pytest fixtures for unit and integration tests."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from pricewatch.config import Settings
from pricewatch.main import create_app


@pytest.fixture
def non_mocked_hosts() -> list[str]:
    """Allow FastAPI TestClient requests to bypass pytest-httpx interception."""
    return ["testserver"]


@pytest.fixture
def test_settings() -> Settings:
    """Isolated settings backed by an in-memory SQLite database."""
    return Settings(
        database_url="sqlite:///:memory:",
        quote_api_base_url="https://economia.awesomeapi.com.br/json/last",
        http_timeout_seconds=5.0,
    )


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    """Yield a FastAPI TestClient with lifespan initialized per test."""
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client
