"""Business rules for menu management, orders, billing, and reports."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional
from uuid import uuid4
import warnings

from restaurant_ordering.models import MenuItem, Order, OrderItem
from restaurant_ordering.storage import JsonStorage


class Restaurant:
    ALLOWED_TRANSITIONS = {
        "placed": ("preparing",),
        "preparing": ("ready",),
        "ready": ("completed",),
    }

    def __init__(
        self,
        storage: JsonStorage,
        tax_rate: Decimal = Decimal("8.0"),
    ) -> None:
        self.storage = storage
        self.tax_rate = Decimal(str(tax_rate))
        if not self.tax_rate.is_finite() or self.tax_rate < 0:
            raise ValueError("Tax rate must be a non-negative number.")
        self.menu = storage.load_menu(MenuItem.from_dict)
        self.orders = storage.load_orders(Order.from_dict)
        self.bills = storage.load_bills()
        self.menu = self._keep_first_unique(self.menu, lambda item: item.item_id, "menu item")
        self.orders = self._keep_first_unique(self.orders, lambda order: order.order_id, "order")

    @staticmethod
    def _keep_first_unique(records: list, key_function, record_type: str) -> list:
        unique_records = []
        seen_ids = set()
        for record in records:
            record_id = key_function(record)
            if record_id in seen_ids:
                warnings.warn(
                    f"Skipping duplicate {record_type} ID '{record_id}' while loading data."
                )
                continue
            seen_ids.add(record_id)
            unique_records.append(record)
        return unique_records

    def _save_menu(self) -> None:
        self.storage.save_menu([item.to_dict() for item in self.menu])

    def _save_orders(self) -> None:
        self.storage.save_orders([order.to_dict() for order in self.orders])

    def _save_bills(self) -> None:
        self.storage.save_bills(self.bills)

    def add_menu_item(self, item: MenuItem) -> None:
        if self.find_menu_item(item.item_id):
            raise ValueError(f"Menu item ID '{item.item_id}' already exists.")
        self.menu.append(item)
        self._save_menu()

    def update_menu_item(
        self,
        item_id: str,
        *,
        name: Optional[str] = None,
        category: Optional[str] = None,
        price: Optional[Decimal] = None,
        availability: Optional[bool] = None,
    ) -> MenuItem:
        item = self.find_menu_item(item_id)
        if item is None:
            raise ValueError(f"Menu item '{item_id}' was not found.")
        updated = MenuItem(
            item_id=item.item_id,
            name=item.name if name is None else name,
            category=item.category if category is None else category,
            price=item.price if price is None else Decimal(str(price)),
            availability=item.availability if availability is None else availability,
        )
        index = self.menu.index(item)
        self.menu[index] = updated
        self._save_menu()
        return updated

    def remove_menu_item(self, item_id: str) -> MenuItem:
        item = self.find_menu_item(item_id)
        if item is None:
            raise ValueError(f"Menu item '{item_id}' was not found.")
        self.menu.remove(item)
        self._save_menu()
        return item

    def find_menu_item(self, item_id: str) -> Optional[MenuItem]:
        return next((item for item in self.menu if item.item_id == item_id.strip()), None)

    def search_menu(self, query: str) -> list[MenuItem]:
        search_text = query.strip().casefold()
        if not search_text:
            raise ValueError("Search text cannot be empty.")
        return [
            item
            for item in self.menu
            if search_text in item.item_id.casefold()
            or search_text in item.name.casefold()
            or search_text in item.category.casefold()
        ]

    def create_order(self, takeaway: bool, table_number: Optional[int] = None) -> Order:
        order = Order(
            order_id=uuid4().hex[:8].upper(),
            table_number=table_number,
            takeaway=takeaway,
            tax_rate=self.tax_rate,
        )
        self.orders.append(order)
        self._save_orders()
        return order

    def add_item_to_order(self, order_id: str, item_id: str, quantity: int) -> Order:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("Quantity must be a positive whole number.")
        order = self.find_order(order_id)
        if order is None:
            raise ValueError(f"Order '{order_id}' was not found.")
        if order.status != "placed":
            raise ValueError("Items can only be added while an order is placed.")
        menu_item = self.find_menu_item(item_id)
        if menu_item is None:
            raise ValueError(f"Menu item '{item_id}' was not found.")
        if not menu_item.availability:
            raise ValueError(f"'{menu_item.name}' is unavailable and cannot be ordered.")

        existing = next(
            (line for line in order.items if line.menu_item_id == menu_item.item_id),
            None,
        )
        if existing:
            existing.quantity += quantity
        else:
            order.items.append(OrderItem(menu_item.item_id, quantity, menu_item.price))
        order.recalculate_total()
        self._save_orders()
        return order

    def update_order_status(self, order_id: str, new_status: str) -> Order:
        order = self.find_order(order_id)
        if order is None:
            raise ValueError(f"Order '{order_id}' was not found.")
        if new_status not in self.ALLOWED_TRANSITIONS.get(order.status, ()):
            raise ValueError(
                f"Invalid status transition: {order.status} -> {new_status}."
            )
        if new_status == "preparing" and not order.items:
            raise ValueError("An empty order cannot be sent to preparation.")
        order.status = new_status
        if new_status == "completed":
            order.completed_at = datetime.now().isoformat(timespec="seconds")
            order.recalculate_total()
            self.bills.append(self._make_bill(order))
            self._save_bills()
        self._save_orders()
        return order

    def cancel_order(self, order_id: str) -> Order:
        order = self.find_order(order_id)
        if order is None:
            raise ValueError(f"Order '{order_id}' was not found.")
        if order.status not in {"placed", "preparing"}:
            raise ValueError("Only placed or preparing orders can be cancelled.")
        order.status = "cancelled"
        self._save_orders()
        return order

    def find_order(self, order_id: str) -> Optional[Order]:
        return next((order for order in self.orders if order.order_id == order_id.strip()), None)

    def _make_bill(self, order: Order) -> dict:
        return {
            "order_id": order.order_id,
            "completed_at": order.completed_at,
            "takeaway": order.takeaway,
            "table_number": order.table_number,
            "items": [
                {
                    "menu_item_id": line.menu_item_id,
                    "name": self._item_name(line.menu_item_id),
                    "quantity": line.quantity,
                    "item_price": str(line.item_price),
                    "line_total": str(line.line_total),
                }
                for line in order.items
            ],
            "subtotal": str(order.subtotal),
            "tax_rate": str(order.tax_rate),
            "tax_amount": str(order.tax_amount),
            "total": str(order.final_total),
        }

    def _item_name(self, item_id: str) -> str:
        item = self.find_menu_item(item_id)
        return item.name if item else f"Removed item ({item_id})"

    def get_bill(self, order_id: str) -> Optional[dict]:
        return next(
            (bill for bill in self.bills if bill.get("order_id") == order_id.strip()),
            None,
        )

    def bill_for_order(self, order_id: str) -> dict:
        order = self.find_order(order_id)
        if order is None:
            raise ValueError(f"Order '{order_id}' was not found.")
        if not order.items:
            raise ValueError("An empty order has no bill.")
        return self.get_bill(order.order_id) or self._make_bill(order)

    def daily_report(self, report_date: Optional[date] = None) -> dict:
        target_date = report_date or date.today()
        completed_orders = [
            order
            for order in self.orders
            if order.status == "completed"
            and order.completed_at
            and datetime.fromisoformat(order.completed_at).date() == target_date
        ]
        item_sales: dict[str, dict] = {}
        revenue = Decimal("0.00")
        for order in completed_orders:
            revenue += order.final_total
            for line in order.items:
                entry = item_sales.setdefault(
                    line.menu_item_id,
                    {"name": self._item_name(line.menu_item_id), "quantity": 0, "sales": Decimal("0")},
                )
                entry["quantity"] += line.quantity
                entry["sales"] += line.line_total
        return {
            "date": target_date.isoformat(),
            "completed_order_count": len(completed_orders),
            "item_sales": item_sales,
            "revenue": revenue,
        }

    def retrieve_completed_bill(self, order_id: str) -> dict:
        bill = self.get_bill(order_id)
        if bill is None:
            raise ValueError(f"No completed bill found for order '{order_id}'.")
        return bill

    @staticmethod
    def parse_price(value: str) -> Decimal:
        try:
            price = Decimal(value.strip())
        except (InvalidOperation, AttributeError) as error:
            raise ValueError("Enter a valid price, such as 12.50.") from error
        if not price.is_finite() or price < 0:
            raise ValueError("Price must be a non-negative number.")
        return price
