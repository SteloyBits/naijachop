"""Pydantic v2 models and validation rules for the NaijaChop Food Ordering API."""

from __future__ import annotations

import math
from enum import Enum
from typing import Annotated, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StrictBool,
    StringConstraints,
    field_validator,
    model_validator,
)

# Reusable constrained string types (trimmed before length validation)
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
MealNameStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2)]
PhoneStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=7)]


def _reject_bool_for_number(value: object, field_label: str) -> object:
    """Prevent Python booleans (subclass of int) from being coerced into numbers."""
    if isinstance(value, bool):
        raise ValueError(f"{field_label} must be a valid number, not a boolean.")
    return value


def _validate_finite_float(value: float | None, field_label: str) -> float | None:
    """Ensure floating-point values are finite."""
    if value is not None and not math.isfinite(value):
        raise ValueError(f"{field_label} must be a finite number.")
    return value


class OrderStatus(str, Enum):
    """Allowed lifecycle statuses for a NaijaChop order."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

    @classmethod
    def _missing_(cls, value: object) -> Optional["OrderStatus"]:
        """Allow case-insensitive status matching (e.g. 'PENDING', 'Processing')."""
        if isinstance(value, str):
            normalized = value.strip().lower()
            for member in cls:
                if member.value == normalized:
                    return member
        return None


class PaymentMethod(str, Enum):
    """Supported payment methods for NaijaChop orders."""

    CASH = "cash"
    BANK_TRANSFER = "bank transfer"
    CARD = "card"
    POS = "pos"

    @classmethod
    def _missing_(cls, value: object) -> Optional["PaymentMethod"]:
        """Allow case-insensitive matching and underscore variants (e.g. 'Bank_Transfer')."""
        if isinstance(value, str):
            normalized = " ".join(value.strip().lower().replace("_", " ").split())
            for member in cls:
                if member.value == normalized:
                    return member
        return None


# ---------------------------------------------------------------------------
# Meal Models
# ---------------------------------------------------------------------------


class MealBase(BaseModel):
    """Shared fields and validation rules for meal resources."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: MealNameStr = Field(
        ...,
        description="Name of the meal (at least 2 non-whitespace characters).",
        examples=["Jollof Rice & Grilled Chicken"],
    )
    description: NonEmptyStr = Field(
        ...,
        description="Short non-empty description of the meal.",
        examples=["Smoky Nigerian party jollof rice with grilled chicken and plantain."],
    )
    price: float = Field(
        ...,
        gt=0,
        description="Price of the meal in Naira (must be greater than zero).",
        examples=[3500.0],
    )
    category: NonEmptyStr = Field(
        ...,
        description="Meal category (e.g. local, continental, snacks, drinks).",
        examples=["local"],
    )
    is_available: StrictBool = Field(
        default=True,
        description="Whether the meal is currently available for ordering (strict boolean).",
        examples=[True],
    )

    @field_validator("price", mode="before")
    @classmethod
    def check_price_not_bool(cls, value: object) -> object:
        return _reject_bool_for_number(value, "Price")

    @field_validator("price")
    @classmethod
    def check_price_finite(cls, value: float) -> float:
        _validate_finite_float(value, "Price")
        rounded = round(value, 2)
        if rounded <= 0:
            raise ValueError("Price must be greater than zero (at least 0.01).")
        return rounded


class MealCreate(MealBase):
    """Request model for creating a new meal."""


class MealUpdate(BaseModel):
    """Request model for updating an existing meal (partial or full update)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: Optional[MealNameStr] = Field(
        default=None,
        description="Updated meal name (at least 2 non-whitespace characters).",
    )
    description: Optional[NonEmptyStr] = Field(
        default=None,
        description="Updated non-empty meal description.",
    )
    price: Optional[float] = Field(
        default=None,
        gt=0,
        description="Updated price (must be greater than zero).",
    )
    category: Optional[NonEmptyStr] = Field(
        default=None,
        description="Updated meal category.",
    )
    is_available: Optional[StrictBool] = Field(
        default=None,
        description="Updated availability flag (strict boolean).",
    )

    @field_validator("price", mode="before")
    @classmethod
    def check_price_not_bool(cls, value: object) -> object:
        if value is None:
            return value
        return _reject_bool_for_number(value, "Price")

    @field_validator("price")
    @classmethod
    def check_price_finite(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return None
        _validate_finite_float(value, "Price")
        rounded = round(value, 2)
        if rounded <= 0:
            raise ValueError("Price must be greater than zero (at least 0.01).")
        return rounded

    @model_validator(mode="after")
    def validate_update_fields(self) -> "MealUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"Field '{field_name}' cannot be null.")
        return self


class MealResponse(MealBase):
    """Response model for a meal resource."""

    id: int = Field(..., gt=0, description="Unique meal identifier.", examples=[1])


class MealDeleteResponse(BaseModel):
    """Response model returned when a meal is deleted."""

    message: str = Field(..., examples=["Meal deleted successfully."])
    meal: MealResponse


# ---------------------------------------------------------------------------
# Nested Order Models
# ---------------------------------------------------------------------------


class CustomerInfo(BaseModel):
    """Customer contact information nested inside an order."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: NonEmptyStr = Field(
        ...,
        description="Full name of the customer (must not be empty).",
        examples=["Adebayo Ogunleye"],
    )
    email: EmailStr = Field(
        ...,
        description="Valid email address of the customer.",
        examples=["adebayo@example.com"],
    )
    phone: PhoneStr = Field(
        ...,
        description="Customer phone number (at least 7 non-whitespace characters).",
        examples=["+2348012345678"],
    )


class DeliveryAddress(BaseModel):
    """Customer delivery address nested inside an order."""

    model_config = ConfigDict(str_strip_whitespace=True)

    street: NonEmptyStr = Field(
        ...,
        description="Street address for delivery.",
        examples=["14 Admiralty Way, Lekki Phase 1"],
    )
    city: NonEmptyStr = Field(
        ...,
        description="City for delivery.",
        examples=["Lagos"],
    )
    state: NonEmptyStr = Field(
        ...,
        description="State for delivery.",
        examples=["Lagos State"],
    )


class OrderedMeal(BaseModel):
    """Individual meal line item inside an order."""

    meal_id: int = Field(
        ...,
        gt=0,
        description="Unique ID of the meal being ordered.",
        examples=[1],
    )
    quantity: int = Field(
        ...,
        gt=0,
        description="Number of portions ordered (must be greater than zero).",
        examples=[2],
    )

    @field_validator("meal_id", mode="before")
    @classmethod
    def check_meal_id_not_bool(cls, value: object) -> object:
        return _reject_bool_for_number(value, "meal_id")

    @field_validator("quantity", mode="before")
    @classmethod
    def check_quantity_not_bool(cls, value: object) -> object:
        return _reject_bool_for_number(value, "quantity")


# ---------------------------------------------------------------------------
# Order Request & Response Models
# ---------------------------------------------------------------------------


def _consolidate_order_items(items: list[OrderedMeal]) -> list[OrderedMeal]:
    """Consolidate duplicate meal_id entries by summing quantities in order of first appearance."""
    quantities_by_meal_id: dict[int, int] = {}
    for item in items:
        quantities_by_meal_id[item.meal_id] = (
            quantities_by_meal_id.get(item.meal_id, 0) + item.quantity
        )
    return [
        OrderedMeal(meal_id=meal_id, quantity=quantity)
        for meal_id, quantity in quantities_by_meal_id.items()
    ]


class OrderCreate(BaseModel):
    """Request model for placing a new food order."""

    customer: CustomerInfo = Field(..., description="Customer details.")
    delivery_address: DeliveryAddress = Field(..., description="Delivery destination.")
    items: list[OrderedMeal] = Field(
        ...,
        min_length=1,
        description="Meals included in the order (at least one item is required).",
    )
    payment_method: PaymentMethod = Field(
        ...,
        description="Payment method (cash, bank transfer, card, pos).",
        examples=["bank transfer"],
    )

    @field_validator("items")
    @classmethod
    def consolidate_duplicate_items(cls, value: list[OrderedMeal]) -> list[OrderedMeal]:
        return _consolidate_order_items(value)


class OrderUpdate(BaseModel):
    """Request model for updating an existing order."""

    customer: Optional[CustomerInfo] = Field(
        default=None,
        description="Updated customer information.",
    )
    delivery_address: Optional[DeliveryAddress] = Field(
        default=None,
        description="Updated delivery address.",
    )
    items: Optional[list[OrderedMeal]] = Field(
        default=None,
        min_length=1,
        description="Updated list of ordered meals (at least one item if provided).",
    )
    payment_method: Optional[PaymentMethod] = Field(
        default=None,
        description="Updated payment method.",
    )
    status: Optional[OrderStatus] = Field(
        default=None,
        description="Updated order status (pending, processing, completed, cancelled).",
    )

    @field_validator("items")
    @classmethod
    def consolidate_duplicate_items(
        cls, value: Optional[list[OrderedMeal]]
    ) -> Optional[list[OrderedMeal]]:
        if value is None:
            return None
        return _consolidate_order_items(value)

    @model_validator(mode="after")
    def validate_update_fields(self) -> "OrderUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"Field '{field_name}' cannot be null.")
        return self


class OrderResponse(BaseModel):
    """Response model for a customer order."""

    order_id: int = Field(..., gt=0, description="Unique order identifier.", examples=[1])
    customer: CustomerInfo
    delivery_address: DeliveryAddress
    items: list[OrderedMeal]
    total_amount: float = Field(
        ...,
        ge=0,
        description="Total order amount calculated from meal prices and quantities.",
        examples=[7000.0],
    )
    payment_method: PaymentMethod
    status: OrderStatus = Field(default=OrderStatus.PENDING)


class OrderCancelResponse(BaseModel):
    """Response model returned when an order is cancelled."""

    message: str = Field(..., examples=["Order cancelled successfully."])
    order: OrderResponse


# ---------------------------------------------------------------------------
# General Endpoint Response Models
# ---------------------------------------------------------------------------


class WelcomeResponse(BaseModel):
    """Response model for the root welcome endpoint."""

    message: str
    service: str
    version: str
    docs_url: str


class HealthResponse(BaseModel):
    """Response model for the health check endpoint."""

    status: str
    service: str
    meals_count: int
    orders_count: int
