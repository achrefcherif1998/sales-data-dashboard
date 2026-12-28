"""Write invented, deliberately messy sales data to data/raw/. Same seed, same files."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

FIRST_NAMES = ["Alice", "Bruno", "Clara", "David", "Emma", "Farid", "Greta", "Hugo", "Ines", "Jonas",
               "Karim", "Lena", "Marco", "Nadia", "Oscar", "Paula", "Rui", "Sofia", "Tom", "Yara"]
LAST_NAMES = ["Martin", "Dubois", "Peeters", "Janssen", "Schmidt", "Weber", "Garcia", "Lopez",
              "Rossi", "Bianchi", "Moreau", "Lambert", "Fischer", "Vermeer", "Navarro"]
CITIES = [("Paris", "France"), ("Lyon", "France"), ("Lille", "France"), ("Brussels", "Belgium"),
          ("Ghent", "Belgium"), ("Berlin", "Germany"), ("Hamburg", "Germany"), ("Madrid", "Spain"),
          ("Valencia", "Spain"), ("Amsterdam", "Netherlands"), ("Utrecht", "Netherlands")]
CATEGORIES = {  # category: product types
    "Office": ["Notebook", "Desk Lamp", "Stapler", "Organizer", "Whiteboard"],
    "Electronics": ["Keyboard", "Mouse", "Webcam", "Headset", "USB Hub"],
    "Furniture": ["Chair", "Desk", "Shelf", "Cabinet", "Footrest"],
    "Kitchen": ["Mug", "Kettle", "Bottle", "Lunch Box", "Coffee Press"],
}
COST_RANGE = {"Office": (2, 30), "Electronics": (8, 60), "Furniture": (25, 150), "Kitchen": (3, 25)}
MODELS = ["Basic", "Plus", "Pro"]


def make_products(rng):
    products = []
    for category, types in CATEGORIES.items():
        for type_name in types:
            for model in MODELS:
                cost = round(rng.uniform(*COST_RANGE[category]), 2)
                products.append({"product_id": f"P{len(products) + 1:03d}", "name": f"{type_name} {model}",
                                 "category": category, "unit_cost": f"{cost:.2f}"})
    return products


def make_customers(rng, count=500):
    customers = []
    for number in range(1, count + 1):
        city, country = rng.choice(CITIES)
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        customers.append({"customer_id": f"C{number:04d}", "name": name, "city": city, "country": country})
    return customers


def make_order_lines(rng, products, customers, target=10_000):
    days = [date(2025, 1, 1) + timedelta(days=i) for i in range(730)]
    weights = [(1.25 if d.year == 2026 else 1.0) * (1.5 if d.month >= 11 else 1.0) for d in days]
    # One list price per product, with a markup over cost.
    prices = {p["product_id"]: float(p["unit_cost"]) * rng.uniform(1.3, 2.2) for p in products}

    lines = []
    order_dates = sorted(rng.choices(days, weights, k=target // 2))
    for number, day in enumerate(order_dates, start=1):
        customer = rng.choice(customers)["customer_id"]
        channel = rng.choices(["Online", "Store", "Phone"], [6, 3, 1])[0]
        for product in rng.sample(products, rng.choices([1, 2, 3, 4], [4, 3, 2, 1])[0]):
            price = prices[product["product_id"]] * (1.04 if day.year == 2026 else 1.0)
            lines.append({
                "order_id": f"O{number:05d}",
                "order_date": day,
                "customer_id": customer,
                "product_id": product["product_id"],
                "quantity": rng.choices([1, 2, 3, 5, 10], [50, 25, 12, 9, 4])[0],
                "unit_price": f"{price:.2f}",
                "discount": rng.choices(["0", "0.05", "0.10", "0.15"], [70, 15, 10, 5])[0],
                "channel": channel,
            })
    return lines


def messy_text(rng, value):
    """Add stray spaces or change the case."""
    return rng.choice([f"  {value}", f"{value}  ", value.upper(), value.lower(), f" {value.upper()} "])


def messy_date(rng, day):
    return day.strftime(rng.choices(["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y"], [6, 3, 1])[0])


def messy_price(rng, price):
    comma = price.replace(".", ",")
    return rng.choice([comma, f"€{price}", f"{comma} €", f"EUR {comma}"])


def plant_problems(rng, lines, products, customers):
    """Damage the data in place. Returns how many cells or rows each problem hit."""
    counts = {}

    def pick(rows, share, label):
        chosen = rng.sample(rows, int(len(rows) * share))
        counts[label] = len(chosen)
        return chosen

    for row in lines:
        row["order_date"] = messy_date(rng, row["order_date"])
    for row in pick(lines, 0.20, "price as messy text"):
        row["unit_price"] = messy_price(rng, row["unit_price"])
    for row in pick(lines, 0.08, "messy channel"):
        row["channel"] = messy_text(rng, row["channel"])
    for row in pick(lines, 0.03, "messy product_id"):
        row["product_id"] = messy_text(rng, row["product_id"])
    for row in pick(lines, 0.01, "negative quantity"):
        row["quantity"] = -row["quantity"]
    for row in pick(lines, 0.008, "unknown product_id"):
        row["product_id"] = f"P9{rng.randint(0, 99):02d}"
    for column, share in [("quantity", 0.005), ("unit_price", 0.005), ("discount", 0.02),
                          ("channel", 0.01), ("customer_id", 0.005)]:
        for row in pick(lines, share, f"missing {column}"):
            row[column] = ""

    # Copy whole rows last, so the copies are exact.
    for row in pick(lines, 0.02, "duplicate rows"):
        lines.insert(rng.randrange(len(lines)), dict(row))

    for column, share in [("name", 0.10), ("city", 0.10), ("country", 0.10)]:
        for row in pick(customers, share, f"messy customer {column}"):
            row[column] = messy_text(rng, row[column])
    for row in pick(customers, 0.03, "missing city"):
        row["city"] = ""
    for column in ["name", "category"]:
        for row in pick(products, 0.15, f"messy product {column}"):
            row[column] = messy_text(rng, row[column])
    return counts


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main(out_dir=RAW_DIR):
    rng = random.Random(SEED)
    products = make_products(rng)
    customers = make_customers(rng)
    lines = make_order_lines(rng, products, customers)
    counts = plant_problems(rng, lines, products, customers)

    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in [("orders", lines), ("customers", customers), ("products", products)]:
        write_csv(out_dir / f"{name}.csv", rows)
        print(f"{name}.csv: {len(rows)} rows")
    print("Planted problems:")
    for label, count in counts.items():
        print(f"  {label}: {count}")


if __name__ == "__main__":
    main()
