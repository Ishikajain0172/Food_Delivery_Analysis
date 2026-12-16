-- Star schema for Food Delivery Analysis (SQLite)
-- Grain of fact_orders: one valid, cleaned order.
-- Run in SQLite with:  sqlite3 data/clean/food_delivery_star.db < sql/schema_star.sql
-- SQLite does not enforce foreign keys unless this is switched on for EVERY connection:
PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------- dimensions

CREATE TABLE dim_restaurant (
    restaurant_key   INTEGER PRIMARY KEY,                 -- surrogate key
    restaurant_id    TEXT    NOT NULL UNIQUE,             -- source ID, e.g. R001
    restaurant_name  TEXT    NOT NULL UNIQUE,
    cuisine          TEXT    NOT NULL
        CHECK (cuisine IN ('North Indian','South Indian','Chinese','Pizza','Biryani')),
    area             TEXT    NOT NULL
        CHECK (area IN ('North','South','East','West','Central'))
);

CREATE TABLE dim_customer (
    customer_key     INTEGER PRIMARY KEY,                 -- surrogate key
    customer_id      TEXT    NOT NULL UNIQUE,             -- source ID, e.g. C00001
    home_area        TEXT    NOT NULL
        CHECK (home_area IN ('North','South','East','West','Central')),
    signup_date      TEXT                                  -- ISO date, empty if unknown
        CHECK (signup_date IS NULL
               OR signup_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]')
);

CREATE TABLE dim_date (
    date_key         INTEGER PRIMARY KEY,                 -- YYYYMMDD, e.g. 20260608
    full_date        TEXT    NOT NULL UNIQUE
        CHECK (full_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    year_num         INTEGER NOT NULL CHECK (year_num BETWEEN 2000 AND 2100),
    month_num        INTEGER NOT NULL CHECK (month_num BETWEEN 1 AND 12),
    month_name       TEXT    NOT NULL,
    day_of_month     INTEGER NOT NULL CHECK (day_of_month BETWEEN 1 AND 31),
    weekday_num      INTEGER NOT NULL CHECK (weekday_num BETWEEN 1 AND 7),  -- 1 = Monday
    weekday_name     TEXT    NOT NULL,
    is_weekend       INTEGER NOT NULL CHECK (is_weekend IN (0, 1)),
    CHECK (date_key = year_num * 10000 + month_num * 100 + day_of_month)
);

CREATE TABLE dim_time (                                    -- one row per hour of day
    time_key         INTEGER PRIMARY KEY CHECK (time_key BETWEEN 0 AND 23),  -- = hour
    hour_label       TEXT    NOT NULL,                     -- e.g. '13:00-13:59'
    day_part         TEXT    NOT NULL
        CHECK (day_part IN ('Morning','Afternoon','Evening','Night'))
);

-- ---------------------------------------------------------------------- fact

CREATE TABLE fact_orders (
    order_id           TEXT    PRIMARY KEY,                -- degenerate dimension
    date_key           INTEGER NOT NULL REFERENCES dim_date (date_key),
    time_key           INTEGER NOT NULL REFERENCES dim_time (time_key),
    restaurant_key     INTEGER NOT NULL REFERENCES dim_restaurant (restaurant_key),
    customer_key       INTEGER NOT NULL REFERENCES dim_customer (customer_key),
    order_datetime     TEXT    NOT NULL
        CHECK (order_datetime GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'),
    order_amount       REAL    NOT NULL CHECK (order_amount > 0),
    delivery_time_min  INTEGER CHECK (delivery_time_min > 0),          -- NULL = missing
    rating             INTEGER CHECK (rating BETWEEN 1 AND 5),         -- NULL = missing
    rating_missing     INTEGER NOT NULL CHECK (rating_missing IN (0, 1)),
    long_delivery      INTEGER CHECK (long_delivery IN (0, 1)),        -- NULL if no time
    -- flags must agree with the values they describe
    CHECK ((rating IS NULL AND rating_missing = 1)
        OR (rating IS NOT NULL AND rating_missing = 0)),
    CHECK ((delivery_time_min IS NULL AND long_delivery IS NULL)
        OR (delivery_time_min IS NOT NULL AND long_delivery IS NOT NULL))
);

-- SQLite and Oracle do not index foreign keys automatically.
CREATE INDEX ix_fact_date       ON fact_orders (date_key);
CREATE INDEX ix_fact_time       ON fact_orders (time_key);
CREATE INDEX ix_fact_restaurant ON fact_orders (restaurant_key);
CREATE INDEX ix_fact_customer   ON fact_orders (customer_key);
