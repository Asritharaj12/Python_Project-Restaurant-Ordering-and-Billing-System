"""Text-based user interface and input validation."""

from decimal import Decimal

from restaurant_ordering.models import MenuItem
from restaurant_ordering.restaurant import Restaurant


class RestaurantCLI:
    def __init__(self, restaurant: Restaurant) -> None:
        self.restaurant = restaurant

    def run(self) -> None:
        print("=" * 54)
        print(" Welcome to the Restaurant Ordering and Billing System")
        print(" Tax is a classroom sample value (8.0% by default).")
        print("=" * 54)
        while True:
            self._show_main_menu()
            choice = input("Choose an option: ").strip()
            if choice == "0":
                print("Goodbye!")
                return
            actions = {
                "1": self.add_menu_item,
                "2": self.view_menu,
                "3": self.search_menu,
                "4": self.update_menu_item,
                "5": self.remove_menu_item,
                "6": self.create_order,
                "7": self.add_order_items,
                "8": self.update_order_status,
                "9": self.cancel_order,
                "10": self.print_bill,
                "11": self.retrieve_bill,
                "12": self.show_daily_report,
                "13": self.show_orders,
            }
            action = actions.get(choice)
            if action is None:
                print("Error: choose a number from 0 to 13.")
                continue
            try:
                action()
            except (ValueError, OSError) as error:
                print(f"Error: {error}")

    @staticmethod
    def _show_main_menu() -> None:
        print(
            "\nMAIN MENU\n"
            "1. Add menu item\n"
            "2. View menu\n"
            "3. Search menu\n"
            "4. Update menu item\n"
            "5. Remove menu item\n"
            "6. Create dine-in/takeaway order\n"
            "7. Add items to an order\n"
            "8. Update order status\n"
            "9. Cancel order\n"
            "10. Print itemized bill\n"
            "11. Retrieve completed bill\n"
            "12. Daily sales and revenue report\n"
            "13. View orders\n"
            "0. Exit"
        )

    @staticmethod
    def _read_non_empty(prompt: str) -> str:
        value = input(prompt).strip()
        if not value:
            raise ValueError("This value cannot be empty.")
        return value

    @staticmethod
    def _read_positive_integer(prompt: str) -> int:
        value = input(prompt).strip()
        try:
            number = int(value)
        except ValueError as error:
            raise ValueError("Enter a whole number.") from error
        if number <= 0:
            raise ValueError("Enter a positive whole number.")
        return number

    def add_menu_item(self) -> None:
        item = MenuItem(
            item_id=self._read_non_empty("Item ID: "),
            name=self._read_non_empty("Name: "),
            category=self._read_non_empty("Category: "),
            price=self.restaurant.parse_price(input("Price: ")),
            availability=self._read_yes_no("Available? (y/n): "),
        )
        self.restaurant.add_menu_item(item)
        print(f"Success: added {item.name}.")

    def view_menu(self) -> None:
        if not self.restaurant.menu:
            print("The menu is empty.")
            return
        print("\nID       NAME                 CATEGORY        PRICE   AVAILABLE")
        for item in self.restaurant.menu:
            print(
                f"{item.item_id:<8} {item.name:<20} {item.category:<15} "
                f"{item.price:>7.2f}   {'Yes' if item.availability else 'No'}"
            )

    def search_menu(self) -> None:
        results = self.restaurant.search_menu(input("Search by ID, name, or category: "))
        if not results:
            print("No matching menu items.")
            return
        for item in results:
            print(f"{item.item_id}: {item.name} ({item.category}) - ${item.price:.2f}")

    def update_menu_item(self) -> None:
        item_id = self._read_non_empty("Item ID to update: ")
        item = self.restaurant.find_menu_item(item_id)
        if item is None:
            raise ValueError(f"Menu item '{item_id}' was not found.")
        name = input(f"Name [{item.name}]: ").strip() or None
        category = input(f"Category [{item.category}]: ").strip() or None
        price_text = input(f"Price [{item.price}]: ").strip()
        price = self.restaurant.parse_price(price_text) if price_text else None
        available_text = input(
            f"Available? (y/n) [{'y' if item.availability else 'n'}]: "
        ).strip().lower()
        availability = None
        if available_text:
            if available_text not in {"y", "n"}:
                raise ValueError("Enter y or n for availability.")
            availability = available_text == "y"
        updated = self.restaurant.update_menu_item(
            item_id,
            name=name,
            category=category,
            price=price,
            availability=availability,
        )
        print(f"Success: updated {updated.item_id}.")

    def remove_menu_item(self) -> None:
        item_id = self._read_non_empty("Item ID to remove: ")
        removed = self.restaurant.remove_menu_item(item_id)
        print(f"Success: removed {removed.name}.")

    def create_order(self) -> None:
        order_type = input("Order type: (1) dine-in or (2) takeaway: ").strip()
        if order_type == "1":
            order = self.restaurant.create_order(
                takeaway=False,
                table_number=self._read_positive_integer("Table number: "),
            )
        elif order_type == "2":
            order = self.restaurant.create_order(takeaway=True)
        else:
            raise ValueError("Choose 1 for dine-in or 2 for takeaway.")
        print(f"Success: created order {order.order_id} ({order.status}).")

    def add_order_items(self) -> None:
        order_id = self._read_non_empty("Order ID: ")
        order = self.restaurant.find_order(order_id)
        if order is None:
            raise ValueError(f"Order '{order_id}' was not found.")
        print("Enter a blank item ID when finished.")
        while True:
            item_id = input("Menu item ID: ").strip()
            if not item_id:
                break
            quantity = self._read_positive_integer("Quantity: ")
            self.restaurant.add_item_to_order(order_id, item_id, quantity)
            print("Success: item added.")
        print(f"Order subtotal: ${order.subtotal:.2f}; total with tax: ${order.final_total:.2f}")

    def update_order_status(self) -> None:
        order_id = self._read_non_empty("Order ID: ")
        status = self._read_non_empty("New status (preparing/ready/completed): ").lower()
        order = self.restaurant.update_order_status(order_id, status)
        print(f"Success: order {order.order_id} is now {order.status}.")

    def cancel_order(self) -> None:
        order_id = self._read_non_empty("Order ID to cancel: ")
        order = self.restaurant.cancel_order(order_id)
        print(f"Success: order {order.order_id} cancelled.")

    def print_bill(self) -> None:
        order_id = self._read_non_empty("Order ID: ")
        self._display_bill(self.restaurant.bill_for_order(order_id))

    def retrieve_bill(self) -> None:
        order_id = self._read_non_empty("Completed order ID: ")
        self._display_bill(self.restaurant.retrieve_completed_bill(order_id))

    @staticmethod
    def _display_bill(bill: dict) -> None:
        print(f"\nBILL - Order {bill['order_id']}")
        print("Type: " + ("Takeaway" if bill["takeaway"] else f"Table {bill['table_number']}"))
        print("-" * 54)
        print("Item                         Qty    Price    Line total")
        for line in bill["items"]:
            print(
                f"{line['name']:<28} {line['quantity']:>3} "
                f"${Decimal(line['item_price']):>7.2f} "
                f"${Decimal(line['line_total']):>10.2f}"
            )
        print("-" * 54)
        print(f"Subtotal: ${Decimal(bill['subtotal']):.2f}")
        print(f"Classroom sample tax ({Decimal(bill['tax_rate']):.1f}%): ${Decimal(bill['tax_amount']):.2f}")
        print(f"Total: ${Decimal(bill['total']):.2f}")

    def show_daily_report(self) -> None:
        report = self.restaurant.daily_report()
        print(f"\nDAILY REPORT - {report['date']}")
        print(f"Completed orders: {report['completed_order_count']}")
        print("Item                    Qty sold    Item sales")
        if not report["item_sales"]:
            print("No completed sales today.")
        for item_id, entry in sorted(report["item_sales"].items()):
            print(
                f"{entry['name']:<23} {entry['quantity']:>3} "
                f"${entry['sales']:.2f} ({item_id})"
            )
        print(f"Revenue including tax: ${report['revenue']:.2f}")

    def show_orders(self) -> None:
        if not self.restaurant.orders:
            print("There are no orders.")
            return
        for order in self.restaurant.orders:
            location = "Takeaway" if order.takeaway else f"Table {order.table_number}"
            print(
                f"{order.order_id}: {location}, {order.status}, "
                f"{len(order.items)} line(s), total ${order.final_total:.2f}"
            )

    @staticmethod
    def _read_yes_no(prompt: str) -> bool:
        value = input(prompt).strip().lower()
        if value not in {"y", "n"}:
            raise ValueError("Enter y or n.")
        return value == "y"
