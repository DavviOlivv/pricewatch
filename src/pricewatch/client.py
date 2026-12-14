"""Asynchronous HTTP client for fetching live asset/currency quotes."""

from decimal import Decimal, InvalidOperation
from typing import Protocol

import httpx


class QuoteClientError(Exception):
    """Base exception for quote client failures."""


class PairNotFoundError(QuoteClientError):
    """Raised when the requested pair does not exist on the quote provider."""

    def __init__(self, pair: str) -> None:
        self.pair = pair
        super().__init__(f"Quote pair '{pair}' was not found by the provider.")


class QuoteProviderError(QuoteClientError):
    """Raised when the upstream quote provider fails or returns invalid data."""


class QuoteFetcher(Protocol):
    """Abstract interface for quote providers to simplify testing and swapping."""

    async def fetch_price(self, pair: str) -> Decimal:
        """Fetch the latest bid price for a currency/asset pair."""
        ...


class AwesomeAPIClient:
    """Async httpx client for AwesomeAPI (https://docs.awesomeapi.com.br/)."""

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        base_url: str = "https://economia.awesomeapi.com.br/json/last",
    ) -> None:
        self._http_client = http_client
        self._base_url = base_url.rstrip("/")

    async def fetch_price(self, pair: str) -> Decimal:
        """Fetch the current bid price for a pair such as USD-BRL or BTC-BRL."""
        normalized_pair = pair.strip().upper()
        url = f"{self._base_url}/{normalized_pair}"

        try:
            response = await self._http_client.get(url)
        except httpx.TimeoutException as exc:
            msg = f"Timed out while fetching quote for '{normalized_pair}'."
            raise QuoteProviderError(msg) from exc
        except httpx.HTTPError as exc:
            msg = f"Network error while fetching quote for '{normalized_pair}': {exc}"
            raise QuoteProviderError(msg) from exc

        if response.status_code == httpx.codes.NOT_FOUND:
            raise PairNotFoundError(normalized_pair)

        if response.is_error:
            msg = f"Quote provider returned HTTP {response.status_code} for '{normalized_pair}'."
            raise QuoteProviderError(msg)

        try:
            payload: object = response.json()
        except ValueError as exc:
            msg = f"Quote provider returned invalid JSON for '{normalized_pair}'."
            raise QuoteProviderError(msg) from exc

        if not isinstance(payload, dict):
            msg = f"Unexpected JSON payload structure for '{normalized_pair}'."
            raise QuoteProviderError(msg)

        lookup_key = normalized_pair.replace("-", "")
        quote_data = payload.get(lookup_key)
        if not isinstance(quote_data, dict):
            raise PairNotFoundError(normalized_pair)

        raw_bid = quote_data.get("bid")
        if not isinstance(raw_bid, str | int | float) or isinstance(raw_bid, bool):
            msg = f"Missing or invalid 'bid' field in quote payload for '{normalized_pair}'."
            raise QuoteProviderError(msg)

        try:
            price = Decimal(str(raw_bid))
        except InvalidOperation as exc:
            msg = f"Invalid decimal price '{raw_bid}' returned for '{normalized_pair}'."
            raise QuoteProviderError(msg) from exc

        if not price.is_finite() or price <= Decimal("0"):
            msg = f"Non-positive or non-finite price '{raw_bid}' returned for '{normalized_pair}'."
            raise QuoteProviderError(msg)

        return price
