"""Unit tests for AwesomeAPIClient using pytest-httpx."""

from decimal import Decimal

import httpx
import pytest
from pytest_httpx import HTTPXMock

from conftest import QUOTE_API_BASE_URL, QuoteMocker
from pricewatch.client import AwesomeAPIClient, PairNotFoundError, QuoteProviderError


async def test_fetch_price_success(
    quote_client: AwesomeAPIClient,
    mock_quote: QuoteMocker,
) -> None:
    mock_quote("USD-BRL", "5.4321")
    price = await quote_client.fetch_price(" usd-brl ")
    assert price == Decimal("5.4321")


async def test_fetch_price_404_raises_pair_not_found(
    quote_client: AwesomeAPIClient,
    httpx_mock: HTTPXMock,
) -> None:
    httpx_mock.add_response(
        method="GET",
        url=f"{QUOTE_API_BASE_URL}/FOO-BAR",
        status_code=404,
        json={"status": 404, "code": "CoinNotExists"},
    )
    with pytest.raises(PairNotFoundError, match="FOO-BAR"):
        await quote_client.fetch_price("FOO-BAR")


async def test_fetch_price_missing_pair_key_raises_pair_not_found(
    quote_client: AwesomeAPIClient,
    httpx_mock: HTTPXMock,
) -> None:
    httpx_mock.add_response(method="GET", url=f"{QUOTE_API_BASE_URL}/ETH-BRL", json={})
    with pytest.raises(PairNotFoundError, match="ETH-BRL"):
        await quote_client.fetch_price("ETH-BRL")


async def test_fetch_price_http_500_raises_provider_error(
    quote_client: AwesomeAPIClient,
    httpx_mock: HTTPXMock,
) -> None:
    httpx_mock.add_response(method="GET", url=f"{QUOTE_API_BASE_URL}/USD-BRL", status_code=500)
    with pytest.raises(QuoteProviderError, match="HTTP 500"):
        await quote_client.fetch_price("USD-BRL")


@pytest.mark.parametrize(
    ("exc", "expected_match"),
    [
        (httpx.ReadTimeout("Request timed out"), "Timed out"),
        (httpx.ConnectError("Connection refused"), "Network error"),
    ],
)
async def test_fetch_price_transport_errors_raise_provider_error(
    quote_client: AwesomeAPIClient,
    httpx_mock: HTTPXMock,
    exc: httpx.HTTPError,
    expected_match: str,
) -> None:
    httpx_mock.add_exception(exc, method="GET", url=f"{QUOTE_API_BASE_URL}/USD-BRL")
    with pytest.raises(QuoteProviderError, match=expected_match):
        await quote_client.fetch_price("USD-BRL")


async def test_fetch_price_invalid_json_raises_provider_error(
    quote_client: AwesomeAPIClient,
    httpx_mock: HTTPXMock,
) -> None:
    httpx_mock.add_response(method="GET", url=f"{QUOTE_API_BASE_URL}/USD-BRL", text="not-json")
    with pytest.raises(QuoteProviderError, match="invalid JSON"):
        await quote_client.fetch_price("USD-BRL")


@pytest.mark.parametrize("bad_bid", ["not-a-number", "0", "-3.50", None, True])
async def test_fetch_price_invalid_bid_raises_provider_error(
    quote_client: AwesomeAPIClient,
    mock_quote: QuoteMocker,
    bad_bid: object,
) -> None:
    mock_quote("USD-BRL", bad_bid)
    with pytest.raises(QuoteProviderError):
        await quote_client.fetch_price("USD-BRL")
