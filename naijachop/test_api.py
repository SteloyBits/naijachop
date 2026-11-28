"""Comprehensive automated test suite for the NaijaChop Food Ordering REST API."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

try:
    from . import store
    from .main import app
except ImportError:
    import store
    from main import app


@pytest.fixture(autouse=True)
def reset_in_memory_store() -> None:
    """Reset the in-memory meals and orders store before each test."""
    store.reset_store()


client = TestClient(app)


def _sample_order_payload(**overrides: object) -> dict:
    """Return a valid order creation payload with optional overrides."""
    payload = {
        "customer": {
            "name": "Chinedu Okafor",
            "email": "chinedu.okafor@example.com",
            "phone": "+2348031112233",
        },
        "delivery_address": {
            "street": "22 Adeola Odeku Street, Victoria Island",
            "city": "Lagos",
            "state": "Lagos State",
        },
        "items": [
            {"meal_id": 1, "quantity": 2},  # 3500 * 2 = 7000
            {"meal_id": 7, "quantity": 1},  # 1800 * 1 = 1800
        ],
        "payment_method": "bank transfer",
    }
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# A. General Endpoints & CORS
# ---------------------------------------------------------------------------


def test_welcome_endpoint() -> None:
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "NaijaChop" in data["message"]
    assert data["service"] == "NaijaChop Food Ordering API"
    assert data["docs_url"] == "/docs"


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["meals_count"] == 8
    assert data["orders_count"] == 0


def test_cors_headers_enabled() -> None:
    response = client.get("/meals", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "*"


# ---------------------------------------------------------------------------
# B. Meal Management Endpoints
# ---------------------------------------------------------------------------


def test_list_meals_seeded_and_filters() -> None:
    # All seeded meals
    res_all = client.get("/meals")
    assert res_all.status_code == 200
    all_meals = res_all.json()
    assert len(all_meals) == 8

    # Category filter (case-insensitive)
    res_local = client.get("/meals", params={"category": "LOCAL"})
    assert res_local.status_code == 200
    assert len(res_local.json()) == 4
    assert all(m["category"] == "local" for m in res_local.json())

    # Availability filter
    res_unavailable = client.get("/meals", params={"is_available": False})
    assert res_unavailable.status_code == 200
    unavailable = res_unavailable.json()
    assert len(unavailable) == 1
    assert unavailable[0]["id"] == 8
    assert unavailable[0]["is_available"] is False

    res_available = client.get("/meals", params={"is_available": True})
    assert res_available.status_code == 200
    assert len(res_available.json()) == 7

    # Search filter (case-insensitive substring)
    res_search = client.get("/meals", params={"search": "jollof"})
    assert res_search.status_code == 200
    found = res_search.json()
    assert len(found) == 1
    assert "Jollof" in found[0]["name"]

    # Combined filters
    res_combined = client.get(
        "/meals",
        params={"category": "snacks", "is_available": True, "search": "meat pie"},
    )
    assert res_combined.status_code == 200
    combined = res_combined.json()
    assert len(combined) == 1
    assert combined[0]["id"] == 7


def test_get_meal_by_id_and_404() -> None:
    res = client.get("/meals/1")
    assert res.status_code == 200
    meal = res.json()
    assert meal["id"] == 1
    assert meal["name"] == "Jollof Rice & Grilled Chicken"

    res_missing = client.get("/meals/9999")
    assert res_missing.status_code == 404
    assert "not found" in res_missing.json()["detail"].lower()


def test_create_meal_success_and_unique_ids() -> None:
    payload = {
        "name": "  Pepper Soup & Agidi  ",
        "description": "  Spicy catfish pepper soup served with wrapped agidi.  ",
        "price": 4800.5,
        "category": "local",
        "is_available": True,
    }
    res = client.post("/meals", json=payload)
    assert res.status_code == 201
    created = res.json()
    assert created["id"] == 9
    assert created["name"] == "Pepper Soup & Agidi"
    assert created["description"] == "Spicy catfish pepper soup served with wrapped agidi."
    assert created["price"] == 4800.5
    assert created["is_available"] is True

    # Delete ID 9 and create another meal -> ID must still increment uniquely (10)
    del_res = client.delete("/meals/9")
    assert del_res.status_code == 200

    res2 = client.post(
        "/meals",
        json={
            "name": "Boli & Groundnut",
            "description": "Roasted plantain served with pepper sauce and roasted peanuts.",
            "price": 1500,
            "category": "snacks",
            "is_available": False,
        },
    )
    assert res2.status_code == 201
    assert res2.json()["id"] == 10
    assert res2.json()["is_available"] is False


@pytest.mark.parametrize(
    "bad_fields",
    [
        {"name": "A"},  # fewer than 2 characters
        {"name": "   "},  # whitespace only
        {"name": " A "},  # 1 char after stripping
        {"price": 0},  # must be > 0
        {"price": -250.0},  # negative price
        {"price": True},  # bool rejected for price
        {"description": ""},  # empty description
        {"description": "   "},  # whitespace description
        {"category": "  "},  # empty category
        {"is_available": "yes"},  # strict bool rejects string
        {"is_available": "true"},  # strict bool rejects string bool
        {"is_available": 1},  # strict bool rejects int
        {"is_available": 0},  # strict bool rejects int
    ],
)
def test_create_meal_validation_errors(bad_fields: dict) -> None:
    payload = {
        "name": "Fried Rice & Turkey",
        "description": "Seasoned Nigerian fried rice with grilled turkey.",
        "price": 4000,
        "category": "local",
        "is_available": True,
    }
    payload.update(bad_fields)
    res = client.post("/meals", json=payload)
    assert res.status_code == 422


def test_update_meal_success_validation_and_404() -> None:
    # Partial update
    res = client.put("/meals/1", json={"price": 3900.0, "is_available": False})
    assert res.status_code == 200
    updated = res.json()
    assert updated["id"] == 1
    assert updated["name"] == "Jollof Rice & Grilled Chicken"
    assert updated["price"] == 3900.0
    assert updated["is_available"] is False

    # Invalid update (non-bool availability)
    bad_res = client.put("/meals/1", json={"is_available": "false"})
    assert bad_res.status_code == 422

    # Explicit null rejected
    null_res = client.put("/meals/1", json={"name": None})
    assert null_res.status_code == 422

    # Non-existent meal
    missing_res = client.put("/meals/9999", json={"price": 2500})
    assert missing_res.status_code == 404


def test_delete_meal_success_and_404() -> None:
    res = client.delete("/meals/2")
    assert res.status_code == 200
    body = res.json()
    assert body["message"] == "Meal deleted successfully"
    assert body["meal"]["id"] == 2

    # Confirm deleted
    assert client.get("/meals/2").status_code == 404

    # Deleting again returns 404
    assert client.delete("/meals/2").status_code == 404


# ---------------------------------------------------------------------------
# C. Order Management Endpoints & Business Rules
# ---------------------------------------------------------------------------


def test_create_order_success_and_total_calculation() -> None:
    res = client.post("/orders", json=_sample_order_payload())
    assert res.status_code == 201
    order = res.json()
    assert order["order_id"] == 1
    assert order["status"] == "pending"
    assert order["total_amount"] == 8800.0  # (3500 * 2) + (1800 * 1)
    assert order["payment_method"] == "bank transfer"
    assert order["customer"]["email"] == "chinedu.okafor@example.com"
    assert order["delivery_address"]["city"] == "Lagos"
    assert len(order["items"]) == 2


def test_create_order_payment_method_case_insensitive() -> None:
    res = client.post("/orders", json=_sample_order_payload(payment_method="Cash"))
    assert res.status_code == 201
    assert res.json()["payment_method"] == "cash"

    res2 = client.post(
        "/orders", json=_sample_order_payload(payment_method="Bank_Transfer")
    )
    assert res2.status_code == 201
    assert res2.json()["payment_method"] == "bank transfer"


def test_create_order_rejects_unavailable_meal() -> None:
    payload = _sample_order_payload(items=[{"meal_id": 8, "quantity": 1}])
    res = client.post("/orders", json=payload)
    assert res.status_code == 400
    assert "unavailable" in res.json()["detail"].lower()


def test_create_order_rejects_nonexistent_meal() -> None:
    payload = _sample_order_payload(items=[{"meal_id": 999, "quantity": 1}])
    res = client.post("/orders", json=payload)
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()


@pytest.mark.parametrize(
    "override",
    [
        {"items": []},  # empty order items
        {"items": [{"meal_id": 1, "quantity": 0}]},  # quantity must be > 0
        {"items": [{"meal_id": 1, "quantity": -2}]},  # negative quantity
        {"items": [{"meal_id": 1, "quantity": True}]},  # bool quantity rejected
        {"items": [{"meal_id": 0, "quantity": 1}]},  # invalid meal_id
        {
            "customer": {
                "name": "   ",
                "email": "valid@example.com",
                "phone": "08012345678",
            }
        },
        {
            "customer": {
                "name": "Ngozi Eze",
                "email": "not-an-email",
                "phone": "08012345678",
            }
        },
        {
            "customer": {
                "name": "Ngozi Eze",
                "email": "ngozi@example.com",
                "phone": " ",
            }
        },
        {
            "delivery_address": {
                "street": "",
                "city": "Abuja",
                "state": "FCT",
            }
        },
        {"payment_method": "cryptocurrency"},
    ],
)
def test_create_order_validation_errors(override: dict) -> None:
    res = client.post("/orders", json=_sample_order_payload(**override))
    assert res.status_code == 422


def test_list_orders_with_status_and_email_filters() -> None:
    # Order 1 (chinedu, pending)
    r1 = client.post("/orders", json=_sample_order_payload())
    assert r1.status_code == 201

    # Order 2 (amaka, updated to completed)
    r2 = client.post(
        "/orders",
        json=_sample_order_payload(
            customer={
                "name": "Amaka Bello",
                "email": "amaka@example.com",
                "phone": "+2348099988877",
            },
            items=[{"meal_id": 2, "quantity": 1}],
        ),
    )
    assert r2.status_code == 201
    client.put("/orders/2", json={"status": "completed"})

    # All orders
    res_all = client.get("/orders")
    assert res_all.status_code == 200
    assert len(res_all.json()) == 2

    # Filter by status
    res_completed = client.get("/orders", params={"status": "completed"})
    assert res_completed.status_code == 200
    assert len(res_completed.json()) == 1
    assert res_completed.json()[0]["order_id"] == 2

    # Filter by customer_email (case-insensitive)
    res_email = client.get(
        "/orders", params={"customer_email": "CHINEDU.OKAFOR@EXAMPLE.COM"}
    )
    assert res_email.status_code == 200
    assert len(res_email.json()) == 1
    assert res_email.json()[0]["order_id"] == 1

    # Combined filters (no match)
    res_none = client.get(
        "/orders",
        params={"status": "completed", "customer_email": "chinedu.okafor@example.com"},
    )
    assert res_none.status_code == 200
    assert res_none.json() == []


def test_get_order_by_id_and_404() -> None:
    client.post("/orders", json=_sample_order_payload())
    res = client.get("/orders/1")
    assert res.status_code == 200
    assert res.json()["order_id"] == 1

    res_missing = client.get("/orders/999")
    assert res_missing.status_code == 404


def test_update_order_recalculates_total_and_validates() -> None:
    client.post("/orders", json=_sample_order_payload())

    # Update items & status -> total_amount recalculates to 4500 * 3 = 13500
    res = client.put(
        "/orders/1",
        json={
            "items": [{"meal_id": 2, "quantity": 3}],
            "status": "processing",
            "payment_method": "card",
        },
    )
    assert res.status_code == 200
    updated = res.json()
    assert updated["total_amount"] == 13500.0
    assert updated["status"] == "processing"
    assert updated["payment_method"] == "card"

    # Attempt update with unavailable meal -> 400
    res_unavail = client.put(
        "/orders/1", json={"items": [{"meal_id": 8, "quantity": 1}]}
    )
    assert res_unavail.status_code == 400

    # Attempt update with missing meal -> 404
    res_missing_meal = client.put(
        "/orders/1", json={"items": [{"meal_id": 999, "quantity": 1}]}
    )
    assert res_missing_meal.status_code == 404

    # Attempt update with empty items -> 422
    res_empty = client.put("/orders/1", json={"items": []})
    assert res_empty.status_code == 422

    # Update non-existent order -> 404
    res_missing_order = client.put("/orders/999", json={"status": "completed"})
    assert res_missing_order.status_code == 404


def test_cancel_order_sets_status_cancelled_without_deleting() -> None:
    client.post("/orders", json=_sample_order_payload())

    res = client.delete("/orders/1")
    assert res.status_code == 200
    body = res.json()
    assert body["message"] == "Order cancelled successfully"
    assert body["order"]["order_id"] == 1
    assert body["order"]["status"] == "cancelled"

    # Order must still exist in store with status 'cancelled' (not hard-deleted)
    get_res = client.get("/orders/1")
    assert get_res.status_code == 200
    assert get_res.json()["status"] == "cancelled"

    # Appears in ?status=cancelled filter
    filter_res = client.get("/orders", params={"status": "cancelled"})
    assert filter_res.status_code == 200
    assert len(filter_res.json()) == 1
    assert filter_res.json()[0]["order_id"] == 1

    # Cancelling non-existent order returns 404
    missing_res = client.delete("/orders/999")
    assert missing_res.status_code == 404
