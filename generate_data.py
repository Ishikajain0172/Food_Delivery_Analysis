"""Generate a synthetic food delivery dataset with known data-quality problems.

All data is invented. Run:  python generate_data.py
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 42
N_RESTAURANTS, N_CUSTOMERS, N_ORDERS = 50, 2000, 10000
RAW = Path("data/raw")
KEY = Path("data/answer_key")

# Number of rows given each problem
ISSUES = {
    "missing_rating": 1200,
    "missing_delivery_time": 200,
    "invalid_rating": 100,
    "invalid_delivery_time": 80,
    "invalid_datetime": 40,
    "missing_restaurant": 30,
    "inconsistent_restaurant": 1500,
    "inconsistent_area": 800,
    "exact_duplicate": 300,
    "conflicting_record": 50,
}

AREAS = ["North", "South", "East", "West", "Central"]
CUISINES = ["North Indian", "South Indian", "Chinese", "Pizza", "Biryani"]
FIRST = ["Spice", "Royal", "Green", "Urban", "Golden",
         "Tasty", "Happy", "Classic", "Red", "Blue"]
SECOND = ["Kitchen", "Bowl", "Tandoor", "Corner", "House"]


def make_restaurants(rng):
    """Return the restaurant master list and each restaurant's hidden quality."""
    names = [f"{a} {b}" for a in FIRST for b in SECOND]
    rows, quality = [], {}
    for i, name in enumerate(names[:N_RESTAURANTS], start=1):
        rid = f"R{i:03d}"
        rows.append({"restaurant_id": rid, "restaurant_name": name,
                     "cuisine": rng.choice(CUISINES), "area": rng.choice(AREAS)})
        quality[rid] = rng.uniform(3.0, 4.7)
    return rows, quality


def make_customers(rng):
    """Return customers without any personal details."""
    start = datetime(2025, 1, 1)
    return [{"customer_id": f"C{i:05d}",
             "area": rng.choice(AREAS),
             "signup_date": (start + timedelta(days=rng.randrange(500))).date().isoformat()}
            for i in range(1, N_CUSTOMERS + 1)]


def make_orders(rng, restaurants, quality, customers):
    """Return clean orders; long deliveries tend to receive lower ratings."""
    # The last five restaurants are rare, so they fall below 30 rated orders.
    weights = [rng.uniform(0.5, 3.0) for _ in restaurants[:-5]] + [0.08] * 5
    hours = list(range(10, 24))
    hour_weights = [2, 3, 8, 8, 4, 2, 2, 3, 5, 9, 10, 7, 4, 2]
    orders = []
    for i in range(1, N_ORDERS + 1):
        rest = rng.choices(restaurants, weights=weights)[0]
        when = datetime(2026, 6, 1) + timedelta(
            days=rng.randrange(183),
            hours=rng.choices(hours, weights=hour_weights)[0],
            minutes=rng.randrange(60))
        long_trip = rng.random() < 0.05
        minutes = (rng.randint(75, 150) if long_trip
                   else min(60, max(12, round(rng.gauss(32, 8)))))
        score = quality[rest["restaurant_id"]] + rng.gauss(0, 0.7) - (1.2 if long_trip else 0)
        orders.append({
            "order_id": f"O{i:06d}",
            "customer_id": rng.choice(customers)["customer_id"],
            "restaurant": rest["restaurant_name"],
            "area": rest["area"],
            "order_datetime": when.strftime("%Y-%m-%d %H:%M:%S"),
            "order_amount": round(rng.uniform(120, 900), 2),
            "delivery_time_min": minutes,
            "rating": min(5, max(1, round(score))),
        })
    return orders


def messy(rng, text):
    """Return the same text with different case or spacing."""
    return rng.choice([text.upper(), text.lower(), f"  {text}",
                       f"{text}  ", text.replace(" ", "  ")
                       if " " in text else f" {text} "])


def inject_problems(rng, orders):
    """Add problems to the orders and return (rows, answer key)."""
    log = []

    def note(row, issue):
        log.append({"order_id": row["order_id"], "issue": issue})

    def pick(issue, pool):
        chosen = rng.sample(pool, ISSUES[issue])
        for row in chosen:
            note(row, issue)
        return chosen

    # Missing and invalid values never overlap within the same column.
    rating_rows = rng.sample(orders, ISSUES["missing_rating"] + ISSUES["invalid_rating"])
    for n, row in enumerate(rating_rows):
        missing = n < ISSUES["missing_rating"]
        row["rating"] = "" if missing else rng.choice([-1, 0, 6, 9])
        note(row, "missing_rating" if missing else "invalid_rating")

    time_rows = rng.sample(orders, ISSUES["missing_delivery_time"]
                           + ISSUES["invalid_delivery_time"])
    for n, row in enumerate(time_rows):
        missing = n < ISSUES["missing_delivery_time"]
        row["delivery_time_min"] = "" if missing else rng.choice([-15, -5, 0])
        note(row, "missing_delivery_time" if missing else "invalid_delivery_time")

    for row in pick("invalid_datetime", orders):
        row["order_datetime"] = rng.choice(
            ["2026-13-45 12:00:00", "2026-06-31 25:70:00", "not recorded"])

    blank = pick("missing_restaurant", orders)
    for row in blank:
        row["restaurant"] = ""

    named = [r for r in orders if r["restaurant"]]
    for row in pick("inconsistent_restaurant", named):
        row["restaurant"] = messy(rng, row["restaurant"])
    for row in pick("inconsistent_area", orders):
        row["area"] = messy(rng, row["area"])

    # Copy rows last, so exact duplicates match in every field.
    extra = rng.sample(orders, ISSUES["exact_duplicate"] + ISSUES["conflicting_record"])
    copies = []
    for n, row in enumerate(extra):
        copy = dict(row)
        if n < ISSUES["exact_duplicate"]:
            note(row, "exact_duplicate")
        else:
            copy["order_amount"] = round(copy["order_amount"] + 50, 2)
            note(row, "conflicting_record")
        copies.append(copy)

    rows = orders + copies
    rng.shuffle(rows)
    return rows, log


def write_csv(path, rows):
    """Write a list of dictionaries to a CSV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{path}: {len(rows):,} rows")


def main():
    """Generate all files."""
    rng = random.Random(SEED)
    restaurants, quality = make_restaurants(rng)
    customers = make_customers(rng)
    orders = make_orders(rng, restaurants, quality, customers)
    orders, log = inject_problems(rng, orders)
    write_csv(RAW / "restaurants.csv", restaurants)
    write_csv(RAW / "customers.csv", customers)
    write_csv(RAW / "orders.csv", orders)
    write_csv(KEY / "injected_issues.csv", log)


if __name__ == "__main__":
    main()
