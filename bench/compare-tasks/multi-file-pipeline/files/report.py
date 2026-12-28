from load import read
from transform import with_country


def revenue_by_country(folder: str = "data") -> dict[str, int]:
    totals: dict[str, int] = {}
    rows = with_country(read(folder, "orders.csv"), read(folder, "customers.csv"))
    for country, amount in rows:
        totals[country] = totals.get(country, 0) + amount
    return totals


if __name__ == "__main__":
    print(revenue_by_country())
