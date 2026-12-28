"""Check the generator: same files every run, and the files in data/raw contain the planted problems."""
import csv
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import generate_data  # noqa: E402

NAMES = ["orders.csv", "customers.csv", "products.csv"]


def read(name):
    with open(ROOT / "data" / "raw" / name, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


with tempfile.TemporaryDirectory() as folder:
    generate_data.main(Path(folder))
    for name in NAMES:
        fresh = (Path(folder) / name).read_bytes()
        assert fresh == (ROOT / "data" / "raw" / name).read_bytes(), f"{name} differs from data/raw"

orders, products = read("orders.csv"), read("products.csv")
known = {row["product_id"] for row in products}

assert 9_500 <= len(orders) <= 11_000, len(orders)
assert len({tuple(row.values()) for row in orders}) < len(orders), "no duplicate rows"
assert any("/" in row["order_date"] for row in orders), "no DD/MM/YYYY dates"
assert any("€" in row["unit_price"] for row in orders), "no currency signs"
assert any("," in row["unit_price"] for row in orders), "no decimal commas"
assert any(row["quantity"].startswith("-") for row in orders), "no negative quantities"
assert any(row["quantity"] == "" for row in orders), "no missing quantities"
assert any(row["channel"] != row["channel"].strip() for row in orders), "no stray spaces"
assert any(row["product_id"].strip().upper() not in known for row in orders), "no unknown products"
print("OK: files are reproducible and contain the planted problems")
