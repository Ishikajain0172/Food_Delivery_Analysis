"""Tests for the Food Delivery Analysis pipeline.

Run from the project folder, after clean_data.py and load_and_query.py:
    python tests/test_pipeline.py

Prints PASS or FAIL for every test case and saves reports/test_results.csv.
The exit status is 1 if any test fails, so it can also be used in automation.
(pytest also works: it runs test_pipeline() below, which runs every case.)

Groups of checks
  1. duplicate keys        - keys are unique in every table
  2. required fields       - no blanks where a value is needed
  3. value ranges          - ratings, times, amounts, dates, names and flags are valid
  4. Python vs SQL totals  - totals calculated in pandas equal the SQL totals
  5. dimension matches     - every fact row has a row in each dimension table
"""
import json
import sqlite3
import sys
from contextlib import closing
from functools import lru_cache
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent.parent
CLEAN = BASE / "data" / "clean"
RESULTS = BASE / "data" / "results"
REPORTS = BASE / "reports"
STAR_DB = CLEAN / "food_delivery_star.db"

AREAS = {"North", "South", "East", "West", "Central"}
CUISINES = {"North Indian", "South Indian", "Chinese", "Pizza", "Biryani"}
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
FIRST_DAY, LAST_DAY = "2026-06-01", "2026-11-30"  # window created by generate_data.py
MIN_RATING, MAX_RATING = 1, 5
MONEY_TOLERANCE = 0.01      # rupees
RATIO_TOLERANCE = 1e-9

CASES = []  # (category, test case, function)


# ---------------------------------------------------------------- helpers
def add_case(category, name, func):
    """Register one test case. The function raises AssertionError to fail."""
    CASES.append((category, name, func))


def need(path):
    """Return the path, or fail with a clear message if the file is missing."""
    if not path.exists():
        raise AssertionError(f"{path.relative_to(BASE)} not found - run the earlier pipeline steps first")
    return path


@lru_cache(maxsize=None)
def table(file_name):
    """Read a cleaned CSV once. Tests must not change the returned frame."""
    return pd.read_csv(need(CLEAN / file_name), dtype={"long_delivery": "string"})


def orders():
    """Cleaned orders."""
    return table("orders_clean.csv")


def sql(query):
    """Run a read-only query on the star database and return all rows."""
    need(STAR_DB)
    with closing(sqlite3.connect(f"{STAR_DB.as_uri()}?mode=ro", uri=True)) as con:
        return con.execute(query).fetchall()


def sql_one(query):
    """Return the single value of a one-row, one-column query."""
    return sql(query)[0][0]


def blank(series):
    """True where a value is missing or only spaces."""
    return series.isna() | (series.astype(str).str.strip() == "")


def same_number(label, python_value, sql_value, tolerance):
    """Fail unless two numbers agree within the tolerance."""
    assert abs(python_value - sql_value) <= tolerance, \
        f"{label}: Python {python_value:,.6f} but SQL {sql_value:,.6f}"
    digits = 0 if float(python_value).is_integer() and float(sql_value).is_integer() else 4
    return f"{label}: Python {python_value:,.{digits}f} = SQL {sql_value:,.{digits}f}"


# ------------------------------------------------------- 1. duplicate keys
def csv_unique(file_name, column):
    """Case: no value of `column` appears twice in the CSV."""
    def run():
        df = table(file_name)
        repeated = int(df[column].duplicated().sum())
        assert repeated == 0, f"{repeated} repeated values of {column}"
        return f"{len(df):,} rows, all unique"
    return run


def sql_unique(table_name, column):
    """Case: no value of `column` appears twice in the database table."""
    def run():
        repeated = sql_one(f"SELECT COUNT({column}) - COUNT(DISTINCT {column}) FROM {table_name}")
        assert repeated == 0, f"{repeated} repeated values of {column}"
        return "all unique"
    return run


for file_name, column in [("orders_clean.csv", "order_id"), ("restaurants_clean.csv", "restaurant_id"),
                          ("restaurants_clean.csv", "restaurant_name"), ("customers_clean.csv", "customer_id")]:
    add_case("duplicate keys", f"{file_name}: {column} is unique", csv_unique(file_name, column))

for table_name, column in [("fact_orders", "order_id"), ("dim_restaurant", "restaurant_id"),
                           ("dim_customer", "customer_id"), ("dim_date", "full_date")]:
    add_case("duplicate keys", f"database {table_name}: {column} is unique", sql_unique(table_name, column))


def clean_and_review_share_no_order_id():
    """Case: an order ID is either clean or set aside for review, never both."""
    review = pd.read_csv(need(CLEAN / "orders_review.csv"), dtype=str)
    shared = set(review["order_id"]) & set(orders()["order_id"])
    assert not shared, f"{len(shared)} order IDs are in both files, e.g. {sorted(shared)[:3]}"
    return f"{review['order_id'].nunique()} review IDs, none in the clean file"


add_case("duplicate keys", "orders_clean and orders_review share no order ID", clean_and_review_share_no_order_id)


# ----------------------------------------------------- 2. required fields
def csv_required(file_name, columns):
    """Case: the listed columns exist and have no blanks."""
    def run():
        df = table(file_name)
        missing_cols = [c for c in columns if c not in df.columns]
        assert not missing_cols, f"missing columns {missing_cols}"
        problems = {c: int(blank(df[c]).sum()) for c in columns if blank(df[c]).any()}
        assert not problems, f"blank values: {problems}"
        return f"{len(columns)} required columns complete in {len(df):,} rows"
    return run


add_case("required fields", "orders_clean.csv: required columns have no blanks",
         csv_required("orders_clean.csv", ["order_id", "customer_id", "restaurant", "area",
                                           "order_datetime", "order_amount", "rating_missing"]))
add_case("required fields", "restaurants_clean.csv: all columns have no blanks",
         csv_required("restaurants_clean.csv", ["restaurant_id", "restaurant_name", "cuisine", "area"]))
add_case("required fields", "customers_clean.csv: customer_id and area have no blanks",
         csv_required("customers_clean.csv", ["customer_id", "area"]))


def sql_not_null(table_name, columns):
    """Case: the listed database columns contain no NULL."""
    def run():
        for column in columns:
            nulls = sql_one(f"SELECT COUNT(*) FROM {table_name} WHERE {column} IS NULL")
            assert nulls == 0, f"{nulls} NULL values in {table_name}.{column}"
        return f"{len(columns)} columns complete"
    return run


add_case("required fields", "database fact_orders: key and amount columns have no NULL",
         sql_not_null("fact_orders", ["order_id", "date_key", "time_key", "restaurant_key", "customer_key",
                                      "order_datetime", "order_amount", "rating_missing"]))
add_case("required fields", "database dim_restaurant: all columns have no NULL",
         sql_not_null("dim_restaurant", ["restaurant_key", "restaurant_id", "restaurant_name", "cuisine", "area"]))
add_case("required fields", "database dim_customer: key columns have no NULL",
         sql_not_null("dim_customer", ["customer_key", "customer_id", "home_area"]))
add_case("required fields", "database dim_date: all columns have no NULL",
         sql_not_null("dim_date", ["date_key", "full_date", "year_num", "month_num", "month_name",
                                   "day_of_month", "weekday_num", "weekday_name", "is_weekend"]))
add_case("required fields", "database dim_time: all columns have no NULL",
         sql_not_null("dim_time", ["time_key", "hour_label", "day_part"]))


# -------------------------------------------------------- 3. value ranges
def rating_in_range():
    """Case: every rating is a whole number from 1 to 5 (blank is allowed)."""
    rating = orders()["rating"].dropna()
    bad = int((~rating.between(MIN_RATING, MAX_RATING) | (rating % 1 != 0)).sum())
    assert bad == 0, f"{bad} ratings outside {MIN_RATING} to {MAX_RATING}"
    return f"{len(rating):,} ratings valid"


def delivery_time_positive():
    """Case: every delivery time is above zero (blank is allowed)."""
    times = orders()["delivery_time_min"].dropna()
    bad = int((times <= 0).sum())
    assert bad == 0, f"{bad} delivery times of zero or less"
    return f"{len(times):,} times valid, min {times.min():.0f}, max {times.max():.0f}"


def order_amount_positive():
    """Case: every order amount is above zero."""
    amount = orders()["order_amount"]
    assert amount.notna().all() and (amount > 0).all(), "some order amounts are blank, zero or negative"
    return f"min {amount.min():.2f}, max {amount.max():.2f}"


def order_datetime_valid():
    """Case: every order date and time parses and falls inside the data window."""
    parsed = pd.to_datetime(orders()["order_datetime"], format=DATE_FORMAT, errors="coerce")
    assert parsed.notna().all(), f"{int(parsed.isna().sum())} unreadable date and time values"
    assert parsed.min() >= pd.Timestamp(FIRST_DAY), f"earliest {parsed.min()} is before {FIRST_DAY}"
    assert parsed.max() < pd.Timestamp(LAST_DAY) + pd.Timedelta(days=1), f"latest {parsed.max()} is after {LAST_DAY}"
    return f"{parsed.min():%Y-%m-%d} to {parsed.max():%Y-%m-%d}"


def values_in_set(file_name, column, allowed):
    """Case: every value of `column` is one of the allowed values."""
    def run():
        values = set(table(file_name)[column].dropna().unique())
        unknown = values - allowed
        assert not unknown, f"unexpected values {sorted(unknown)}"
        return f"{len(values)} distinct values, all allowed"
    return run


def rating_flag_matches_rating():
    """Case: rating_missing is True exactly when the rating is blank."""
    df = orders()
    wrong = int((df["rating_missing"].astype(bool) != df["rating"].isna()).sum())
    assert wrong == 0, f"{wrong} rows where rating_missing disagrees with rating"
    return "flag agrees with rating on every row"


def long_flag_matches_iqr_rule():
    """Case: long_delivery is blank without a time, and otherwise follows Q3 + 1.5 x IQR."""
    df = orders()
    times = df["delivery_time_min"]
    q1, q3 = times.dropna().quantile([0.25, 0.75])
    limit = q3 + 1.5 * (q3 - q1)
    flag = df["long_delivery"].map({"True": True, "False": False})
    assert (flag.isna() == times.isna()).all(), "long_delivery is blank on rows that have a time, or the reverse"
    wrong = int((flag.dropna().astype(bool) != (times.dropna() > limit)).sum())
    assert wrong == 0, f"{wrong} rows disagree with the IQR rule (limit {limit:.1f} min)"
    return f"limit {limit:.1f} min, {int(flag.sum())} long deliveries"


def clean_rows_reconcile_with_log():
    """Case: raw rows = clean + review + removed duplicates, as the cleaning log says."""
    log = table("data_quality_log.csv").set_index("issue")["rows_affected"]
    raw = int(log["Rows loaded (orders.csv)"])
    review = len(pd.read_csv(need(CLEAN / "orders_review.csv")))
    removed = len(pd.read_csv(need(CLEAN / "removed_duplicates.csv")))
    clean = len(orders())
    assert raw == clean + review + removed, f"{raw:,} raw rows but {clean:,} + {review:,} + {removed:,} = {clean + review + removed:,}"
    assert int(log["Rows in orders_clean.csv"]) == clean, "log says a different number of clean rows"
    return f"{raw:,} = {clean:,} clean + {review:,} review + {removed:,} duplicates"


add_case("value ranges", "rating is a whole number from 1 to 5 (blank allowed)", rating_in_range)
add_case("value ranges", "delivery_time_min is above 0 (blank allowed)", delivery_time_positive)
add_case("value ranges", "order_amount is above 0", order_amount_positive)
add_case("value ranges", "order_datetime is valid and inside the data window", order_datetime_valid)
add_case("value ranges", "orders area is one of the 5 areas", values_in_set("orders_clean.csv", "area", AREAS))
add_case("value ranges", "restaurants area is one of the 5 areas", values_in_set("restaurants_clean.csv", "area", AREAS))
add_case("value ranges", "customers area is one of the 5 areas", values_in_set("customers_clean.csv", "area", AREAS))
add_case("value ranges", "restaurant cuisine is one of the 5 cuisines", values_in_set("restaurants_clean.csv", "cuisine", CUISINES))
add_case("value ranges", "rating_missing agrees with rating", rating_flag_matches_rating)
add_case("value ranges", "long_delivery follows the IQR rule", long_flag_matches_iqr_rule)
add_case("value ranges", "raw rows = clean + review + removed duplicates", clean_rows_reconcile_with_log)


def sql_range(name, query, what):
    """Case: a database query that counts rule-breaking rows returns 0."""
    def run():
        bad = sql_one(query)
        assert bad == 0, f"{bad} rows {what}"
        return "no rows break the rule"
    add_case("value ranges", name, run)


sql_range("database fact_orders: rating is 1 to 5 or NULL",
          "SELECT COUNT(*) FROM fact_orders WHERE rating IS NOT NULL AND (rating < 1 OR rating > 5)", "have a rating outside 1 to 5")
sql_range("database fact_orders: delivery_time_min is above 0 or NULL",
          "SELECT COUNT(*) FROM fact_orders WHERE delivery_time_min IS NOT NULL AND delivery_time_min <= 0", "have a delivery time of zero or less")
sql_range("database fact_orders: order_amount is above 0",
          "SELECT COUNT(*) FROM fact_orders WHERE order_amount <= 0", "have an amount of zero or less")
sql_range("database fact_orders: time_key is an hour from 0 to 23",
          "SELECT COUNT(*) FROM fact_orders WHERE time_key < 0 OR time_key > 23", "have an hour outside 0 to 23")


# ------------------------------------------------ 4. Python vs SQL totals
def py_total(label, python_value, query, tolerance=0):
    """Register a case comparing a pandas figure with a SQL figure."""
    def run():
        return same_number(label, float(python_value()), float(sql_one(query)), tolerance)
    add_case("Python vs SQL totals", f"{label}", run)


py_total("order count", lambda: len(orders()), "SELECT COUNT(*) FROM fact_orders")
py_total("total revenue", lambda: orders()["order_amount"].sum(), "SELECT SUM(order_amount) FROM fact_orders", MONEY_TOLERANCE)
py_total("rated orders", lambda: orders()["rating"].notna().sum(), "SELECT COUNT(rating) FROM fact_orders")
py_total("average rating", lambda: orders()["rating"].mean(), "SELECT AVG(rating) FROM fact_orders", RATIO_TOLERANCE)
py_total("orders with no usable rating", lambda: orders()["rating_missing"].astype(bool).sum(),
         "SELECT SUM(rating_missing) FROM fact_orders")
py_total("average delivery time", lambda: orders()["delivery_time_min"].mean(),
         "SELECT AVG(delivery_time_min) FROM fact_orders", RATIO_TOLERANCE)
py_total("long deliveries", lambda: (orders()["long_delivery"] == "True").sum(),
         "SELECT SUM(long_delivery) FROM fact_orders")


def orders_per_region_match():
    """Case: orders per region are the same in pandas and SQL."""
    merged = orders().merge(table("restaurants_clean.csv")[["restaurant_name", "area"]],
                            left_on="restaurant", right_on="restaurant_name", suffixes=("", "_restaurant"))
    python = merged.groupby("area_restaurant").size().to_dict()
    database = dict(sql("SELECT r.area, COUNT(*) FROM fact_orders f "
                        "JOIN dim_restaurant r ON r.restaurant_key = f.restaurant_key GROUP BY r.area"))
    assert python == database, f"Python {python} but SQL {database}"
    return ", ".join(f"{k} {v:,}" for k, v in sorted(python.items()))


def revenue_per_month_match():
    """Case: revenue per month is the same in pandas and SQL."""
    month = pd.to_datetime(orders()["order_datetime"]).dt.strftime("%Y-%m")
    python = orders().groupby(month)["order_amount"].sum().round(2).to_dict()
    database = {m: round(v, 2) for m, v in sql(
        "SELECT substr(full_date, 1, 7), SUM(order_amount) FROM fact_orders f "
        "JOIN dim_date d ON d.date_key = f.date_key GROUP BY 1")}
    assert python.keys() == database.keys(), f"months differ: {sorted(python)} vs {sorted(database)}"
    worst = max(abs(python[m] - database[m]) for m in python)
    assert worst <= MONEY_TOLERANCE, f"largest monthly difference {worst:.4f}"
    return f"{len(python)} months agree"


def saved_query_result_matches():
    """Case: the saved SQL result q5_monthly_rating_trend.csv adds up to the Python order count."""
    q5 = pd.read_csv(need(RESULTS / "q5_monthly_rating_trend.csv"))
    assert int(q5["orders"].sum()) == len(orders()), f"q5 orders add up to {int(q5['orders'].sum()):,}, Python has {len(orders()):,}"
    return f"q5 total {int(q5['orders'].sum()):,} = Python {len(orders()):,}"


def saved_missing_rate_matches():
    """Case: the saved SQL result q2 has the same overall missing-rating share as Python."""
    q2 = pd.read_csv(need(RESULTS / "q2_missing_ratings_by_restaurant.csv"))
    python = round(100 * orders()["rating_missing"].astype(bool).mean(), 2)
    assert abs(q2["overall_missing_pct"].iloc[0] - python) < 0.005, f"q2 {q2['overall_missing_pct'].iloc[0]} but Python {python}"
    return f"{python}% in both"


def kpi_file_matches():
    """Case: reports/kpis.json has the same order count and revenue as the cleaned data."""
    kpis = json.loads(need(REPORTS / "kpis.json").read_text(encoding="utf-8"))
    assert kpis["orders"]["clean_orders"] == len(orders()), "kpis.json clean_orders differs from the data"
    assert abs(kpis["orders"]["total_revenue_rs"] - orders()["order_amount"].sum()) <= MONEY_TOLERANCE, "kpis.json revenue differs from the data"
    return f"{kpis['orders']['clean_orders']:,} orders, Rs {kpis['orders']['total_revenue_rs']:,.2f}"


add_case("Python vs SQL totals", "orders per region", orders_per_region_match)
add_case("Python vs SQL totals", "revenue per month", revenue_per_month_match)
add_case("Python vs SQL totals", "saved q5 result adds up to the Python order count", saved_query_result_matches)
add_case("Python vs SQL totals", "saved q2 missing-rating share equals Python", saved_missing_rate_matches)
add_case("Python vs SQL totals", "kpis.json equals the cleaned data", kpi_file_matches)


# ---------------------------------------------- 5. dimension matches
def csv_values_in_dimension(column, dim_file, dim_column):
    """Case: every value in an orders column exists in the dimension CSV."""
    def run():
        known = set(table(dim_file)[dim_column])
        orphans = set(orders()[column]) - known
        assert not orphans, f"{len(orphans)} {column} values not in {dim_file}, e.g. {sorted(orphans)[:3]}"
        return f"all {orders()[column].nunique():,} values found"
    return run


add_case("dimension matches", "every order restaurant is in restaurants_clean.csv",
         csv_values_in_dimension("restaurant", "restaurants_clean.csv", "restaurant_name"))
add_case("dimension matches", "every order customer is in customers_clean.csv",
         csv_values_in_dimension("customer_id", "customers_clean.csv", "customer_id"))


def fact_has_dimension(dimension, fact_key, dim_key):
    """Case: no fact row points to a missing row in a dimension table."""
    def run():
        orphans = sql_one(f"SELECT COUNT(*) FROM fact_orders f LEFT JOIN {dimension} d "
                          f"ON d.{dim_key} = f.{fact_key} WHERE d.{dim_key} IS NULL")
        assert orphans == 0, f"{orphans} fact rows have no matching {dimension} row"
        return f"all fact rows match {dimension}"
    return run


for dimension, key in [("dim_restaurant", "restaurant_key"), ("dim_customer", "customer_key"),
                       ("dim_date", "date_key"), ("dim_time", "time_key")]:
    add_case("dimension matches", f"every fact row has a {dimension} row", fact_has_dimension(dimension, key, key))


def foreign_key_check_clean():
    """Case: SQLite's own foreign key check finds nothing."""
    problems = sql("PRAGMA foreign_key_check")
    assert not problems, f"{len(problems)} foreign key violations, e.g. {problems[:2]}"
    return "no violations"


def date_key_matches_order_datetime():
    """Case: each fact row's date_key and time_key agree with its order_datetime."""
    bad = sql_one("SELECT COUNT(*) FROM fact_orders f JOIN dim_date d ON d.date_key = f.date_key "
                  "WHERE d.full_date <> substr(f.order_datetime, 1, 10) "
                  "OR f.time_key <> CAST(substr(f.order_datetime, 12, 2) AS INTEGER)")
    assert bad == 0, f"{bad} fact rows whose date or hour key disagrees with order_datetime"
    return "keys agree on every row"


add_case("dimension matches", "database foreign_key_check finds no violations", foreign_key_check_clean)
add_case("dimension matches", "date_key and time_key agree with order_datetime", date_key_matches_order_datetime)


# ----------------------------------------------------------------- runner
def run_all(save=True):
    """Run every case, print PASS or FAIL, save the results CSV and return the number of failures."""
    rows = []
    for number, (category, name, func) in enumerate(CASES, start=1):
        try:
            details, status = func() or "", "PASS"
        except AssertionError as problem:
            details, status = str(problem), "FAIL"
        except Exception as problem:  # a crash is a failed test, not a stopped run
            details, status = f"{type(problem).__name__}: {problem}", "FAIL"
        rows.append({"test_id": f"T{number:02d}", "category": category, "test_case": name,
                     "status": status, "details": details})
        print(f"{status}  T{number:02d}  [{category}] {name}" + (f"  ({details})" if details else ""))
    failed = sum(r["status"] == "FAIL" for r in rows)
    if save:
        REPORTS.mkdir(exist_ok=True)
        pd.DataFrame(rows).to_csv(REPORTS / "test_results.csv", index=False)
    print(f"\n{len(rows) - failed} passed, {failed} failed, {len(rows)} total")
    if save:
        print(f"Saved {(REPORTS / 'test_results.csv').relative_to(BASE)}")
    return failed


def test_pipeline():
    """pytest entry point: fails if any case fails."""
    assert run_all() == 0


if __name__ == "__main__":
    sys.exit(1 if run_all() else 0)
