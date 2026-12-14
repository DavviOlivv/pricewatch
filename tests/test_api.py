"""Integration tests for the Pricewatch REST API endpoints."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pytest_httpx import HTTPXMock

from conftest import QUOTE_API_BASE_URL, QuoteMocker, TargetFactory


def test_healthcheck(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_list_targets(client: TestClient, create_target: TargetFactory) -> None:
    assert client.get("/targets").json() == []

    created = create_target(pair=" usd-brl ", target_price="5.50")
    assert created["id"] == 1
    assert created["pair"] == "USD-BRL"
    assert Decimal(created["target_price"]) == Decimal("5.50")
    assert created["direction"] == "below"
    assert "created_at" in created

    response = client.get("/targets")
    assert response.status_code == 200
    assert response.json() == [created]


@pytest.mark.parametrize(
    "payload",
    [
        {"pair": "USDBRL", "target_price": "5.50"},
        {"pair": "USD-USD", "target_price": "5.50"},
        {"pair": "USD-BRL", "target_price": "0"},
        {"pair": "USD-BRL", "target_price": "-1.25"},
        {"pair": "USD-BRL", "target_price": "NaN"},
        {"pair": "USD-BRL", "target_price": "5.50", "direction": "sideways"},
    ],
)
def test_create_target_validation_errors(
    client: TestClient,
    payload: dict[str, object],
) -> None:
    response = client.post("/targets", json=payload)
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("pair", "target_price", "direction", "current_bid", "expected_alert"),
    [
        ("USD-BRL", "5.50", "below", "5.42", True),
        ("USD-BRL", "5.50", "below", "5.75", False),
        ("BTC-BRL", "500000.00", "above", "505000.25", True),
        ("BTC-BRL", "500000.00", "above", "495000.00", False),
    ],
)
def test_check_target_alert_evaluation(
    client: TestClient,
    create_target: TargetFactory,
    mock_quote: QuoteMocker,
    pair: str,
    target_price: str,
    direction: str,
    current_bid: str,
    expected_alert: bool,
) -> None:
    target = create_target(pair=pair, target_price=target_price, direction=direction)
    mock_quote(pair, current_bid)

    response = client.post(f"/targets/{target['id']}/check")
    assert response.status_code == 200
    body = response.json()
    assert body["target_id"] == target["id"]
    assert body["pair"] == pair
    assert body["direction"] == direction
    assert Decimal(body["target_price"]) == Decimal(target_price)
    assert Decimal(body["current_price"]) == Decimal(current_bid)
    assert body["alert_triggered"] is expected_alert


def test_check_target_not_found(client: TestClient) -> None:
    response = client.post("/targets/999/check")
    assert response.status_code == 404
    assert "999" in response.json()["detail"]


def test_check_target_pair_not_found_from_provider(
    client: TestClient,
    create_target: TargetFactory,
    httpx_mock: HTTPXMock,
) -> None:
    target = create_target(pair="XXX-YYY", target_price="10.00")
    httpx_mock.add_response(
        method="GET",
        url=f"{QUOTE_API_BASE_URL}/XXX-YYY",
        status_code=404,
        json={"status": 404},
    )

    response = client.post(f"/targets/{target['id']}/check")
    assert response.status_code == 404
    assert "XXX-YYY" in response.json()["detail"]


def test_check_target_provider_failure_returns_502_and_does_not_persist(
    client: TestClient,
    create_target: TargetFactory,
    httpx_mock: HTTPXMock,
) -> None:
    target = create_target()
    httpx_mock.add_response(
        method="GET",
        url=f"{QUOTE_API_BASE_URL}/USD-BRL",
        status_code=503,
    )

    response = client.post(f"/targets/{target['id']}/check")
    assert response.status_code == 502
    assert client.get(f"/targets/{target['id']}/history").json() == []


def test_get_target_history_returns_checks_newest_first(
    client: TestClient,
    create_target: TargetFactory,
    mock_quote: QuoteMocker,
) -> None:
    target = create_target(pair="USD-BRL", target_price="5.50")
    mock_quote("USD-BRL", "5.65")
    mock_quote("USD-BRL", "5.45")

    assert client.post(f"/targets/{target['id']}/check").json()["alert_triggered"] is False
    assert client.post(f"/targets/{target['id']}/check").json()["alert_triggered"] is True

    response = client.get(f"/targets/{target['id']}/history")
    assert response.status_code == 200
    history = response.json()
    assert [(Decimal(item["price"]), item["alert_triggered"]) for item in history] == [
        (Decimal("5.45"), True),
        (Decimal("5.65"), False),
    ]


def test_get_target_history_not_found(client: TestClient) -> None:
    assert client.get("/targets/404/history").status_code == 404
