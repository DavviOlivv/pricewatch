"""Asynchronous HTTP client for fetching live quotes from AwesomeAPI."""

from decimal import Decimal, InvalidOperation

import httpx


class QuoteClientError(Exception):
    """Base exception for quote client failures."""


class PairNotFoundError(QuoteClientError):
    def __init__(self, pair: str) -> None:
        self.pair = pair
        super().__init__(f"Quote pair '{pair}' was not found by the provider.")


class QuoteProviderError(QuoteClientError):
    """Raised when the upstream quote provider fails or returns invalid data."""


def _parse_bid_price(payload: object, pair: str) -> Decimal:
    if not isinstance(payload, dict):
        raise QuoteProviderError(f"Unexpected JSON payload structure for '{pair}'.")

    quote_data = payload.get(pair.replace("-", ""))
    if not isinstance(quote_data, dict):
        raise PairNotFoundError(pair)

    raw_bid = quote_data.get("bid")
    if isinstance(raw_bid, bool) or not isinstance(raw_bid, str | int | float):
        raise QuoteProviderError(f"Missing or invalid 'bid' field in quote payload for '{pair}'.")

    try:
        price = Decimal(str(raw_bid))
    except InvalidOperation as exc:
        raise QuoteProviderError(
            f"Invalid decimal price '{raw_bid}' returned for '{pair}'."
        ) from exc

    if not price.is_finite() or price <= Decimal("0"):
        raise QuoteProviderError(
            f"Non-positive or non-finite price '{raw_bid}' returned for '{pair}'."
        )

    return price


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
        normalized_pair = pair.strip().upper()
        url = f"{self._base_url}/{normalized_pair}"

        try:
            response = await self._http_client.get(url)
        except httpx.TimeoutException as exc:
            raise QuoteProviderError(
                f"Timed out while fetching quote for '{normalized_pair}'."
            ) from exc
        except httpx.HTTPError as exc:
            raise QuoteProviderError(
                f"Network error while fetching quote for '{normalized_pair}': {exc}"
            ) from exc

        if response.status_code == httpx.codes.NOT_FOUND:
            raise PairNotFoundError(normalized_pair)

        if response.is_error:
            raise QuoteProviderError(
                f"Quote provider returned HTTP {response.status_code} for '{normalized_pair}'."
            )

        try:
            payload: object = response.json()
        except ValueError as exc:
            raise QuoteProviderError(
                f"Quote provider returned invalid JSON for '{normalized_pair}'."
            ) from exc

        return _parse_bid_price(payload, normalized_pair)
