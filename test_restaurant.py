"""Focused tests for restaurant rules and JSON persistence."""

import json
import tempfile
import unittest
import warnings
from datetime import date
from decimal import Decimal
from pathlib import Path

from restaurant_ordering import JsonStorage, MenuItem, Restaurant


class RestaurantTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.data_directory = Path(self.temporary_directory.name)
        self.restaurant = Restaurant(JsonStorage(self.data_directory))
        self.restaurant.add_menu_item(
            MenuItem("A1", "Sample Soup", "Starter", Decimal("5.00"))
        )
        self.restaurant.add_menu_item(
            MenuItem("A2", "Sample Cake", "Dessert", Decimal("4.00"))
        )

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def create_order_with_items(self):
        order = self.restaurant.create_order(takeaway=True)
        self.restaurant.add_item_to_order(order.order_id, "A1", 2)
        self.restaurant.add_item_to_order(order.order_id, "A2", 1)
        return order

    def test_multi_item_bill_total_includes_sample_tax(self) -> None:
        order = self.create_order_with_items()
        bill = self.restaurant.bill_for_order(order.order_id)
        self.assertEqual(Decimal(bill["subtotal"]), Decimal("14.00"))
        self.assertEqual(Decimal(bill["tax_amount"]), Decimal("1.12"))
        self.assertEqual(Decimal(bill["total"]), Decimal("15.12"))

    def test_unavailable_menu_item_is_rejected(self) -> None:
        self.restaurant.add_menu_item(
            MenuItem("A3", "Unavailable Special", "Main", Decimal("10"), False)
        )
        order = self.restaurant.create_order(takeaway=True)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.restaurant.add_item_to_order(order.order_id, "A3", 1)

    def test_completed_order_appears_in_daily_sales_report(self) -> None:
        order = self.create_order_with_items()
        for status in ("preparing", "ready", "completed"):
            self.restaurant.update_order_status(order.order_id, status)
        report = self.restaurant.daily_report(date.today())
        self.assertEqual(report["completed_order_count"], 1)
        self.assertEqual(report["item_sales"]["A1"]["quantity"], 2)
        self.assertEqual(report["revenue"], Decimal("15.12"))

    def test_completed_bill_can_be_retrieved_after_restart(self) -> None:
        order = self.create_order_with_items()
        for status in ("preparing", "ready", "completed"):
            self.restaurant.update_order_status(order.order_id, status)
        restarted = Restaurant(JsonStorage(self.data_directory))
        bill = restarted.retrieve_completed_bill(order.order_id)
        self.assertEqual(Decimal(bill["total"]), Decimal("15.12"))

    def test_duplicate_menu_item_id_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.restaurant.add_menu_item(
                MenuItem("A1", "Duplicate", "Main", Decimal("1"))
            )

    def test_zero_and_non_integer_quantities_are_rejected(self) -> None:
        order = self.restaurant.create_order(takeaway=True)
        for quantity in (0, -2, 1.5, True):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValueError):
                    self.restaurant.add_item_to_order(order.order_id, "A1", quantity)

    def test_missing_menu_and_order_records_raise_clear_errors(self) -> None:
        with self.assertRaisesRegex(ValueError, "was not found"):
            self.restaurant.remove_menu_item("MISSING")
        with self.assertRaisesRegex(ValueError, "was not found"):
            self.restaurant.update_order_status("MISSING", "preparing")

    def test_invalid_status_transition_is_rejected(self) -> None:
        order = self.create_order_with_items()
        with self.assertRaisesRegex(ValueError, "Invalid status transition"):
            self.restaurant.update_order_status(order.order_id, "completed")

    def test_zero_price_and_zero_tax_are_valid_boundary_values(self) -> None:
        free_restaurant = Restaurant(JsonStorage(self.data_directory / "free"), Decimal("0"))
        free_restaurant.add_menu_item(MenuItem("FREE", "Water", "Drink", Decimal("0")))
        order = free_restaurant.create_order(takeaway=True)
        free_restaurant.add_item_to_order(order.order_id, "FREE", 1)
        bill = free_restaurant.bill_for_order(order.order_id)
        self.assertEqual(Decimal(bill["total"]), Decimal("0.00"))

    def test_cancel_is_allowed_before_ready_but_not_after(self) -> None:
        early_order = self.create_order_with_items()
        self.restaurant.cancel_order(early_order.order_id)
        self.assertEqual(early_order.status, "cancelled")
        late_order = self.create_order_with_items()
        self.restaurant.update_order_status(late_order.order_id, "preparing")
        self.restaurant.update_order_status(late_order.order_id, "ready")
        with self.assertRaisesRegex(ValueError, "Only placed or preparing"):
            self.restaurant.cancel_order(late_order.order_id)

    def test_missing_empty_and_corrupted_json_are_handled(self) -> None:
        test_directory = self.data_directory / "recovery"
        test_directory.mkdir()
        storage = JsonStorage(test_directory)
        self.assertEqual(storage.load_menu(MenuItem.from_dict), [])
        storage.menu_path.write_text("   ", encoding="utf-8")
        self.assertEqual(storage.load_menu(MenuItem.from_dict), [])
        storage.menu_path.write_text("{broken", encoding="utf-8")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            self.assertEqual(storage.load_menu(MenuItem.from_dict), [])
        self.assertTrue(caught)

    def test_duplicate_ids_in_saved_data_warn_and_do_not_crash_startup(self) -> None:
        duplicate_menu = {
            "item_id": "DUPE",
            "name": "Duplicate Record",
            "category": "Test",
            "price": "1.00",
            "availability": True,
        }
        menu_path = self.data_directory / "menu.json"
        menu_path.write_text(json.dumps([duplicate_menu, duplicate_menu]), encoding="utf-8")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            restarted = Restaurant(JsonStorage(self.data_directory))
        self.assertEqual(len(restarted.menu), 1)
        self.assertTrue(any("duplicate menu item ID" in str(w.message) for w in caught))

    def test_menu_update_and_search_persist(self) -> None:
        self.restaurant.update_menu_item("A1", price=Decimal("5.50"))
        restarted = Restaurant(JsonStorage(self.data_directory))
        self.assertEqual(restarted.find_menu_item("A1").price, Decimal("5.50"))
        self.assertEqual(len(restarted.search_menu("starter")), 1)

    def test_completion_persists_order_and_separate_bill_file(self) -> None:
        order = self.create_order_with_items()
        for status in ("preparing", "ready", "completed"):
            self.restaurant.update_order_status(order.order_id, status)
        saved_orders = json.loads((self.data_directory / "orders.json").read_text())
        saved_bills = json.loads((self.data_directory / "bills.json").read_text())
        self.assertEqual(saved_orders[0]["status"], "completed")
        self.assertEqual(saved_bills[0]["order_id"], order.order_id)


if __name__ == "__main__":
    unittest.main()
