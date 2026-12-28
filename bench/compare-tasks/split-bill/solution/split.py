def split(total_cents: int, weights: dict[str, int]) -> dict[str, int]:
    whole = sum(weights.values())
    if whole <= 0 or any(weight < 0 for weight in weights.values()):
        raise ValueError("weights")
    amount = abs(total_cents)
    shares = {name: amount * weight // whole for name, weight in weights.items()}
    order = sorted(weights, key=lambda name: (-(amount * weights[name] % whole), name))
    for name in order[: amount - sum(shares.values())]:
        shares[name] += 1
    sign = -1 if total_cents < 0 else 1
    return {name: sign * share for name, share in shares.items()}
