"""One test per cleaning rule, then checks on the files the run actually writes."""
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import clean  # noqa: E402


def series(*values):
    return pd.Series(values, dtype=str)


class RuleTests(unittest.TestCase):
    def test_trim_upper(self):
        self.assertEqual(list(clean.trim_upper(series(" p012 "))), ["P012"])

    def test_tidy_text(self):
        self.assertEqual(list(clean.tidy_text(series("  usb HUB pro ", "ONLINE"))), ["USB Hub Pro", "Online"])

    def test_parse_dates(self):
        dates = clean.parse_dates(series("2025-03-05", "05/03/2025", "05-Mar-2025", "31/02/2025", ""))
        self.assertEqual(list(dates[:3]), [pd.Timestamp("2025-03-05")] * 3)
        self.assertTrue(dates[3:].isna().all())

    def test_parse_prices(self):
        prices = clean.parse_prices(series("12.50", "12,50", "€12.50", "12,50 €", "EUR 12,50", "1.234,50", ""))
        self.assertEqual(list(prices[:5]), [12.5] * 5)
        self.assertTrue(prices[5:].isna().all())  # ambiguous or blank: rejected, not guessed

    def test_fill_missing(self):
        self.assertEqual(list(clean.fill_missing(series("", "  ", "0.05"), "0")), ["0", "0", "0.05"])

    def test_find_duplicates(self):
        rows = pd.DataFrame({"a": ["1", "1", "2"]})
        self.assertEqual(list(clean.find_duplicates(rows)), [False, True, False])

    def test_find_rejects(self):
        good = {"product_id": "P001", "customer_id": "C1", "order_date": pd.Timestamp("2025-01-01"),
                "quantity": 1.0, "unit_price": 5.0, "discount": 0.0}
        bad = [{}, {"product_id": "P999"}, {"customer_id": ""}, {"order_date": pd.NaT},
               {"quantity": float("nan")}, {"quantity": -2.0}, {"quantity": 1.5},
               {"unit_price": float("nan")}, {"discount": 1.5}]
        reasons = clean.find_rejects(pd.DataFrame([{**good, **change} for change in bad]), {"P001"})
        self.assertEqual(list(reasons), [
            "", "unknown product", "missing customer", "bad or missing date", "missing quantity",
            "negative or zero quantity", "quantity not a whole number", "bad or missing price", "bad discount"])


class OutputTests(unittest.TestCase):
    """Run the whole script and read back what it wrote."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.out = Path(cls.folder.name)
        clean.main(ROOT / "data" / "raw", cls.out)
        cls.raw = clean.read_raw(ROOT / "data" / "raw" / "orders.csv")
        cls.orders = pd.read_csv(cls.out / "orders.csv", parse_dates=["order_date"])
        cls.rejected = clean.read_raw(cls.out / "rejected_rows.csv")

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_row_counts_reconcile(self):
        self.assertEqual(len(self.orders) + len(self.rejected), len(self.raw))

    def test_no_raw_row_lost_or_invented(self):
        rejected_ids = self.rejected[["order_id", "product_id"]].apply(lambda c: c.str.strip().str.upper())
        written = pd.concat([self.orders[["order_id", "product_id"]], rejected_ids])
        raw_ids = self.raw[["order_id", "product_id"]].apply(lambda c: c.str.strip().str.upper())
        self.assertEqual(sorted(written.itertuples(index=False, name=None)),
                         sorted(raw_ids.itertuples(index=False, name=None)))

    def test_clean_rows_are_usable(self):
        orders = self.orders
        self.assertFalse(orders.isna().any().any())
        self.assertFalse(orders.duplicated(["order_id", "product_id"]).any())
        self.assertTrue((orders["quantity"] > 0).all())
        self.assertTrue(orders["channel"].isin(["Online", "Store", "Phone", "Unknown"]).all())
        for name, column in [("products", "product_id"), ("customers", "customer_id")]:
            self.assertTrue(orders[column].isin(pd.read_csv(self.out / f"{name}.csv")[column]).all())

    def test_dates_and_prices_were_read_correctly(self):
        orders = self.orders
        # The generator gives an order one date, numbers orders by date and has one price per product per year.
        self.assertTrue((orders.groupby("order_id")["order_date"].nunique() == 1).all())
        self.assertTrue(orders.sort_values("order_id")["order_date"].is_monotonic_increasing)
        self.assertTrue((orders.groupby(["product_id", orders["order_date"].dt.year])["unit_price"].nunique() == 1).all())

    def test_quality_counts_match_rejected_rows(self):
        counts = pd.read_csv(self.out / "quality_counts.csv")
        self.assertEqual(counts.loc[counts["outcome"] == "Rejected", "row_count"].sum(), len(self.rejected))

    def test_committed_files_are_current(self):
        for path in self.out.iterdir():
            self.assertEqual(path.read_bytes(), (ROOT / "data" / "clean" / path.name).read_bytes(), path.name)


if __name__ == "__main__":
    unittest.main()
