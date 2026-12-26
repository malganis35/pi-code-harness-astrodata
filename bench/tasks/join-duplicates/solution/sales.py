import sqlite3

QUERY = """
SELECT SUM(o.amount)
FROM orders o
WHERE o.id IN (SELECT order_id FROM payments)
"""


def revenue(db: sqlite3.Connection) -> float:
    """Total amount of the orders that have at least one payment."""
    return db.execute(QUERY).fetchone()[0]
