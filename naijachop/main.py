"""NaijaChop Food Ordering REST API built with FastAPI and in-memory storage."""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware

try:
    from . import store
    from .models import (
        HealthResponse,
        MealCreate,
        MealDeleteResponse,
        MealResponse,
        MealUpdate,
        OrderCancelResponse,
        OrderCreate,
        OrderedMeal,
        OrderResponse,
        OrderStatus,
        OrderUpdate,
        WelcomeResponse,
    )
except ImportError:
    import store
    from models import (
        HealthResponse,
        MealCreate,
        MealDeleteResponse,
        MealResponse,
        MealUpdate,
        OrderCancelResponse,
        OrderCreate,
        OrderedMeal,
        OrderResponse,
        OrderStatus,
        OrderUpdate,
        WelcomeResponse,
    )

API_TITLE = "NaijaChop Food Ordering API"
API_VERSION = "1.0.0"

app = FastAPI(
    title=API_TITLE,
    description=(
        "REST API for **NaijaChop** to manage Nigerian & continental meals and "
        "customer food orders using FastAPI, Pydantic v2 validation, and in-memory storage."
    ),
    version=API_VERSION,
)

# Enable CORS so web frontends can communicate seamlessly with the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _validate_items_and_compute_total(items: list[OrderedMeal]) -> float:
    """Validate that every ordered meal exists and is available, then compute total cost."""
    if not items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="An order must contain at least one meal.",
        )

    total_amount = 0.0
    for item in items:
        meal = store.get_meal_by_id(item.meal_id)
        if meal is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Meal with ID {item.meal_id} was not found.",
            )
        if not meal["is_available"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Meal '{meal['name']}' (ID {item.meal_id}) is currently unavailable "
                    "and cannot be ordered."
                ),
            )
        total_amount += meal["price"] * item.quantity

    return round(total_amount, 2)


# ---------------------------------------------------------------------------
# A. General Endpoints
# ---------------------------------------------------------------------------


@app.get("/", response_model=WelcomeResponse, tags=["General"])
def read_root() -> WelcomeResponse:
    """Return a welcome message for the NaijaChop Food Ordering API."""
    return WelcomeResponse(
        message="Welcome to NaijaChop Food Ordering API! Fresh Nigerian & continental meals delivered fast.",
        service=API_TITLE,
        version=API_VERSION,
        docs_url="/docs",
    )


@app.get("/health", response_model=HealthResponse, tags=["General"])
def health_check() -> HealthResponse:
    """Return the current operational status of the API."""
    return HealthResponse(
        status="healthy",
        service=API_TITLE,
        meals_count=len(store.meals_db),
        orders_count=len(store.orders_db),
    )


# ---------------------------------------------------------------------------
# B. Meal Management Endpoints
# ---------------------------------------------------------------------------


@app.get("/meals", response_model=list[MealResponse], tags=["Meals"])
def list_meals(
    category: Optional[str] = Query(
        default=None,
        description="Filter meals by category (case-insensitive, e.g. local, continental, snacks).",
    ),
    is_available: Optional[bool] = Query(
        default=None,
        description="Filter meals by availability (true or false).",
    ),
    search: Optional[str] = Query(
        default=None,
        description="Search meals by name (case-insensitive substring match).",
    ),
) -> list[dict]:
    """Retrieve all meals with optional filtering by category, availability, and name search."""
    results = store.get_all_meals()

    if category is not None and category.strip():
        normalized_category = category.strip().lower()
        results = [
            meal
            for meal in results
            if meal["category"].strip().lower() == normalized_category
        ]

    if is_available is not None:
        results = [meal for meal in results if meal["is_available"] is is_available]

    if search is not None and search.strip():
        normalized_search = search.strip().lower()
        results = [
            meal for meal in results if normalized_search in meal["name"].lower()
        ]

    return results


@app.get("/meals/{meal_id}", response_model=MealResponse, tags=["Meals"])
def get_meal(meal_id: int) -> dict:
    """Retrieve a specific meal by its unique ID."""
    meal = store.get_meal_by_id(meal_id)
    if meal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Meal with ID {meal_id} was not found.",
        )
    return meal


@app.post(
    "/meals",
    response_model=MealResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Meals"],
)
def create_meal(payload: MealCreate) -> dict:
    """Add a new meal to the NaijaChop menu."""
    return store.create_meal(payload.model_dump())


@app.put("/meals/{meal_id}", response_model=MealResponse, tags=["Meals"])
def update_meal(meal_id: int, payload: MealUpdate) -> dict:
    """Update an existing meal's details."""
    updates = payload.model_dump(exclude_unset=True)
    updated_meal = store.update_meal(meal_id, updates)
    if updated_meal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Meal with ID {meal_id} was not found.",
        )
    return updated_meal


@app.delete("/meals/{meal_id}", response_model=MealDeleteResponse, tags=["Meals"])
def delete_meal(meal_id: int) -> dict:
    """Delete a meal from the menu."""
    deleted_meal = store.delete_meal(meal_id)
    if deleted_meal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Meal with ID {meal_id} was not found.",
        )
    return {
        "message": "Meal deleted successfully",
        "meal": deleted_meal,
    }


# ---------------------------------------------------------------------------
# C. Order Management Endpoints
# ---------------------------------------------------------------------------


@app.get("/orders", response_model=list[OrderResponse], tags=["Orders"])
def list_orders(
    order_status: Optional[OrderStatus] = Query(
        default=None,
        alias="status",
        description="Filter orders by current status (pending, processing, completed, cancelled).",
    ),
    customer_email: Optional[str] = Query(
        default=None,
        description="Filter orders belonging to a particular customer email (case-insensitive).",
    ),
) -> list[dict]:
    """Retrieve all customer orders with optional status and customer_email filters."""
    results = store.get_all_orders()

    if order_status is not None:
        results = [
            order for order in results if order["status"] == order_status.value
        ]

    if customer_email is not None and customer_email.strip():
        normalized_email = customer_email.strip().lower()
        results = [
            order
            for order in results
            if order["customer"]["email"].strip().lower() == normalized_email
        ]

    return results


@app.get("/orders/{order_id}", response_model=OrderResponse, tags=["Orders"])
def get_order(order_id: int) -> dict:
    """Retrieve a specific customer order by its unique ID."""
    order = store.get_order_by_id(order_id)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} was not found.",
        )
    return order


@app.post(
    "/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Orders"],
)
def create_order(payload: OrderCreate) -> dict:
    """Place a new food order with automatic meal validation and total calculation."""
    total_amount = _validate_items_and_compute_total(payload.items)

    order_record = {
        "customer": payload.customer.model_dump(),
        "delivery_address": payload.delivery_address.model_dump(),
        "items": [item.model_dump() for item in payload.items],
        "total_amount": total_amount,
        "payment_method": payload.payment_method.value,
        "status": OrderStatus.PENDING.value,
    }
    return store.create_order(order_record)


@app.put("/orders/{order_id}", response_model=OrderResponse, tags=["Orders"])
def update_order(order_id: int, payload: OrderUpdate) -> dict:
    """Update an existing order (customer info, address, items, payment method, or status)."""
    existing_order = store.get_order_by_id(order_id)
    if existing_order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} was not found.",
        )

    if existing_order["status"] == OrderStatus.CANCELLED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order with ID {order_id} is cancelled and cannot be updated.",
        )

    updates: dict = {}
    if "customer" in payload.model_fields_set and payload.customer is not None:
        updates["customer"] = payload.customer.model_dump()

    if (
        "delivery_address" in payload.model_fields_set
        and payload.delivery_address is not None
    ):
        updates["delivery_address"] = payload.delivery_address.model_dump()

    if "items" in payload.model_fields_set and payload.items is not None:
        updates["total_amount"] = _validate_items_and_compute_total(payload.items)
        updates["items"] = [item.model_dump() for item in payload.items]

    if (
        "payment_method" in payload.model_fields_set
        and payload.payment_method is not None
    ):
        updates["payment_method"] = payload.payment_method.value

    if "status" in payload.model_fields_set and payload.status is not None:
        updates["status"] = payload.status.value

    updated_order = store.update_order(order_id, updates)
    return updated_order


@app.delete("/orders/{order_id}", response_model=OrderCancelResponse, tags=["Orders"])
def cancel_order(order_id: int) -> dict:
    """Cancel an existing order by updating its status to 'cancelled'."""
    existing_order = store.get_order_by_id(order_id)
    if existing_order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} was not found.",
        )

    if existing_order["status"] == OrderStatus.CANCELLED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order with ID {order_id} is already cancelled.",
        )

    if existing_order["status"] == OrderStatus.COMPLETED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order with ID {order_id} is completed and cannot be cancelled.",
        )

    cancelled_order = store.cancel_order(order_id)
    return {
        "message": "Order cancelled successfully",
        "order": cancelled_order,
    }
