from shop.price import calc


def cart_total(lines: list[tuple[int, float]]) -> float:
    return sum(calc(q, u) for q, u in lines)
