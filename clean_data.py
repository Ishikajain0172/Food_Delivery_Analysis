"""Clean the raw food delivery files.

Reads data/raw, writes data/clean. Every row is accounted for: nothing is
dropped silently. Removed or set-aside rows are saved to their own files, and
every fix is counted in data/clean/data_quality_log.csv.

Run from the project folder:  python clean_data.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
RAW = BASE / "data" / "raw"
CLEAN = BASE / "data" / "clean"
AREAS = ["North", "South", "East", "West", "Central"]
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
RATING_MIN, RATING_MAX = 1, 5

REQUIRED = {
    "orders.csv": {"order_id", "customer_id", "restaurant", "area",
                   "order_datetime", "order_amount", "delivery_time_min", "rating"},
    "restaurants.csv": {"restaurant_id", "restaurant_name", "cuisine", "area"},
    "customers.csv": {"customer_id", "area", "signup_date"},
}

LOG = []


def log(issue, rule, rows):
    """Add one line to the data quality log."""
    LOG.append({"issue": issue, "rule_applied": rule, "rows_affected": int(rows)})


def read_raw(name):
    """Read a raw CSV as text, stopping with a clear message if columns are missing."""
    path = RAW / name
    if not path.exists():
        raise SystemExit(f"Missing file: {path}")
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    missing = REQUIRED[name] - set(df.columns)
    if missing:
        raise SystemExit(f"{name}: missing columns {sorted(missing)}")
    return df


def tidy(series):
    """Trim the ends and collapse repeated spaces."""
    return series.str.strip().str.replace(r"\s+", " ", regex=True)


def to_review(rows, reason):
    """Return rows tagged with the reason they were set aside."""
    return rows.assign(review_reason=reason)


def clean_restaurants(df):
    """Tidy the restaurant master list."""
    df = df.copy()
    df["restaurant_name"] = tidy(df["restaurant_name"])
    df["area"] = tidy(df["area"]).str.title()
    dup = df.duplicated("restaurant_id")
    log("Duplicate restaurant IDs (restaurants.csv)",
        "Checked only; any repeated ID would be reported here, not removed", dup.sum())
    return df


def clean_customers(df):
    """Tidy the customer list."""
    df = df.copy()
    before = df["area"].copy()
    df["area"] = tidy(df["area"]).str.title()
    log("Inconsistent area text (customers.csv)",
        "Trim spaces and use Title Case", (df["area"] != before).sum())
    date = pd.to_datetime(df["signup_date"], format="%Y-%m-%d", errors="coerce")
    bad = date.isna()
    df.loc[bad, "signup_date"] = ""
    log("Invalid signup dates (customers.csv)",
        "Set to empty so the row is kept", bad.sum())
    dup = df.duplicated("customer_id")
    log("Duplicate customer IDs (customers.csv)",
        "Checked only; any repeated ID would be reported here, not removed", dup.sum())
    return df


def clean_orders(orders, restaurants, customers):
    """Clean orders; return (clean, review, removed_duplicates)."""
    df = orders.copy()
    log("Rows loaded (orders.csv)", "Raw rows read, no changes made", len(df))

    # 1. Inconsistent text -------------------------------------------------
    master = {name.lower(): name for name in restaurants["restaurant_name"]}
    original = df["restaurant"].copy()
    tidy_name = tidy(df["restaurant"])
    df["restaurant"] = tidy_name.str.lower().map(master).fillna(tidy_name)
    log("Inconsistent restaurant names",
        "Trim spaces, collapse repeats, match ignoring case to the master list",
        ((df["restaurant"] != original) & (original != "")).sum())

    original = df["area"].copy()
    df["area"] = tidy(df["area"]).str.title()
    log("Inconsistent area text",
        "Trim spaces and use Title Case", (df["area"] != original).sum())

    review = []

    # 2. Missing order ID -> review ----------------------------------------
    mask = df["order_id"].str.strip() == ""
    review.append(to_review(df[mask], "missing_order_id"))
    log("Missing order ID", "Moved to orders_review.csv", mask.sum())
    df = df[~mask]

    # 3. Exact duplicates -> removed file ----------------------------------
    dup_mask = df.duplicated(keep="first")
    removed = df[dup_mask]
    log("Exact duplicate orders",
        "Same values in every field: keep first copy, extra copies saved to removed_duplicates.csv",
        dup_mask.sum())
    df = df[~dup_mask]

    # 4. Conflicting records -> review -------------------------------------
    mask = df["order_id"].duplicated(keep=False)
    review.append(to_review(df[mask], "conflicting_record"))
    log("Conflicting records (same order ID, different values)",
        "All rows with that ID moved to orders_review.csv; no guess about which is right",
        mask.sum())
    df = df[~mask]

    # 5. Missing or unknown restaurant -> review ---------------------------
    mask = df["restaurant"] == ""
    review.append(to_review(df[mask], "missing_restaurant"))
    log("Missing restaurant name", "Moved to orders_review.csv", mask.sum())
    df = df[~mask]

    mask = ~df["restaurant"].isin(master.values())
    review.append(to_review(df[mask], "unknown_restaurant"))
    log("Restaurant not in master list", "Moved to orders_review.csv", mask.sum())
    df = df[~mask]

    # 6. Invalid date and time -> review -----------------------------------
    parsed = pd.to_datetime(df["order_datetime"], format=DATE_FORMAT, errors="coerce")
    mask = parsed.isna()
    review.append(to_review(df[mask], "invalid_datetime"))
    log("Invalid order date and time",
        f"Not in format {DATE_FORMAT}: moved to orders_review.csv", mask.sum())
    df = df[~mask].copy()

    # 7. Ratings: missing stays empty, invalid becomes empty ----------------
    blank = df["rating"].str.strip() == ""
    rating = pd.to_numeric(df["rating"], errors="coerce")
    invalid = ~blank & ~(rating.between(RATING_MIN, RATING_MAX) & (rating % 1 == 0))
    rating = rating.mask(invalid)
    df["rating"] = rating.astype("Int64")
    log("Missing ratings",
        "Kept empty (never 0 or an average) and flagged in rating_missing", blank.sum())
    log("Invalid ratings",
        f"Outside {RATING_MIN} to {RATING_MAX} or not a whole number: set to empty and flagged",
        invalid.sum())
    df["rating_missing"] = df["rating"].isna()

    # 8. Delivery time: missing stays empty, invalid becomes empty ---------
    blank = df["delivery_time_min"].str.strip() == ""
    minutes = pd.to_numeric(df["delivery_time_min"], errors="coerce")
    invalid = ~blank & ~((minutes > 0) & (minutes % 1 == 0))
    minutes = minutes.mask(invalid)
    df["delivery_time_min"] = minutes.astype("Int64")
    log("Missing delivery times", "Kept empty and not used in time analysis", blank.sum())
    log("Invalid delivery times",
        "Zero, negative or not a whole number: set to empty", invalid.sum())

    # 9. Long deliveries: IQR rule, flag only ------------------------------
    q1, q3 = df["delivery_time_min"].quantile([0.25, 0.75])
    limit = q3 + 1.5 * (q3 - q1)
    long_flag = (df["delivery_time_min"] > limit).astype("boolean")
    long_flag[df["delivery_time_min"].isna()] = pd.NA
    df["long_delivery"] = long_flag
    log("Very long deliveries",
        f"Flagged in long_delivery when time > Q3 + 1.5 x IQR (limit {limit:.1f} min); rows kept",
        long_flag.sum())

    # 10. Types and checks -------------------------------------------------
    df["order_datetime"] = parsed[df.index].dt.strftime(DATE_FORMAT)
    df["order_amount"] = pd.to_numeric(df["order_amount"], errors="coerce")
    log("Missing or non-numeric order amount",
        "Checked only; row kept", df["order_amount"].isna().sum())
    orphans = ~df["customer_id"].isin(customers["customer_id"])
    log("Customer ID not in customers.csv",
        "Checked only; row kept", orphans.sum())

    review = pd.concat(review)
    log("Rows in orders_clean.csv", "Result of all rules above", len(df))
    log("Rows in orders_review.csv",
        "Set aside for a person to check; reason is in review_reason", len(review))
    log("Rows in removed_duplicates.csv", "Extra copies of exact duplicates", len(removed))
    return df.reset_index(drop=True), review, removed


def main():
    """Run the whole cleaning process."""
    CLEAN.mkdir(parents=True, exist_ok=True)
    orders = read_raw("orders.csv")
    restaurants = clean_restaurants(read_raw("restaurants.csv"))
    customers = clean_customers(read_raw("customers.csv"))
    clean, review, removed = clean_orders(orders, restaurants, customers)

    # Every raw row must end up in exactly one output file.
    assert len(orders) == len(clean) + len(review) + len(removed), "Row counts do not add up"
    log("Row check", "Raw rows = clean + review + removed duplicates", len(orders))

    clean.to_csv(CLEAN / "orders_clean.csv", index=False)
    review.to_csv(CLEAN / "orders_review.csv", index=False)
    removed.to_csv(CLEAN / "removed_duplicates.csv", index=False)
    restaurants.to_csv(CLEAN / "restaurants_clean.csv", index=False)
    customers.to_csv(CLEAN / "customers_clean.csv", index=False)
    pd.DataFrame(LOG).to_csv(CLEAN / "data_quality_log.csv", index=False)

    with sqlite3.connect(CLEAN / "food_delivery.db") as db:
        clean.to_sql("orders", db, if_exists="replace", index=False)
        restaurants.to_sql("restaurants", db, if_exists="replace", index=False)
        customers.to_sql("customers", db, if_exists="replace", index=False)

    print(pd.DataFrame(LOG).to_string(index=False))


if __name__ == "__main__":
    main()
