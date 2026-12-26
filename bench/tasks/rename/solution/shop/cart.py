from shop.price import total_price


def cart_total(lines: list[tuple[int, float]]) -> float:
    return sum(total_price(q, u) for q, u in lines)
