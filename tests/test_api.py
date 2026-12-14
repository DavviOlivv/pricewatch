"""Integration tests for the Pricewatch REST API endpoints."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pytest_httpx import HTTPXMock

BASE_URL = "https://economia.awesomeapi.com.br/json/last"


def test_healthcheck(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_list_targets(client: TestClient) -> None:
    empty_response = client.get("/targets")
    assert empty_response.status_code == 200
    assert empty_response.json() == []

    create_response = client.post(
        "/targets",
        json={"pair": " usd-brl ", "target_price": "5.50"},
    )
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["id"] == 1
    assert created["pair"] == "USD-BRL"
    assert Decimal(created["target_price"]) == Decimal("5.50")
    assert created["direction"] == "below"
    assert "created_at" in created

    list_response = client.get("/targets")
    assert list_response.status_code == 200
    targets = list_response.json()
    assert len(targets) == 1
    assert targets[0]["id"] == created["id"]
    assert targets[0]["pair"] == "USD-BRL"


@pytest.mark.parametrize(
    "payload",
    [
        {"pair": "USDBRL", "target_price": "5.50"},
        {"pair": "USD-USD", "target_price": "5.50"},
        {"pair": "USD-BRL", "target_price": "0"},
        {"pair": "USD-BRL", "target_price": "-1.25"},
        {"pair": "USD-BRL", "target_price": "5.50", "direction": "sideways"},
    ],
)
def test_create_target_validation_errors(
    client: TestClient,
    payload: dict[str, object],
) -> None:
    response = client.post("/targets", json=payload)
    assert response.status_code == 422


def test_check_target_triggers_alert_below(
    client: TestClient,
    httpx_mock: HTTPXMock,
) -> None:
    target = client.post(
        "/targets",
        json={"pair": "USD-BRL", "target_price": "5.50"},
    ).json()

    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        json={"USDBRL": {"bid": "5.42"}},
    )

    response = client.post(f"/targets/{target['id']}/check")
    assert response.status_code == 200
    body = response.json()
    assert body["target_id"] == target["id"]
    assert body["pair"] == "USD-BRL"
    assert Decimal(body["target_price"]) == Decimal("5.50")
    assert Decimal(body["current_price"]) == Decimal("5.42")
    assert body["direction"] == "below"
    assert body["alert_triggered"] is True


def test_check_target_does_not_trigger_alert_below(
    client: TestClient,
    httpx_mock: HTTPXMock,
) -> None:
    target = client.post(
        "/targets",
        json={"pair": "USD-BRL", "target_price": "5.50"},
    ).json()

    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        json={"USDBRL": {"bid": "5.75"}},
    )

    response = client.post(f"/targets/{target['id']}/check")
    assert response.status_code == 200
    body = response.json()
    assert Decimal(body["current_price"]) == Decimal("5.75")
    assert body["alert_triggered"] is False


def test_check_target_above_direction(
    client: TestClient,
    httpx_mock: HTTPXMock,
) -> None:
    target = client.post(
        "/targets",
        json={"pair": "BTC-BRL", "target_price": "500000.00", "direction": "above"},
    ).json()

    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/BTC-BRL",
        json={"BTCBRL": {"bid": "505000.25"}},
    )

    response = client.post(f"/targets/{target['id']}/check")
    assert response.status_code == 200
    body = response.json()
    assert body["direction"] == "above"
    assert Decimal(body["current_price"]) == Decimal("505000.25")
    assert body["alert_triggered"] is True


def test_check_target_not_found(client: TestClient) -> None:
    response = client.post("/targets/999/check")
    assert response.status_code == 404
    assert "999" in response.json()["detail"]


def test_check_target_pair_not_found_from_provider(
    client: TestClient,
    httpx_mock: HTTPXMock,
) -> None:
    target = client.post(
        "/targets",
        json={"pair": "XXX-YYY", "target_price": "10.00"},
    ).json()

    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/XXX-YYY",
        status_code=404,
        json={"status": 404},
    )

    response = client.post(f"/targets/{target['id']}/check")
    assert response.status_code == 404
    assert "XXX-YYY" in response.json()["detail"]


def test_check_target_provider_failure_returns_502_and_does_not_persist(
    client: TestClient,
    httpx_mock: HTTPXMock,
) -> None:
    target = client.post(
        "/targets",
        json={"pair": "USD-BRL", "target_price": "5.50"},
    ).json()

    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        status_code=503,
    )

    response = client.post(f"/targets/{target['id']}/check")
    assert response.status_code == 502

    history_response = client.get(f"/targets/{target['id']}/history")
    assert history_response.status_code == 200
    assert history_response.json() == []


def test_get_target_history_returns_checks_newest_first(
    client: TestClient,
    httpx_mock: HTTPXMock,
) -> None:
    target = client.post(
        "/targets",
        json={"pair": "USD-BRL", "target_price": "5.50"},
    ).json()

    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        json={"USDBRL": {"bid": "5.65"}},
    )
    httpx_mock.add_response(
        method="GET",
        url=f"{BASE_URL}/USD-BRL",
        json={"USDBRL": {"bid": "5.45"}},
    )

    first_check = client.post(f"/targets/{target['id']}/check")
    assert first_check.status_code == 200
    assert first_check.json()["alert_triggered"] is False

    second_check = client.post(f"/targets/{target['id']}/check")
    assert second_check.status_code == 200
    assert second_check.json()["alert_triggered"] is True

    history_response = client.get(f"/targets/{target['id']}/history")
    assert history_response.status_code == 200
    history = history_response.json()
    assert len(history) == 2
    assert Decimal(history[0]["price"]) == Decimal("5.45")
    assert history[0]["alert_triggered"] is True
    assert Decimal(history[1]["price"]) == Decimal("5.65")
    assert history[1]["alert_triggered"] is False


def test_get_target_history_not_found(client: TestClient) -> None:
    response = client.get("/targets/404/history")
    assert response.status_code == 404
