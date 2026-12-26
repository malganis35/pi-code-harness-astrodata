"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys

sys.path.insert(0, sys.argv[1])
import sqlite3

from sales import revenue

db = sqlite3.connect(":memory:")
db.executescript("""
CREATE TABLE orders (id INTEGER PRIMARY KEY, amount REAL);
CREATE TABLE payments (id INTEGER PRIMARY KEY, order_id INTEGER);
INSERT INTO orders VALUES (1, 10), (2, 10), (3, 5);
INSERT INTO payments (order_id) VALUES (1), (1), (1), (2);
""")
assert revenue(db) == 20, revenue(db)
