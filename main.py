from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field

app = FastAPI(
    title="NaijaChop Food Ordering API",
    description="A simple REST API for managing meals and customer orders at NaijaChop.",
    version="1.0.0",
)


# Pydantic Models for Meals

class MealCreate(BaseModel):
    name: str = Field(..., min_length=2, description="Name of the meal (at least 2 characters)")
    description: str = Field(..., min_length=1, description="Short description of the meal")
    price: float = Field(..., gt=0, description="Price of the meal in Naira (must be greater than 0)")
    category: str = Field(..., min_length=1, description="Meal category e.g. local, continental, snacks, drinks")
    is_available: bool = Field(default=True, description="Whether the meal is currently available")


class MealUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, description="Updated meal name")
    description: Optional[str] = Field(default=None, min_length=1, description="Updated meal description")
    price: Optional[float] = Field(default=None, gt=0, description="Updated meal price in Naira")
    category: Optional[str] = Field(default=None, min_length=1, description="Updated meal category")
    is_available: Optional[bool] = Field(default=None, description="Updated availability status")


class MealResponse(MealCreate):
    id: int = Field(..., description="Unique identifier for the meal")


# Pydantic Models for Orders

class CustomerInfo(BaseModel):
    name: str = Field(..., min_length=1, description="Full name of the customer")
    email: EmailStr = Field(..., description="Valid email address of the customer")
    phone: str = Field(..., min_length=7, description="Phone number of the customer")


class DeliveryAddress(BaseModel):
    street: str = Field(..., min_length=1, description="Street address for delivery")
    city: str = Field(..., min_length=1, description="City for delivery")
    state: str = Field(..., min_length=1, description="State for delivery")


class OrderedMeal(BaseModel):
    meal_id: int = Field(..., gt=0, description="ID of the selected meal")
    quantity: int = Field(..., gt=0, description="Number of portions ordered (must be greater than 0)")


class OrderCreate(BaseModel):
    customer: CustomerInfo = Field(..., description="Customer details")
    delivery_address: DeliveryAddress = Field(..., description="Customer delivery address")
    items: list[OrderedMeal] = Field(..., min_length=1, description="List of meals included in the order")
    payment_method: str = Field(..., min_length=1, description="Payment method e.g. cash, bank transfer, card")


class OrderUpdate(BaseModel):
    customer: Optional[CustomerInfo] = Field(default=None, description="Updated customer details")
    delivery_address: Optional[DeliveryAddress] = Field(default=None, description="Updated delivery address")
    items: Optional[list[OrderedMeal]] = Field(default=None, min_length=1, description="Updated list of ordered meals")
    payment_method: Optional[str] = Field(default=None, min_length=1, description="Updated payment method")
    status: Optional[str] = Field(default=None, description="Order status: pending, processing, completed, or cancelled")


class OrderResponse(BaseModel):
    order_id: int = Field(..., description="Unique identifier for the order")
    customer: CustomerInfo = Field(..., description="Customer details")
    delivery_address: DeliveryAddress = Field(..., description="Customer delivery address")
    items: list[OrderedMeal] = Field(..., description="List of meals included in the order")
    total_amount: float = Field(..., description="Total cost of the order in Naira")
    payment_method: str = Field(..., description="Payment method for the order")
    status: str = Field(default="pending", description="Current status of the order")


# In-Memory Storage (Python lists and dictionaries)

meals = [
    {
        "id": 1,
        "name": "Jollof Rice & Grilled Chicken",
        "description": "Smoky Nigerian party jollof rice served with grilled chicken and fried plantain.",
        "price": 3500.0,
        "category": "local",
        "is_available": True,
    },
    {
        "id": 2,
        "name": "Pounded Yam & Egusi Soup",
        "description": "Smooth pounded yam paired with melon seed soup and assorted beef.",
        "price": 4500.0,
        "category": "local",
        "is_available": True,
    },
    {
        "id": 3,
        "name": "Ofada Rice & Ayamase Sauce",
        "description": "Local brown rice topped with spicy green pepper sauce and boiled egg.",
        "price": 4200.0,
        "category": "local",
        "is_available": True,
    },
    {
        "id": 4,
        "name": "Creamy Chicken Alfredo Pasta",
        "description": "Pasta tossed in creamy parmesan sauce with grilled chicken strips.",
        "price": 5500.0,
        "category": "continental",
        "is_available": True,
    },
    {
        "id": 5,
        "name": "Nigerian Meat Pie & Zobo Combo",
        "description": "Golden meat pie stuffed with spiced minced beef paired with chilled zobo.",
        "price": 1800.0,
        "category": "snacks",
        "is_available": True,
    },
    {
        "id": 6,
        "name": "Peppered Suya Platter",
        "description": "Flame-grilled spicy beef suya dusted with yaji spice and fresh onions.",
        "price": 3200.0,
        "category": "snacks",
        "is_available": False,
    },
]

orders = []

next_meal_id = 7
next_order_id = 1

VALID_STATUSES = ["pending", "processing", "completed", "cancelled"]


# General Endpoints

@app.get("/")
def read_root():
    return {
        "message": "Welcome to NaijaChop Food Ordering API!",
        "docs": "/docs",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "total_meals": len(meals),
        "total_orders": len(orders),
    }


# Meal Management Endpoints

@app.get("/meals", response_model=list[MealResponse])
def get_meals(
    category: Optional[str] = Query(default=None, description="Filter meals by category"),
    is_available: Optional[bool] = Query(default=None, description="Filter meals by availability"),
    search: Optional[str] = Query(default=None, description="Search meals by name"),
):
    results = meals

    if category is not None:
        results = [m for m in results if m["category"].lower() == category.lower()]

    if is_available is not None:
        results = [m for m in results if m["is_available"] == is_available]

    if search is not None:
        results = [m for m in results if search.lower() in m["name"].lower()]

    return results


@app.get("/meals/{meal_id}", response_model=MealResponse)
def get_meal(meal_id: int):
    for meal in meals:
        if meal["id"] == meal_id:
            return meal
    raise HTTPException(status_code=404, detail=f"Meal with ID {meal_id} not found")


@app.post("/meals", response_model=MealResponse, status_code=201)
def create_meal(meal: MealCreate):
    global next_meal_id
    new_meal = {
        "id": next_meal_id,
        "name": meal.name,
        "description": meal.description,
        "price": meal.price,
        "category": meal.category,
        "is_available": meal.is_available,
    }
    meals.append(new_meal)
    next_meal_id += 1
    return new_meal


@app.put("/meals/{meal_id}", response_model=MealResponse)
def update_meal(meal_id: int, meal_update: MealUpdate):
    for meal in meals:
        if meal["id"] == meal_id:
            updates = meal_update.model_dump(exclude_unset=True)
            for key, value in updates.items():
                if value is not None:
                    meal[key] = value
            return meal
    raise HTTPException(status_code=404, detail=f"Meal with ID {meal_id} not found")


@app.delete("/meals/{meal_id}")
def delete_meal(meal_id: int):
    for index, meal in enumerate(meals):
        if meal["id"] == meal_id:
            deleted_meal = meals.pop(index)
            return {
                "message": "Meal deleted successfully",
                "meal": deleted_meal,
            }
    raise HTTPException(status_code=404, detail=f"Meal with ID {meal_id} not found")


# Order Management Endpoints

@app.get("/orders", response_model=list[OrderResponse])
def get_orders(
    status: Optional[str] = Query(default=None, description="Filter orders by status"),
    customer_email: Optional[str] = Query(default=None, description="Filter orders by customer email"),
):
    results = orders

    if status is not None:
        results = [o for o in results if o["status"].lower() == status.lower()]

    if customer_email is not None:
        results = [
            o for o in results if o["customer"]["email"].lower() == customer_email.lower()
        ]

    return results


@app.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(order_id: int):
    for order in orders:
        if order["order_id"] == order_id:
            return order
    raise HTTPException(status_code=404, detail=f"Order with ID {order_id} not found")


@app.post("/orders", response_model=OrderResponse, status_code=201)
def create_order(order: OrderCreate):
    global next_order_id

    total_amount = 0.0
    for item in order.items:
        found_meal = None
        for meal in meals:
            if meal["id"] == item.meal_id:
                found_meal = meal
                break

        if found_meal is None:
            raise HTTPException(
                status_code=404,
                detail=f"Meal with ID {item.meal_id} not found",
            )

        if not found_meal["is_available"]:
            raise HTTPException(
                status_code=400,
                detail=f"Meal '{found_meal['name']}' is currently unavailable",
            )

        total_amount += found_meal["price"] * item.quantity

    new_order = {
        "order_id": next_order_id,
        "customer": order.customer.model_dump(),
        "delivery_address": order.delivery_address.model_dump(),
        "items": [item.model_dump() for item in order.items],
        "total_amount": round(total_amount, 2),
        "payment_method": order.payment_method,
        "status": "pending",
    }
    orders.append(new_order)
    next_order_id += 1
    return new_order


@app.put("/orders/{order_id}", response_model=OrderResponse)
def update_order(order_id: int, order_update: OrderUpdate):
    for order in orders:
        if order["order_id"] == order_id:
            if order_update.customer is not None:
                order["customer"] = order_update.customer.model_dump()

            if order_update.delivery_address is not None:
                order["delivery_address"] = order_update.delivery_address.model_dump()

            if order_update.items is not None:
                total_amount = 0.0
                for item in order_update.items:
                    found_meal = None
                    for meal in meals:
                        if meal["id"] == item.meal_id:
                            found_meal = meal
                            break

                    if found_meal is None:
                        raise HTTPException(
                            status_code=404,
                            detail=f"Meal with ID {item.meal_id} not found",
                        )

                    if not found_meal["is_available"]:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Meal '{found_meal['name']}' is currently unavailable",
                        )

                    total_amount += found_meal["price"] * item.quantity

                order["items"] = [item.model_dump() for item in order_update.items]
                order["total_amount"] = round(total_amount, 2)

            if order_update.payment_method is not None:
                order["payment_method"] = order_update.payment_method

            if order_update.status is not None:
                normalized_status = order_update.status.lower()
                if normalized_status not in VALID_STATUSES:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid status. Must be one of: {', '.join(VALID_STATUSES)}",
                    )
                order["status"] = normalized_status

            return order

    raise HTTPException(status_code=404, detail=f"Order with ID {order_id} not found")


@app.delete("/orders/{order_id}")
def cancel_order(order_id: int):
    for order in orders:
        if order["order_id"] == order_id:
            order["status"] = "cancelled"
            return {
                "message": "Order cancelled successfully",
                "order": order,
            }
    raise HTTPException(status_code=404, detail=f"Order with ID {order_id} not found")
