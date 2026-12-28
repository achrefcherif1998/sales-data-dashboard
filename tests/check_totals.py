"""Compare the DAX measures in the open Power BI report with the same numbers computed in pandas.

Open dashboard/sales.pbip in Power BI Desktop, refresh, then run: python tests/check_totals.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"


def dax(query):
    with tempfile.TemporaryDirectory() as folder:
        query_file = Path(folder) / "query.dax"
        query_file.write_text(query, encoding="utf-8")
        result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                 str(ROOT / "tests" / "query_model.ps1"), "-QueryFile", str(query_file)],
                                capture_output=True, text=True)
    if result.returncode:
        sys.exit(result.stderr)
    return [{key.strip("[]").split("[")[-1]: value for key, value in row.items()} for row in json.loads(result.stdout)]


orders = pd.read_csv(CLEAN / "orders.csv", parse_dates=["order_date"])
orders = orders.merge(pd.read_csv(CLEAN / "products.csv"), on="product_id")
orders = orders.merge(pd.read_csv(CLEAN / "customers.csv")[["customer_id", "country"]], on="customer_id")
orders["revenue"] = orders["quantity"] * orders["unit_price"] * (1 - orders["discount"])
orders["cost"] = orders["quantity"] * orders["unit_cost"]
orders["year"] = orders["order_date"].dt.year
rejected = len(pd.read_csv(CLEAN / "rejected_rows.csv"))
failures = 0


def check(label, expected, actual):
    global failures
    ok = actual is not None and abs(expected - actual) <= 1e-6 * max(1, abs(expected))
    failures += not ok
    print(f"{'OK  ' if ok else 'FAIL'} {label}: pandas {expected:,.4f}  Power BI {actual}")


totals = dax('EVALUATE ROW("Revenue", [Revenue], "Margin", [Gross margin %], "Orders", [Orders], '
             '"AOV", [Average order value], "YoY", [Revenue YoY %], "Clean", [Clean rows], '
             '"Rejected", [Rejected rows], "Raw", [Raw rows])')[0]
by_year = orders.groupby("year")["revenue"].sum()
check("Revenue", orders["revenue"].sum(), totals["Revenue"])
check("Gross margin %", 1 - orders["cost"].sum() / orders["revenue"].sum(), totals["Margin"])
check("Orders", orders["order_id"].nunique(), totals["Orders"])
check("Average order value", orders["revenue"].sum() / orders["order_id"].nunique(), totals["AOV"])
check("Revenue YoY %", by_year.iloc[-1] / by_year.iloc[-2] - 1, totals["YoY"])
check("Clean rows", len(orders), totals["Clean"])
check("Rejected rows", rejected, totals["Rejected"])
check("Raw rows", len(orders) + rejected, totals["Raw"])

for label, column, field in [("year", "year", "'Date'[Year]"), ("country", "country", "Customers[country]"),
                             ("category", "category", "Products[category]")]:
    rows = dax(f'EVALUATE SUMMARIZECOLUMNS({field}, "v", [Revenue])')
    actual = {row[field.split("[")[1].rstrip("]")]: row["v"] for row in rows}
    expected = orders.groupby(column)["revenue"].sum()
    check(f"Number of {label} groups", len(expected), len(actual))
    for key, value in expected.items():
        check(f"Revenue, {key}", value, actual.get(key))

print("All totals match." if not failures else f"{failures} totals differ.")
sys.exit(1 if failures else 0)
