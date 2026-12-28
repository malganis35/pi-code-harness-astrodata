def with_country(
    orders: list[dict[str, str]], customers: list[dict[str, str]]
) -> list[tuple[str, int]]:
    """The country and amount of each order."""
    return [
        (customer["country"], int(order["amount"]))
        for order in orders
        for customer in customers
        if customer["customer_id"] == order["customer_id"]
    ]
