from rates import apply_rate


def refund(amount_cents: int, percent: int) -> int:
    """Rounded down: never give back more than the share."""
    return apply_rate(amount_cents, percent)
