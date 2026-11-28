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
    assert data["meals_count"] == 10
    assert data["orders_count"] == 0


def test_cors_headers_enabled() -> None:
    response = client.get("/meals", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "*"


# ---------------------------------------------------------------------------
# B. Meal Management Endpoints
# ---------------------------------------------------------------------------


def test_list_meals_seeded_and_filters() -> None:
    # All seeded meals (4 local, 2 continental, 2 snacks, 2 drinks)
    res_all = client.get("/meals")
    assert res_all.status_code == 200
    all_meals = res_all.json()
    assert len(all_meals) == 10

    # Category filter (case-insensitive)
    res_local = client.get("/meals", params={"category": "LOCAL"})
    assert res_local.status_code == 200
    assert len(res_local.json()) == 4
    assert all(m["category"] == "local" for m in res_local.json())

    # Drinks category filter (seeded Nigerian drinks)
    res_drinks = client.get("/meals", params={"category": "drinks"})
    assert res_drinks.status_code == 200
    drinks = res_drinks.json()
    assert len(drinks) == 2
    assert {m["id"] for m in drinks} == {9, 10}

    # Availability filter
    res_unavailable = client.get("/meals", params={"is_available": False})
    assert res_unavailable.status_code == 200
    unavailable = res_unavailable.json()
    assert len(unavailable) == 1
    assert unavailable[0]["id"] == 8
    assert unavailable[0]["is_available"] is False

    res_available = client.get("/meals", params={"is_available": True})
    assert res_available.status_code == 200
    assert len(res_available.json()) == 9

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
    assert created["id"] == 11
    assert created["name"] == "Pepper Soup & Agidi"
    assert created["description"] == "Spicy catfish pepper soup served with wrapped agidi."
    assert created["price"] == 4800.5
    assert created["is_available"] is True

    # Delete ID 11 and create another meal -> ID must still increment uniquely (12)
    del_res = client.delete("/meals/11")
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
    assert res2.json()["id"] == 12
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
            "customer": {
                "name": "Ngozi Eze",
                "email": "ngozi@example.com",
                "phone": "12345",
            }
        },
        {
            "customer": {
                "name": "Ngozi Eze",
                "email": "ngozi@example.com",
                "phone": "  123456  ",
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


# ---------------------------------------------------------------------------
# D. Code Review Regression & Edge-Case Tests
# ---------------------------------------------------------------------------


def test_small_positive_prices_rounding_to_zero_rejected() -> None:
    """Prices in (0, 0.005) must return 422 and never corrupt the in-memory store."""
    post_res = client.post(
        "/meals",
        json={
            "name": "Mini Puff-Puff",
            "description": "Sweet golden fried dough bites.",
            "price": 0.001,
            "category": "snacks",
            "is_available": True,
        },
    )
    assert post_res.status_code == 422

    put_res = client.put("/meals/1", json={"price": 0.004})
    assert put_res.status_code == 422

    # Store must remain intact and serializable
    list_res = client.get("/meals")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 10
    assert list_res.json()[0]["price"] == 3500.0


def test_blank_and_whitespace_query_params_treated_as_unset() -> None:
    # Meals blank/whitespace query params
    for params in [
        {"category": ""},
        {"category": "   "},
        {"search": ""},
        {"search": "   "},
        {"category": "  ", "search": "  "},
    ]:
        res = client.get("/meals", params=params)
        assert res.status_code == 200
        assert len(res.json()) == 10

    # Orders blank/whitespace customer_email query param
    client.post("/orders", json=_sample_order_payload())
    for params in [{"customer_email": ""}, {"customer_email": "   "}]:
        res = client.get("/orders", params=params)
        assert res.status_code == 200
        assert len(res.json()) == 1


def test_empty_put_payloads_rejected_with_422() -> None:
    meal_res = client.put("/meals/1", json={})
    assert meal_res.status_code == 422

    client.post("/orders", json=_sample_order_payload())
    order_res = client.put("/orders/1", json={})
    assert order_res.status_code == 422


def test_order_lifecycle_guards_for_cancelled_and_completed() -> None:
    # Order 1: cancel once -> 200, cancel again -> 400, update -> 400
    client.post("/orders", json=_sample_order_payload())
    first_cancel = client.delete("/orders/1")
    assert first_cancel.status_code == 200

    second_cancel = client.delete("/orders/1")
    assert second_cancel.status_code == 400
    assert second_cancel.json()["detail"] == "Order with ID 1 is already cancelled."

    update_cancelled = client.put("/orders/1", json={"status": "processing"})
    assert update_cancelled.status_code == 400
    assert (
        update_cancelled.json()["detail"]
        == "Order with ID 1 is cancelled and cannot be updated."
    )

    # Order 2: complete -> cancel must fail with 400
    client.post("/orders", json=_sample_order_payload())
    complete_res = client.put("/orders/2", json={"status": "completed"})
    assert complete_res.status_code == 200

    cancel_completed = client.delete("/orders/2")
    assert cancel_completed.status_code == 400
    assert (
        cancel_completed.json()["detail"]
        == "Order with ID 2 is completed and cannot be cancelled."
    )


def test_case_insensitive_order_status_in_update_and_query() -> None:
    client.post("/orders", json=_sample_order_payload())

    # Query pending with uppercase status
    res_pending = client.get("/orders", params={"status": "PENDING"})
    assert res_pending.status_code == 200
    assert len(res_pending.json()) == 1
    assert res_pending.json()[0]["order_id"] == 1

    # Update with uppercase status
    res_update = client.put("/orders/1", json={"status": "PROCESSING"})
    assert res_update.status_code == 200
    assert res_update.json()["status"] == "processing"

    # Query with mixed-case status
    res_query = client.get("/orders", params={"status": "Processing"})
    assert res_query.status_code == 200
    assert len(res_query.json()) == 1
    assert res_query.json()[0]["order_id"] == 1


def test_duplicate_meal_ids_consolidated_in_order_create_and_update() -> None:
    # Create order with duplicate meal_id=1 entries
    payload = _sample_order_payload(
        items=[
            {"meal_id": 1, "quantity": 2},
            {"meal_id": 7, "quantity": 1},
            {"meal_id": 1, "quantity": 3},
        ]
    )
    res_create = client.post("/orders", json=payload)
    assert res_create.status_code == 201
    created = res_create.json()
    assert created["items"] == [
        {"meal_id": 1, "quantity": 5},
        {"meal_id": 7, "quantity": 1},
    ]
    assert created["total_amount"] == 19300.0  # (3500 * 5) + (1800 * 1)

    # Update order with duplicate meal_id=2 entries
    res_update = client.put(
        "/orders/1",
        json={
            "items": [
                {"meal_id": 2, "quantity": 1},
                {"meal_id": 2, "quantity": 2},
            ]
        },
    )
    assert res_update.status_code == 200
    updated = res_update.json()
    assert updated["items"] == [{"meal_id": 2, "quantity": 3}]
    assert updated["total_amount"] == 13500.0  # 4500 * 3


def test_orders_remain_readable_after_referenced_meal_is_deleted() -> None:
    # Place an order referencing meal ID 1 and meal ID 7
    create_res = client.post("/orders", json=_sample_order_payload())
    assert create_res.status_code == 201
    order_id = create_res.json()["order_id"]

    # Delete meal ID 1 from the menu
    del_res = client.delete("/meals/1")
    assert del_res.status_code == 200

    # Existing order remains readable via both GET /orders and GET /orders/{order_id}
    list_res = client.get("/orders")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert list_res.json()[0]["order_id"] == order_id
    assert list_res.json()[0]["total_amount"] == 8800.0

    get_res = client.get(f"/orders/{order_id}")
    assert get_res.status_code == 200
    assert get_res.json()["items"] == [
        {"meal_id": 1, "quantity": 2},
        {"meal_id": 7, "quantity": 1},
    ]

    # Updating non-item fields on that order still succeeds cleanly
    status_res = client.put(f"/orders/{order_id}", json={"status": "processing"})
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "processing"

