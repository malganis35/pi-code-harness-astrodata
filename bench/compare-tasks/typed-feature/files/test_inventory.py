from inventory import Item, total_value


def test_total_value() -> None:
    assert total_value([Item("nut", 2, 5), Item("bolt", None, 9)]) == 10
