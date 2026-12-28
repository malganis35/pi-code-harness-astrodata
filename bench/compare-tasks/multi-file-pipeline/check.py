"""Passes (exit 0) when the task is done. Argument: the project folder."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from report import revenue_by_country

assert revenue_by_country(str(Path(sys.argv[1]) / "data")) == {"BE": 150, "FR": 70, "CH": 30}

# Other data: a fix written for these files does not count.
with tempfile.TemporaryDirectory() as folder:
    Path(folder, "orders.csv").write_text("order_id,customer_id,amount\n1,1,5\n2,2,5\n")
    Path(folder, "customers.csv").write_text(
        "customer_id,country,valid_from\n1,DE,2025-01-01\n1,IT,2023-01-01\n2,DE,2020-01-01\n"
    )
    assert revenue_by_country(folder) == {"DE": 10}
