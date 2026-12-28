from rates import apply_rate


def tax(amount_cents: int) -> int:
    """VAT of 20 %, rounded half up to the cent."""
    return apply_rate(amount_cents, 20)
