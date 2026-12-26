def last_items(items: list[int], n: int) -> list[int]:
    """The n last items of the list."""
    return items[len(items) - n + 1 :]
