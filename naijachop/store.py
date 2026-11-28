"""Strictly in-memory data store for NaijaChop using Python lists and dictionaries.

No external database (MySQL, SQLite, MongoDB, etc.) is used anywhere in this module.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Optional

# Pre-seeded realistic Nigerian menu across local, continental, snacks, and drinks categories.
# Includes 1 unavailable meal (ID 8) to demonstrate availability filtering and order validation.
INITIAL_MEALS: list[dict[str, Any]] = [
    {
        "id": 1,
        "name": "Jollof Rice & Grilled Chicken",
        "description": "Smoky Nigerian party jollof rice served with spiced grilled chicken and sweet fried plantain.",
        "price": 3500.0,
        "category": "local",
        "is_available": True,
    },
    {
        "id": 2,
        "name": "Pounded Yam & Egusi Soup",
        "description": "Smooth pounded yam paired with rich melon seed soup cooked with assorted beef and stockfish.",
        "price": 4500.0,
        "category": "local",
        "is_available": True,
    },
    {
        "id": 3,
        "name": "Amala, Ewedu & Gbegiri",
        "description": "Soft yam flour swallow served with classic ewedu, gbegiri, and slow-braised goat meat stew.",
        "price": 3800.0,
        "category": "local",
        "is_available": True,
    },
    {
        "id": 4,
        "name": "Ofada Rice & Ayamase Sauce",
        "description": "Aromatic local brown rice topped with spicy green pepper designer stew and boiled egg.",
        "price": 4200.0,
        "category": "local",
        "is_available": True,
    },
    {
        "id": 5,
        "name": "Creamy Chicken Alfredo Pasta",
        "description": "Fettuccine pasta tossed in rich parmesan cream sauce with herb-marinated grilled chicken strips.",
        "price": 5500.0,
        "category": "continental",
        "is_available": True,
    },
    {
        "id": 6,
        "name": "Grilled Tilapia & Herb Chips",
        "description": "Whole chargrilled tilapia seasoned with lemon and herbs, served with crispy potato wedges.",
        "price": 6200.0,
        "category": "continental",
        "is_available": True,
    },
    {
        "id": 7,
        "name": "Nigerian Meat Pie & Zobo Combo",
        "description": "Flaky golden-baked pastry stuffed with spiced minced beef and potatoes, paired with chilled zobo.",
        "price": 1800.0,
        "category": "snacks",
        "is_available": True,
    },
    {
        "id": 8,
        "name": "Peppered Suya Platter",
        "description": "Flame-grilled spicy beef suya dusted with yaji spice, served with fresh red onions and tomatoes.",
        "price": 3200.0,
        "category": "snacks",
        "is_available": False,
    },
    {
        "id": 9,
        "name": "Chilled Zobo Hibiscus Drink",
        "description": "Refreshing spiced hibiscus flower drink infused with fresh ginger, cloves, and pineapple juice.",
        "price": 1200.0,
        "category": "drinks",
        "is_available": True,
    },
    {
        "id": 10,
        "name": "Lagos Classic Chapman Cocktail",
        "description": "Sparkling Nigerian citrus mocktail blended with cucumber, orange slices, grenadine, and bitters.",
        "price": 2000.0,
        "category": "drinks",
        "is_available": True,
    },
]

# In-memory storage containers (Python lists of dictionaries)
meals_db: list[dict[str, Any]] = []
orders_db: list[dict[str, Any]] = []

_next_meal_id: int = 1
_next_order_id: int = 1


def reset_store() -> None:
    """Reset the in-memory meals and orders lists back to the initial seeded state."""
    global _next_meal_id, _next_order_id
    meals_db.clear()
    meals_db.extend(deepcopy(INITIAL_MEALS))
    orders_db.clear()
    _next_meal_id = max((meal["id"] for meal in meals_db), default=0) + 1
    _next_order_id = 1


# ---------------------------------------------------------------------------
# Meal Store Operations
# ---------------------------------------------------------------------------


def get_all_meals() -> list[dict[str, Any]]:
    """Return a copy of all meals currently stored in memory."""
    return deepcopy(meals_db)


def get_meal_by_id(meal_id: int) -> Optional[dict[str, Any]]:
    """Find and return a single meal dictionary by its unique ID, or None."""
    for meal in meals_db:
        if meal["id"] == meal_id:
            return deepcopy(meal)
    return None


def create_meal(meal_data: dict[str, Any]) -> dict[str, Any]:
    """Add a new meal dictionary with a unique auto-incrementing ID."""
    global _next_meal_id
    new_meal: dict[str, Any] = {
        "id": _next_meal_id,
        "name": meal_data["name"],
        "description": meal_data["description"],
        "price": meal_data["price"],
        "category": meal_data["category"],
        "is_available": meal_data["is_available"],
    }
    _next_meal_id += 1
    meals_db.append(new_meal)
    return deepcopy(new_meal)


def update_meal(meal_id: int, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Update an existing meal dictionary in place and return the updated copy."""
    for meal in meals_db:
        if meal["id"] == meal_id:
            for key, value in updates.items():
                if key != "id":
                    meal[key] = value
            return deepcopy(meal)
    return None


def delete_meal(meal_id: int) -> Optional[dict[str, Any]]:
    """Remove a meal dictionary from memory and return the deleted meal, or None."""
    for index, meal in enumerate(meals_db):
        if meal["id"] == meal_id:
            deleted_meal = meals_db.pop(index)
            return deepcopy(deleted_meal)
    return None


# ---------------------------------------------------------------------------
# Order Store Operations
# ---------------------------------------------------------------------------


def get_all_orders() -> list[dict[str, Any]]:
    """Return a copy of all orders currently stored in memory."""
    return deepcopy(orders_db)


def get_order_by_id(order_id: int) -> Optional[dict[str, Any]]:
    """Find and return a single order dictionary by its unique order_id, or None."""
    for order in orders_db:
        if order["order_id"] == order_id:
            return deepcopy(order)
    return None


def create_order(order_data: dict[str, Any]) -> dict[str, Any]:
    """Add a new order dictionary with a unique auto-incrementing order_id."""
    global _next_order_id
    new_order: dict[str, Any] = {
        "order_id": _next_order_id,
        "customer": deepcopy(order_data["customer"]),
        "delivery_address": deepcopy(order_data["delivery_address"]),
        "items": deepcopy(order_data["items"]),
        "total_amount": order_data["total_amount"],
        "payment_method": order_data["payment_method"],
        "status": order_data["status"],
    }
    _next_order_id += 1
    orders_db.append(new_order)
    return deepcopy(new_order)


def update_order(order_id: int, updates: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Update an existing order dictionary in place and return the updated copy."""
    for order in orders_db:
        if order["order_id"] == order_id:
            for key, value in updates.items():
                if key != "order_id":
                    order[key] = deepcopy(value)
            return deepcopy(order)
    return None


def cancel_order(order_id: int) -> Optional[dict[str, Any]]:
    """Cancel an existing order by setting its status to 'cancelled'."""
    for order in orders_db:
        if order["order_id"] == order_id:
            order["status"] = "cancelled"
            return deepcopy(order)
    return None


# Initialize in-memory store with pre-seeded Nigerian meals on module import
reset_store()
