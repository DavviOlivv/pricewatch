"""Unit tests for AwesomeAPIClient using pytest-httpx."""

from decimal import Decimal

import httpx
import pytest
from pytest_httpx import HTTPXMock

from pricewatch.client import AwesomeAPIClient, PairNotFoundError, QuoteProviderError

BASE_URL = "https://economia.awesomeapi.com.br/json/last"


async def test_fetch_price_success(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        json={"USDBRL": {"code": "USD", "codein": "BRL", "bid": "5.4321"}},
    )

    async with httpx.AsyncClient() as http_client:
        quote_client = AwesomeAPIClient(http_client=http_client, base_url=BASE_URL)
        price = await quote_client.fetch_price(" usd-brl ")

    assert price == Decimal("5.4321")


async def test_fetch_price_404_raises_pair_not_found(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/FOO-BAR",
        status_code=404,
        json={"status": 404, "code": "CoinNotExists", "message": "moeda nao encontrada"},
    )

    async with httpx.AsyncClient() as http_client:
        quote_client = AwesomeAPIClient(http_client=http_client, base_url=BASE_URL)
        with pytest.raises(PairNotFoundError, match="FOO-BAR"):
            await quote_client.fetch_price("FOO-BAR")


async def test_fetch_price_missing_pair_key_raises_pair_not_found(
    httpx_mock: HTTPXMock,
) -> None:
    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/ETH-BRL",
        json={},
    )

    async with httpx.AsyncClient() as http_client:
        quote_client = AwesomeAPIClient(http_client=http_client, base_url=BASE_URL)
        with pytest.raises(PairNotFoundError, match="ETH-BRL"):
            await quote_client.fetch_price("ETH-BRL")


async def test_fetch_price_http_500_raises_provider_error(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        status_code=500,
    )

    async with httpx.AsyncClient() as http_client:
        quote_client = AwesomeAPIClient(http_client=http_client, base_url=BASE_URL)
        with pytest.raises(QuoteProviderError, match="HTTP 500"):
            await quote_client.fetch_price("USD-BRL")


async def test_fetch_price_timeout_raises_provider_error(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_exception(
        httpx.ReadTimeout("Request timed out"),
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
    )

    async with httpx.AsyncClient() as http_client:
        quote_client = AwesomeAPIClient(http_client=http_client, base_url=BASE_URL)
        with pytest.raises(QuoteProviderError, match="Timed out"):
            await quote_client.fetch_price("USD-BRL")


async def test_fetch_price_network_error_raises_provider_error(
    httpx_mock: HTTPXMock,
) -> None:
    httpx_mock.add_exception(
        httpx.ConnectError("Connection refused"),
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
    )

    async with httpx.AsyncClient() as http_client:
        quote_client = AwesomeAPIClient(http_client=http_client, base_url=BASE_URL)
        with pytest.raises(QuoteProviderError, match="Network error"):
            await quote_client.fetch_price("USD-BRL")


async def test_fetch_price_invalid_json_raises_provider_error(
    httpx_mock: HTTPXMock,
) -> None:
    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        text="not-json",
    )

    async with httpx.AsyncClient() as http_client:
        quote_client = AwesomeAPIClient(http_client=http_client, base_url=BASE_URL)
        with pytest.raises(QuoteProviderError, match="invalid JSON"):
            await quote_client.fetch_price("USD-BRL")


@pytest.mark.parametrize("bad_bid", ["not-a-number", "0", "-3.50", None, True])
async def test_fetch_price_invalid_bid_raises_provider_error(
    httpx_mock: HTTPXMock,
    bad_bid: object,
) -> None:
    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        json={"USDBRL": {"bid": bad_bid}},
    )

    async with httpx.AsyncClient() as http_client:
        quote_client = AwesomeAPIClient(http_client=http_client, base_url=BASE_URL)
        with pytest.raises(QuoteProviderError):
            await quote_client.fetch_price("USD-BRL")
