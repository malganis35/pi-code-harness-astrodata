import sqlite3

QUERY = """
SELECT SUM(o.amount)
FROM orders o
JOIN payments p ON p.order_id = o.id
"""


def revenue(db: sqlite3.Connection) -> float:
    """Total amount of the orders that have at least one payment."""
    return db.execute(QUERY).fetchone()[0]
