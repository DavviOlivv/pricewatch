"""Shared pytest fixtures for unit and integration tests."""

from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pytest_httpx import HTTPXMock

from pricewatch.client import AwesomeAPIClient
from pricewatch.config import Settings
from pricewatch.main import create_app

QUOTE_API_BASE_URL = "https://economia.awesomeapi.com.br/json/last"

type TargetFactory = Callable[..., dict[str, Any]]
type QuoteMocker = Callable[[str, object], None]


@pytest.fixture
def non_mocked_hosts() -> list[str]:
    return ["testserver"]


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        database_url="sqlite:///:memory:",
        quote_api_base_url=QUOTE_API_BASE_URL,
        http_timeout_seconds=5.0,
    )


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(test_settings)) as test_client:
        yield test_client


@pytest.fixture
async def quote_client() -> AsyncIterator[AwesomeAPIClient]:
    async with httpx.AsyncClient() as http_client:
        yield AwesomeAPIClient(http_client=http_client, base_url=QUOTE_API_BASE_URL)


@pytest.fixture
def create_target(client: TestClient) -> TargetFactory:
    def _create(
        *,
        pair: str = "USD-BRL",
        target_price: str = "5.50",
        direction: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, object] = {"pair": pair, "target_price": target_price}
        if direction is not None:
            payload["direction"] = direction
        response = client.post("/targets", json=payload)
        assert response.status_code == 201
        result: dict[str, Any] = response.json()
        return result

    return _create


@pytest.fixture
def mock_quote(httpx_mock: HTTPXMock) -> QuoteMocker:
    def _mock(pair: str, bid: object) -> None:
        normalized = pair.strip().upper()
        httpx_mock.add_response(
            method="GET",
            url=f"{QUOTE_API_BASE_URL}/{normalized}",
            json={normalized.replace("-", ""): {"bid": bid}},
        )

    return _mock
