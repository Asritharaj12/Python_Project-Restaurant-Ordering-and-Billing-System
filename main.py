"""Application entry point."""

from pathlib import Path

from restaurant_ordering.cli import RestaurantCLI
from restaurant_ordering.restaurant import Restaurant
from restaurant_ordering.storage import JsonStorage


def main() -> None:
    project_directory = Path(__file__).resolve().parent.parent
    data_directory = project_directory / "data"
    restaurant = Restaurant(JsonStorage(data_directory))
    RestaurantCLI(restaurant).run()


if __name__ == "__main__":
    main()
