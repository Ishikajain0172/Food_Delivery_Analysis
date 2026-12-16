"""Build the star-schema SQLite database, load the cleaned data and run the queries.

Steps
  1. Create data/clean/food_delivery_star.db from sql/schema_star.sql
  2. Load the dimensions and fact table from data/clean/*.csv
  3. Load three audit tables (raw orders, removed duplicates, data quality log)
  4. Run every "-- name:" block in sql/queries.sql and save it to data/results/<name>.csv

Run from the project folder (after clean_data.py):  python load_and_query.py
"""
import re
import sqlite3
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
RAW = BASE / "data" / "raw"
CLEAN = BASE / "data" / "clean"
RESULTS = BASE / "data" / "results"
SCHEMA = BASE / "sql" / "schema_star.sql"
QUERIES = BASE / "sql" / "queries.sql"
DB = CLEAN / "food_delivery_star.db"


def read_csv(path, **kwargs):
    """Read a CSV, stopping with a clear message if it is missing."""
    if not path.exists():
        raise SystemExit(f"Missing file: {path}. Run clean_data.py first.")
    return pd.read_csv(path, **kwargs)


def create_database():
    """Create an empty database from the schema file, replacing any old one."""
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    return con


def day_part(hour):
    """Name the part of the day for an hour."""
    if hour < 12:
        return "Morning"
    if hour < 17:
        return "Afternoon"
    if hour < 21:
        return "Evening"
    return "Night"


def load_dimensions(con, orders, restaurants, customers):
    """Fill the four dimension tables."""
    restaurants = restaurants.copy()
    restaurants.insert(0, "restaurant_key", range(1, len(restaurants) + 1))
    con.executemany(
        "INSERT INTO dim_restaurant VALUES (?, ?, ?, ?, ?)",
        restaurants[["restaurant_key", "restaurant_id", "restaurant_name",
                     "cuisine", "area"]].values.tolist())

    customers = customers.copy()
    customers.insert(0, "customer_key", range(1, len(customers) + 1))
    con.executemany(
        "INSERT INTO dim_customer VALUES (?, ?, ?, ?)",
        [(k, i, a, s if isinstance(s, str) and s else None)
         for k, i, a, s in customers[["customer_key", "customer_id",
                                      "area", "signup_date"]].values.tolist()])

    days = pd.date_range(orders["order_datetime"].min()[:10],
                         orders["order_datetime"].max()[:10])
    con.executemany(
        "INSERT INTO dim_date VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(int(d.strftime("%Y%m%d")), d.strftime("%Y-%m-%d"), d.year, d.month,
          d.strftime("%B"), d.day, d.isoweekday(), d.strftime("%A"),
          int(d.isoweekday() >= 6)) for d in days])

    con.executemany(
        "INSERT INTO dim_time VALUES (?, ?, ?)",
        [(h, f"{h:02d}:00-{h:02d}:59", day_part(h)) for h in range(24)])
    return dict(zip(restaurants["restaurant_name"], restaurants["restaurant_key"])), \
        dict(zip(customers["customer_id"], customers["customer_key"]))


def load_fact(con, orders, restaurant_key, customer_key):
    """Fill fact_orders. Empty text becomes NULL so missing values stay missing."""
    def number(value):
        return None if value == "" else int(value)

    def flag(value):
        return None if value == "" else int(value == "True")

    rows = []
    for o in orders.itertuples(index=False):
        if o.restaurant not in restaurant_key or o.customer_id not in customer_key:
            raise SystemExit(f"Order {o.order_id} has an unknown restaurant or customer")
        rows.append((o.order_id, int(o.order_datetime[:10].replace("-", "")),
                     int(o.order_datetime[11:13]), restaurant_key[o.restaurant],
                     customer_key[o.customer_id], o.order_datetime,
                     float(o.order_amount), number(o.delivery_time_min),
                     number(o.rating), int(o.rating_missing == "True"),
                     flag(o.long_delivery)))
    con.executemany("INSERT INTO fact_orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)


def load_audit_tables(con):
    """Load raw orders, removed duplicates and the log, so queries can compare to them."""
    read_csv(RAW / "orders.csv", dtype=str, keep_default_na=False) \
        .to_sql("audit_raw_orders", con, index=False)
    read_csv(CLEAN / "removed_duplicates.csv").to_sql("audit_removed_duplicates", con, index=False)
    read_csv(CLEAN / "data_quality_log.csv").to_sql("audit_data_quality_log", con, index=False)


def run_queries(con):
    """Run each named query and save its result as a CSV."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    text = QUERIES.read_text(encoding="utf-8")
    blocks = re.split(r"^-- name:\s*(\S+)\s*$", text, flags=re.MULTILINE)[1:]
    for name, sql in zip(blocks[0::2], blocks[1::2]):
        result = pd.read_sql_query(sql, con)
        result.to_csv(RESULTS / f"{name}.csv", index=False)
        print(f"{name}: {len(result)} rows")


def main():
    """Run the whole load and query process."""
    orders = read_csv(CLEAN / "orders_clean.csv", dtype=str, keep_default_na=False)
    restaurants = read_csv(CLEAN / "restaurants_clean.csv", dtype=str)
    customers = read_csv(CLEAN / "customers_clean.csv", dtype=str, keep_default_na=False)

    con = create_database()
    restaurant_key, customer_key = load_dimensions(con, orders, restaurants, customers)
    load_fact(con, orders, restaurant_key, customer_key)
    load_audit_tables(con)
    con.commit()

    violations = con.execute("PRAGMA foreign_key_check").fetchall()
    loaded = con.execute("SELECT COUNT(*) FROM fact_orders").fetchone()[0]
    assert not violations, f"Foreign key problems: {violations[:3]}"
    assert loaded == len(orders), "Fact rows do not match orders_clean.csv"
    print(f"Database ready: {DB.name} ({loaded:,} fact rows, no foreign key errors)")

    run_queries(con)
    con.close()


if __name__ == "__main__":
    main()
