from refund import refund


def test_refund_rounds_down() -> None:
    assert refund(999, 50) == 499
