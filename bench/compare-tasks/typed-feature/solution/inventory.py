from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    name: str
    quantity: int | None
    price_cents: int


def total_value(items: list[Item]) -> int:
    """Value of the counted stock: items of unknown quantity are left out."""
    return sum(i.quantity * i.price_cents for i in items if i.quantity is not None)


def low_stock(items: list[Item], threshold: int) -> list[str]:
    return sorted(i.name for i in items if i.quantity is not None and i.quantity < threshold)
