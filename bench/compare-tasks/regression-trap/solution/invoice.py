def tax(amount_cents: int) -> int:
    """VAT of 20 %, rounded half up to the cent."""
    return (amount_cents * 20 + 50) // 100
