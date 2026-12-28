def split(total_cents: int, weights: dict[str, int]) -> dict[str, int]:
    whole = sum(weights.values())
    return {name: round(total_cents * weight / whole) for name, weight in weights.items()}
