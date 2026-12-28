def with_country(
    orders: list[dict[str, str]], customers: list[dict[str, str]]
) -> list[tuple[str, int]]:
    """The country and amount of each order."""
    current: dict[str, str] = {}
    for customer in sorted(customers, key=lambda c: c["valid_from"]):
        current[customer["customer_id"]] = customer["country"]
    return [(current[order["customer_id"]], int(order["amount"])) for order in orders]
