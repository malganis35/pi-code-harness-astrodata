def apply_rate(amount_cents: int, rate_percent: int) -> int:
    """A share of an amount, in cents."""
    return amount_cents * rate_percent // 100
