"""Compute KPIs and draw four charts from the cleaned data.

Reads  data/clean/*.csv
Writes reports/kpis.json and reports/charts/*.png

Run from the project folder (after clean_data.py):  python analysis.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # draw to files only, no window needed
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MultipleLocator

BASE = Path(__file__).resolve().parent
CLEAN = BASE / "data" / "clean"
REPORTS = BASE / "reports"
CHARTS = REPORTS / "charts"

# Assumptions
# - Currency is rupees (the data does not say). Charts print it as "Rs".
# - "Region" means the restaurant's area. In this data it always equals the order's area.
# - "Category" means the restaurant's cuisine.
# - KPIs use cleaned orders only. Rows set aside for review and removed duplicates are
#   left out of order, revenue and rating figures and reported separately as data-quality KPIs.
# - Average rating uses rated orders only. Missing ratings are never counted as 0.
# - A restaurant is "eligible" for ranking with at least 30 rated orders (SRS definition).
# - A long delivery is one above Q3 + 1.5 x IQR of valid delivery times, as in clean_data.py.
# - Day parts match dim_time: Morning before 12:00, Afternoon 12:00-16:59,
#   Evening 17:00-20:59, Night from 21:00.
MIN_RATED_ORDERS = 30
DAY_PARTS = ["Morning", "Afternoon", "Evening", "Night"]
AREAS = ["Central", "East", "North", "South", "West"]

BLUE = "#2F6690"
ORANGE = "#D9622B"
GREY = "#6B7280"


def day_part(hour):
    """Name the part of the day for an hour (same rule as dim_time)."""
    if hour < 12:
        return "Morning"
    if hour < 17:
        return "Afternoon"
    if hour < 21:
        return "Evening"
    return "Night"


def load_data():
    """Read the cleaned files and join restaurant details onto each order."""
    for name in ("orders_clean.csv", "restaurants_clean.csv", "data_quality_log.csv"):
        if not (CLEAN / name).exists():
            raise SystemExit(f"Missing {CLEAN / name}. Run clean_data.py first.")
    orders = pd.read_csv(CLEAN / "orders_clean.csv", dtype={"long_delivery": "string"})
    orders["long_delivery"] = orders["long_delivery"].map({"True": 1, "False": 0}).astype("Int64")
    orders["order_datetime"] = pd.to_datetime(orders["order_datetime"])
    orders["month"] = orders["order_datetime"].dt.to_period("M")
    orders["day_part"] = orders["order_datetime"].dt.hour.map(day_part)
    restaurants = pd.read_csv(CLEAN / "restaurants_clean.csv")[
        ["restaurant_name", "cuisine", "area"]].rename(
        columns={"restaurant_name": "restaurant", "area": "region"})
    orders = orders.drop(columns="area").merge(restaurants, on="restaurant", how="left")
    if orders["region"].isna().any():
        raise SystemExit("Some orders have a restaurant that is not in restaurants_clean.csv")
    log = pd.read_csv(CLEAN / "data_quality_log.csv").set_index("issue")["rows_affected"]
    return orders, log


def compute_kpis(df, log):
    """Return all KPIs as a nested dictionary."""
    times = df["delivery_time_min"].dropna()
    q1, q3 = times.quantile([0.25, 0.75])
    limit = q3 + 1.5 * (q3 - q1)
    long_flagged = int(df["long_delivery"].sum())
    assert long_flagged == int((times > limit).sum()), "Long-delivery flag disagrees with the IQR rule"

    per_restaurant = df.groupby("restaurant")["rating"].agg(["count", "mean"])
    eligible = per_restaurant[per_restaurant["count"] >= MIN_RATED_ORDERS].sort_values(
        ["mean", "count"], ascending=False)
    long_orders = df[df["long_delivery"] == 1]
    other_orders = df[df["long_delivery"] == 0]
    raw_rows = int(log["Rows loaded (orders.csv)"])

    def r(value, digits=2):
        return round(float(value), digits)

    return {
        "orders": {
            "clean_orders": len(df),
            "total_revenue_rs": r(df["order_amount"].sum()),
            "avg_order_value_rs": r(df["order_amount"].mean()),
        },
        "ratings": {
            "rated_orders": int(df["rating"].notna().sum()),
            "avg_rating": r(df["rating"].mean(), 3),
            "missing_rating_pct": r(100 * df["rating_missing"].mean()),
        },
        "delivery": {
            "orders_with_delivery_time": len(times),
            "avg_delivery_min": r(times.mean(), 1),
            "median_delivery_min": r(times.median(), 1),
            "long_delivery_limit_min": r(limit, 1),
            "long_deliveries": long_flagged,
            "long_delivery_pct": r(100 * long_flagged / len(times)),
            "avg_rating_long": r(long_orders["rating"].mean(), 2),
            "avg_rating_other": r(other_orders["rating"].mean(), 2),
            "rating_gap_long_vs_other": r(long_orders["rating"].mean() - other_orders["rating"].mean(), 2),
        },
        "restaurants": {
            "restaurants_with_orders": int(df["restaurant"].nunique()),
            "eligible_for_ranking": len(eligible),
            "top_restaurant": eligible.index[0],
            "top_restaurant_avg_rating": r(eligible["mean"].iloc[0], 3),
            "bottom_eligible_restaurant": eligible.index[-1],
            "bottom_eligible_avg_rating": r(eligible["mean"].iloc[-1], 3),
        },
        "data_quality": {
            "raw_order_rows": raw_rows,
            "duplicate_rows_removed": int(log["Exact duplicate orders"]),
            "rows_set_aside_for_review": int(log["Rows in orders_review.csv"]),
            "clean_rows": len(df),
            "clean_rows_pct_of_raw": r(100 * len(df) / raw_rows),
        },
    }


def style_axes(ax):
    """Light, uncluttered axes."""
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#E5E7EB", linewidth=0.8)
    ax.set_axisbelow(True)


def save(fig, name):
    """Save a figure as a PNG and close it."""
    fig.tight_layout()
    fig.savefig(CHARTS / name, dpi=150, facecolor="white")
    plt.close(fig)


def chart_monthly(df):
    """Chart 1: orders (bars) and average rating (line) by month."""
    m = df.groupby("month").agg(orders=("order_id", "count"), rating=("rating", "mean"))
    labels = [p.strftime("%b %Y") for p in m.index]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.bar(labels, m["orders"], color=BLUE, width=0.6, label="Orders")
    ax.set_xlabel("Month")
    ax.set_ylabel("Orders (count)")
    ax.set_ylim(0, m["orders"].max() * 1.25)
    style_axes(ax)
    ax2 = ax.twinx()
    ax2.plot(labels, m["rating"], color=ORANGE, marker="o", linewidth=2.2, label="Average rating")
    for x, y in zip(labels, m["rating"]):
        ax2.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, 8),
                     ha="center", fontsize=9, color=ORANGE)
    ax2.set_ylim(3.0, 4.5)  # axis starts at 3.0 so the line is not stretched
    ax2.set_ylabel("Average rating (1 to 5, axis starts at 3.0)")
    ax2.spines[["top"]].set_visible(False)
    handles = [ax.patches[0], ax2.lines[0]]
    ax.legend(handles, ["Orders", "Average rating"], loc="upper left", frameon=False)
    ax.set_title("Monthly orders and average rating, Jun to Nov 2026", fontsize=13, weight="bold")
    save(fig, "01_monthly_trend.png")


def chart_region(df):
    """Chart 2: orders by region, labelled with the average rating."""
    g = df.groupby("region").agg(orders=("order_id", "count"), rating=("rating", "mean")) \
          .sort_values("orders", ascending=False)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    bars = ax.bar(g.index, g["orders"], color=BLUE, width=0.6)
    for bar, (orders, rating) in zip(bars, g[["orders", "rating"]].values):
        ax.annotate(f"{int(orders):,} orders\nrating {rating:.2f}",
                    (bar.get_x() + bar.get_width() / 2, orders),
                    textcoords="offset points", xytext=(0, 5), ha="center", fontsize=9)
    ax.set_ylim(0, g["orders"].max() * 1.18)
    ax.set_xlabel("Region (restaurant area)")
    ax.set_ylabel("Orders (count)")
    style_axes(ax)
    ax.set_title("Orders by region, with average rating", fontsize=13, weight="bold")
    save(fig, "02_by_region.png")


def chart_category(df):
    """Chart 3: revenue by cuisine, labelled with the average rating."""
    g = df.groupby("cuisine").agg(revenue=("order_amount", "sum"), rating=("rating", "mean")) \
          .sort_values("revenue")
    fig, ax = plt.subplots(figsize=(9, 5.5))
    bars = ax.barh(g.index, g["revenue"], color=BLUE, height=0.6)
    for bar, (revenue, rating) in zip(bars, g[["revenue", "rating"]].values):
        ax.annotate(f"Rs {revenue / 1e6:.2f}M, rating {rating:.2f}",
                    (revenue, bar.get_y() + bar.get_height() / 2),
                    textcoords="offset points", xytext=(6, 0), va="center", fontsize=9)
    ax.set_xlim(0, g["revenue"].max() * 1.3)
    ax.xaxis.set_major_locator(MultipleLocator(500_000))  # ticks every 0.5M so labels are exact
    ax.xaxis.set_major_formatter(lambda x, _: f"{x / 1e6:.1f}M")
    ax.set_xlabel("Revenue (Rs millions, clean orders)")
    ax.set_ylabel("Cuisine")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", color="#E5E7EB", linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title("Revenue by cuisine, with average rating", fontsize=13, weight="bold")
    save(fig, "03_by_category.png")


def chart_problem_area(df, limit):
    """Chart 4: heatmap of long-delivery share by time of day and region."""
    timed = df[df["long_delivery"].notna()].assign(
        long_delivery=lambda d: d["long_delivery"].astype(float))
    share = timed.pivot_table(index="day_part", columns="region", values="long_delivery",
                              aggfunc="mean").reindex(index=DAY_PARTS, columns=AREAS) * 100
    count = timed.pivot_table(index="day_part", columns="region", values="long_delivery",
                              aggfunc="count").reindex(index=DAY_PARTS, columns=AREAS)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    image = ax.imshow(share.values, cmap="OrRd", vmin=0, aspect="auto")
    ax.set_xticks(range(len(AREAS)), AREAS)
    ax.set_yticks(range(len(DAY_PARTS)), DAY_PARTS)
    cutoff = np.nanmax(share.values) * 0.75  # white text only on the darkest cells
    for i in range(len(DAY_PARTS)):
        for j in range(len(AREAS)):
            value = share.values[i, j]
            ax.text(j, i, f"{value:.1f}%\n(n={int(count.values[i, j])})", ha="center",
                    va="center", fontsize=9, color="white" if value > cutoff else "black")
    bar = fig.colorbar(image, ax=ax)
    bar.set_label("Long deliveries (% of orders with a delivery time)")
    ax.set_xlabel("Region (restaurant area)")
    ax.set_ylabel("Time of day")
    ax.set_title(f"Problem area: where deliveries take over {limit:.1f} minutes",
                 fontsize=13, weight="bold")
    save(fig, "04_problem_area_long_deliveries.png")


def main():
    """Compute the KPIs and draw the charts."""
    REPORTS.mkdir(exist_ok=True)
    CHARTS.mkdir(exist_ok=True)
    df, log = load_data()
    kpis = compute_kpis(df, log)
    (REPORTS / "kpis.json").write_text(json.dumps(kpis, indent=2), encoding="utf-8")
    chart_monthly(df)
    chart_region(df)
    chart_category(df)
    chart_problem_area(df, kpis["delivery"]["long_delivery_limit_min"])
    print(json.dumps(kpis, indent=2))
    print(f"Saved {REPORTS / 'kpis.json'} and 4 charts in {CHARTS}")


if __name__ == "__main__":
    main()
