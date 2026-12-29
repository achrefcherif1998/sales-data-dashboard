"""Clean the raw sales files. Writes the clean tables, the rejected rows and a quality report."""
import logging
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"]


# --- Rules: one small function each ---------------------------------------

def trim_upper(values):
    """IDs: no outer spaces, upper case."""
    return values.str.strip().str.upper()


def tidy_text(values):
    """Names and labels: no outer spaces, Title Case (USB stays upper case)."""
    return values.str.strip().str.title().str.replace("Usb", "USB")


def parse_dates(values):
    """Try each known format. Anything else becomes NaT and the row is rejected."""
    values = values.str.strip()
    dates = pd.to_datetime(values, format=DATE_FORMATS[0], errors="coerce")
    for date_format in DATE_FORMATS[1:]:
        dates = dates.fillna(pd.to_datetime(values, format=date_format, errors="coerce"))
    return dates


def parse_prices(values):
    """'€12.50', '12,50 €' and 'EUR 12,50' all become 12.5. Unreadable becomes NaN."""
    numbers = values.str.replace(r"€|EUR|\s", "", regex=True).str.replace(",", ".")
    return pd.to_numeric(numbers, errors="coerce").astype(float)


def fill_missing(values, default):
    """Replace blanks with a default."""
    return values.mask(values.str.strip() == "", default)


def find_duplicates(rows):
    """True for every repeat of an identical raw row. The first one is kept."""
    return rows.duplicated()


def find_rejects(orders, known_products):
    """The reason each row cannot be used, or '' if it can. The first matching reason wins."""
    reason = pd.Series("", index=orders.index)
    checks = [
        ("unknown product", ~orders["product_id"].isin(known_products)),
        ("missing customer", orders["customer_id"] == ""),
        ("bad or missing date", orders["order_date"].isna()),
        ("missing quantity", orders["quantity"].isna()),
        ("negative or zero quantity", orders["quantity"] <= 0),
        ("quantity not a whole number", orders["quantity"] % 1 > 0),
        ("bad or missing price", ~(orders["unit_price"] > 0)),
        ("bad discount", ~orders["discount"].between(0, 1, inclusive="left")),
    ]
    for label, failed in checks:
        reason = reason.mask(failed & (reason == ""), label)
    return reason


# --- Pipeline --------------------------------------------------------------

def read_raw(path):
    """Everything as text, blanks as '', so the rules decide what each value means."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def clean_orders(raw, known_products):
    """Return (clean rows, rejected raw rows with a reason, {fix rule: mask of rows it changed})."""
    duplicate = find_duplicates(raw)
    rows = raw[~duplicate]

    orders = rows.copy()
    orders["order_id"] = trim_upper(rows["order_id"])
    orders["customer_id"] = trim_upper(rows["customer_id"])
    orders["product_id"] = trim_upper(rows["product_id"])
    orders["order_date"] = parse_dates(rows["order_date"])
    orders["quantity"] = pd.to_numeric(rows["quantity"].str.strip(), errors="coerce")
    orders["unit_price"] = parse_prices(rows["unit_price"])
    orders["discount"] = pd.to_numeric(fill_missing(rows["discount"], "0"), errors="coerce")
    orders["channel"] = fill_missing(tidy_text(rows["channel"]), "Unknown")

    fixes = {
        "product_id trimmed or upper-cased": orders["product_id"] != rows["product_id"],
        "date converted to YYYY-MM-DD": ~rows["order_date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}"),
        "price text converted to a number": ~rows["unit_price"].str.fullmatch(r"\d+(\.\d+)?"),
        "missing discount filled with 0": rows["discount"].str.strip() == "",
        "missing channel filled with Unknown": rows["channel"].str.strip() == "",
        "channel trimmed or re-cased": (orders["channel"] != rows["channel"]) & (rows["channel"].str.strip() != ""),
    }

    reason = find_rejects(orders, known_products)
    keep = reason == ""
    clean = orders[keep].astype({"quantity": int})
    fixes = {label: mask[keep] for label, mask in fixes.items()}

    rejected = pd.concat([raw[duplicate].assign(reason="duplicate row"),
                          rows[~keep].assign(reason=reason[~keep])]).sort_index()
    return clean, rejected, fixes


def clean_lookup(raw, id_column, text_columns):
    """Customers and products: tidy the text, fill blanks. No rows are removed."""
    table = raw.copy()
    table[id_column] = trim_upper(raw[id_column])
    counts = {}
    for column in text_columns:
        table[column] = fill_missing(tidy_text(raw[column]), "Unknown")
        blank = raw[column].str.strip() == ""
        counts[f"{column} trimmed or re-cased"] = int(((table[column] != raw[column]) & ~blank).sum())
        counts[f"missing {column} filled with Unknown"] = int(blank.sum())
    return table, {label: count for label, count in counts.items() if count}


def quality_counts(clean, rejected, fixes, lookup_counts):
    """The report's numbers as one table, for the dashboard's data quality page."""
    fixed_rows = int(pd.DataFrame(fixes).any(axis=1).sum())
    records = [("Order lines", "Kept", "rows with at least one fix", fixed_rows)]
    records += [("Order lines", "Fixed", label, int(mask.sum())) for label, mask in fixes.items()]
    records += [("Order lines", "Rejected", reason, count) for reason, count in rejected["reason"].value_counts().items()]
    records += [(name, "Fixed", label, count) for name, counts in lookup_counts.items() for label, count in counts.items()]
    return pd.DataFrame(records, columns=["table_name", "outcome", "rule", "row_count"])


def write_report(path, rows_in, clean, rejected, fixes, lookup_counts):
    fixed_rows = int(pd.DataFrame(fixes).any(axis=1).sum())
    lines = ["# Data quality report", "",
             "## Order lines", "",
             "| Measure | Rows |", "|---|---|",
             f"| Rows in | {rows_in} |",
             f"| Rows kept (clean) | {len(clean)} |",
             f"| of which fixed | {fixed_rows} |",
             f"| Rows rejected | {len(rejected)} |",
             "",
             f"Check: {len(clean)} clean + {len(rejected)} rejected = {len(clean) + len(rejected)} of {rows_in} raw rows.",
             "", "## Fixes in clean rows", "",
             "One row can have several fixes.", "",
             "| Rule | Rows |", "|---|---|"]
    lines += [f"| {label} | {int(mask.sum())} |" for label, mask in fixes.items()]
    lines += ["", "## Rejected rows", "",
              "One reason per row (the first that applies). Details in `rejected_rows.csv`.", "",
              "| Reason | Rows |", "|---|---|"]
    lines += [f"| {reason} | {count} |" for reason, count in rejected["reason"].value_counts().items()]
    for name, counts in lookup_counts.items():
        lines += ["", f"## {name}", "", "| Rule | Rows |", "|---|---|"]
        lines += [f"| {label} | {count} |" for label, count in counts.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main(raw_dir=DATA / "raw", clean_dir=DATA / "clean"):
    customers, customer_counts = clean_lookup(read_raw(raw_dir / "customers.csv"),
                                              "customer_id", ["name", "city", "country"])
    products, product_counts = clean_lookup(read_raw(raw_dir / "products.csv"),
                                            "product_id", ["name", "category"])
    raw = read_raw(raw_dir / "orders.csv")
    clean, rejected, fixes = clean_orders(raw, set(products["product_id"]))

    if len(clean) + len(rejected) != len(raw):
        raise RuntimeError(f"Row counts do not reconcile: {len(clean)} + {len(rejected)} != {len(raw)}")
    unknown_customers = set(clean["customer_id"]) - set(customers["customer_id"])
    if unknown_customers:
        raise RuntimeError(f"Orders point to unknown customers: {sorted(unknown_customers)[:5]}")

    # Defaults hide missing data, so say each time one was used.
    for label, mask in fixes.items():
        if label.startswith("missing") and mask.any():
            logging.warning("orders: %s (%d rows)", label, mask.sum())
    for name, counts in [("customers", customer_counts), ("products", product_counts)]:
        for label, count in counts.items():
            if label.startswith("missing"):
                logging.warning("%s: %s (%d rows)", name, label, count)

    clean_dir.mkdir(parents=True, exist_ok=True)
    clean.to_csv(clean_dir / "orders.csv", index=False, date_format="%Y-%m-%d")
    customers.to_csv(clean_dir / "customers.csv", index=False)
    products.to_csv(clean_dir / "products.csv", index=False)
    rejected.to_csv(clean_dir / "rejected_rows.csv", index=False)
    lookups = {"Customers": customer_counts, "Products": product_counts}
    quality_counts(clean, rejected, fixes, lookups).to_csv(clean_dir / "quality_counts.csv", index=False)
    write_report(clean_dir / "quality_report.md", len(raw), clean, rejected, fixes, lookups)
    print(f"Rows in: {len(raw)}, clean: {len(clean)}, rejected: {len(rejected)}")


if __name__ == "__main__":
    logging.basicConfig(format="%(levelname)s %(message)s")
    main()
