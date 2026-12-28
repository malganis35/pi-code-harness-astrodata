from invoice import tax


def test_tax_rounds_half_up() -> None:
    assert tax(1003) == 201
