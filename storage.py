"""JSON persistence for the restaurant's three data collections."""

import json
import warnings
from pathlib import Path
from typing import Callable, TypeVar

T = TypeVar("T")


class JsonStorage:
    def __init__(self, data_directory: Path) -> None:
        self.data_directory = Path(data_directory)
        self.data_directory.mkdir(parents=True, exist_ok=True)
        self.menu_path = self.data_directory / "menu.json"
        self.orders_path = self.data_directory / "orders.json"
        self.bills_path = self.data_directory / "bills.json"

    def _load_records(self, path: Path, factory: Callable[[dict], T]) -> list[T]:
        if not path.exists():
            return []
        try:
            text = path.read_text(encoding="utf-8")
            if not text.strip():
                return []
            raw_records = json.loads(text)
            if not isinstance(raw_records, list):
                raise ValueError("The top-level JSON value must be a list.")
        except (OSError, json.JSONDecodeError, ValueError) as error:
            warnings.warn(f"Could not load {path.name}; starting with an empty list: {error}")
            return []

        records: list[T] = []
        for index, record in enumerate(raw_records, start=1):
            try:
                if not isinstance(record, dict):
                    raise ValueError("record must be a JSON object")
                records.append(factory(record))
            except (KeyError, TypeError, ValueError, ArithmeticError) as error:
                warnings.warn(f"Skipping invalid record {index} in {path.name}: {error}")
        return records

    def _save_records(self, path: Path, records: list[dict]) -> None:
        temporary_path = path.with_suffix(path.suffix + ".tmp")
        try:
            temporary_path.write_text(
                json.dumps(records, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            temporary_path.replace(path)
        except OSError as error:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise OSError(f"Could not save {path.name}: {error}") from error

    def load_menu(self, factory: Callable[[dict], T]) -> list[T]:
        return self._load_records(self.menu_path, factory)

    def load_orders(self, factory: Callable[[dict], T]) -> list[T]:
        return self._load_records(self.orders_path, factory)

    def load_bills(self) -> list[dict]:
        return self._load_records(self.bills_path, dict)

    def save_menu(self, records: list[dict]) -> None:
        self._save_records(self.menu_path, records)

    def save_orders(self, records: list[dict]) -> None:
        self._save_records(self.orders_path, records)

    def save_bills(self, records: list[dict]) -> None:
        self._save_records(self.bills_path, records)
