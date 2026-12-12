"""Data models for menu items, order line items, and orders."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Optional


@dataclass
class MenuItem:
    item_id: str
    name: str
    category: str
    price: Decimal
    availability: bool = True

    def __post_init__(self) -> None:
        self.item_id = self.item_id.strip()
        self.name = self.name.strip()
        self.category = self.category.strip()
        self.price = Decimal(str(self.price))
        if not self.item_id or not self.name or not self.category:
            raise ValueError("Item ID, name, and category cannot be empty.")
        if not self.price.is_finite() or self.price < 0:
            raise ValueError("Price must be a non-negative number.")
        if not isinstance(self.availability, bool):
            raise ValueError("Availability must be true or false.")

    def to_dict(self) -> dict:
        return {
            "item_id": self.item_id,
            "name": self.name,
            "category": self.category,
            "price": str(self.price),
            "availability": self.availability,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MenuItem":
        return cls(
            item_id=data["item_id"],
            name=data["name"],
            category=data["category"],
            price=Decimal(str(data["price"])),
            availability=data.get("availability", True),
        )


@dataclass
class OrderItem:
    menu_item_id: str
    quantity: int
    item_price: Decimal

    def __post_init__(self) -> None:
        self.menu_item_id = self.menu_item_id.strip()
        self.item_price = Decimal(str(self.item_price))
        if not self.menu_item_id:
            raise ValueError("Menu item ID cannot be empty.")
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, int):
            raise ValueError("Quantity must be a positive whole number.")
        if self.quantity <= 0:
            raise ValueError("Quantity must be a positive whole number.")
        if not self.item_price.is_finite() or self.item_price < 0:
            raise ValueError("Item price must be a non-negative number.")

    @property
    def line_total(self) -> Decimal:
        return self.item_price * self.quantity

    def to_dict(self) -> dict:
        return {
            "menu_item_id": self.menu_item_id,
            "quantity": self.quantity,
            "item_price": str(self.item_price),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "OrderItem":
        return cls(
            menu_item_id=data["menu_item_id"],
            quantity=data["quantity"],
            item_price=Decimal(str(data["item_price"])),
        )


@dataclass
class Order:
    order_id: str
    table_number: Optional[int]
    takeaway: bool
    items: list[OrderItem] = field(default_factory=list)
    status: str = "placed"
    total: Decimal = Decimal("0.00")
    tax_rate: Decimal = Decimal("8.0")
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    completed_at: Optional[str] = None

    def __post_init__(self) -> None:
        self.order_id = self.order_id.strip()
        self.total = Decimal(str(self.total))
        self.tax_rate = Decimal(str(self.tax_rate))
        if not self.order_id:
            raise ValueError("Order ID cannot be empty.")
        if self.takeaway and self.table_number is not None:
            raise ValueError("A takeaway order cannot have a table number.")
        if not self.takeaway and (
            isinstance(self.table_number, bool)
            or not isinstance(self.table_number, int)
            or self.table_number <= 0
        ):
            raise ValueError("A dine-in order needs a positive table number.")
        if self.status not in {"placed", "preparing", "ready", "completed", "cancelled"}:
            raise ValueError("Order status is not recognized.")
        if not self.total.is_finite() or self.total < 0:
            raise ValueError("Order total must be a non-negative number.")
        if not self.tax_rate.is_finite() or self.tax_rate < 0:
            raise ValueError("Tax rate must be a non-negative number.")

    @property
    def subtotal(self) -> Decimal:
        return sum((item.line_total for item in self.items), Decimal("0.00"))

    @property
    def tax_amount(self) -> Decimal:
        return (self.subtotal * self.tax_rate / Decimal("100")).quantize(Decimal("0.01"))

    @property
    def final_total(self) -> Decimal:
        return self.subtotal + self.tax_amount

    def recalculate_total(self) -> None:
        self.total = self.final_total

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "table_number": self.table_number,
            "takeaway": self.takeaway,
            "items": [item.to_dict() for item in self.items],
            "status": self.status,
            "total": str(self.total),
            "tax_rate": str(self.tax_rate),
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Order":
        return cls(
            order_id=data["order_id"],
            table_number=data.get("table_number"),
            takeaway=data["takeaway"],
            items=[OrderItem.from_dict(item) for item in data.get("items", [])],
            status=data.get("status", "placed"),
            total=Decimal(str(data.get("total", "0"))),
            tax_rate=Decimal(str(data.get("tax_rate", "8.0"))),
            created_at=data.get("created_at", datetime.now().isoformat(timespec="seconds")),
            completed_at=data.get("completed_at"),
        )
