-- Business queries for Food Delivery Analysis (SQLite)
-- load_and_query.py runs each block that starts with "-- name:" and saves the result
-- as data/results/<name>.csv. Keep one statement per block, and do not use the
-- semicolon character anywhere except at the end of a statement.
--
-- Lines starting with "-- ORACLE:" mark what differs in Oracle (not run on Oracle here).
-- General Oracle points for every query:
--   * Do not write AS before a table alias (these queries already avoid it).
--   * Oracle treats an empty string as NULL, so loaded empty text becomes NULL.
--   * With ORDER BY ... DESC, Oracle puts NULLs first and SQLite puts them last.


-- name: q1_duplicate_impact_by_area
-- Q1. How many duplicate orders were removed, and how much would they inflate orders and revenue?
-- Uses: JOIN, GROUP BY, window function.
-- ORACLE: no change.
SELECT COALESCE(r.area, 'Unknown (no restaurant name)')                       AS area,
       COUNT(*)                                                               AS duplicate_rows,
       ROUND(SUM(d.order_amount), 2)                                          AS duplicate_revenue,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM fact_orders), 2)        AS pct_of_clean_orders,
       ROUND(100.0 * SUM(d.order_amount)
             / (SELECT SUM(order_amount) FROM fact_orders), 2)                AS pct_of_clean_revenue,
       SUM(COUNT(*)) OVER ()                                                  AS total_duplicate_rows
FROM audit_removed_duplicates d
LEFT JOIN dim_restaurant r ON r.restaurant_name = d.restaurant
GROUP BY COALESCE(r.area, 'Unknown (no restaurant name)')
ORDER BY duplicate_rows DESC;


-- name: q2_missing_ratings_by_restaurant
-- Q2. What percentage of orders have no usable rating, overall and for each restaurant?
-- Missing includes invalid ratings that were set to empty during cleaning.
-- Uses: JOIN, GROUP BY, window function over aggregates.
-- ORACLE: no change.
SELECT r.restaurant_name,
       r.cuisine,
       COUNT(*)                                                         AS orders,
       SUM(f.rating_missing)                                            AS missing_ratings,
       ROUND(100.0 * SUM(f.rating_missing) / COUNT(*), 2)               AS missing_rating_pct,
       ROUND(100.0 * SUM(SUM(f.rating_missing)) OVER ()
             / SUM(COUNT(*)) OVER (), 2)                                AS overall_missing_pct
FROM fact_orders f
JOIN dim_restaurant r ON r.restaurant_key = f.restaurant_key
GROUP BY r.restaurant_key, r.restaurant_name, r.cuisine
ORDER BY missing_rating_pct DESC, orders DESC;


-- name: q3_rating_by_delivery_band
-- Q3. How do average rating and missing ratings differ across delivery-time bands?
-- Long = flagged by the IQR rule in clean_data.py. Uses: CASE, GROUP BY.
-- The band is built in a subquery because Oracle does not allow a column alias in GROUP BY.
-- ORACLE: no change.
SELECT delivery_band,
       COUNT(*)                                              AS orders,
       COUNT(rating)                                         AS rated_orders,
       SUM(rating_missing)                                   AS missing_ratings,
       ROUND(100.0 * SUM(rating_missing) / COUNT(*), 2)      AS missing_rating_pct,
       ROUND(AVG(rating), 2)                                 AS avg_rating
FROM (SELECT rating,
             rating_missing,
             CASE WHEN delivery_time_min IS NULL THEN '5. Time not recorded'
                  WHEN long_delivery = 1         THEN '4. Long (above IQR limit)'
                  WHEN delivery_time_min < 30    THEN '1. Under 30 min'
                  WHEN delivery_time_min < 45    THEN '2. 30 to 44 min'
                  ELSE                                '3. 45 min up to limit'
             END AS delivery_band
      FROM fact_orders) banded
GROUP BY delivery_band
ORDER BY delivery_band;


-- name: q4_long_deliveries_by_daypart_area
-- Q3 (business). What share of deliveries are very long, and where and when do they happen?
-- Only orders with a valid delivery time are counted. Uses: JOIN, GROUP BY, CASE.
-- ORACLE: no change.
SELECT t.day_part,
       r.area,
       COUNT(*)                                                  AS orders_with_time,
       SUM(f.long_delivery)                                      AS long_deliveries,
       ROUND(100.0 * SUM(f.long_delivery) / COUNT(*), 2)         AS long_share_pct,
       CASE WHEN 100.0 * SUM(f.long_delivery) / COUNT(*) >= 7 THEN 'High'
            WHEN 100.0 * SUM(f.long_delivery) / COUNT(*) >= 4 THEN 'Medium'
            ELSE 'Low'
       END                                                       AS long_level
FROM fact_orders f
JOIN dim_time t       ON t.time_key = f.time_key
JOIN dim_restaurant r ON r.restaurant_key = f.restaurant_key
WHERE f.long_delivery IS NOT NULL
GROUP BY t.day_part, r.area
ORDER BY long_share_pct DESC, orders_with_time DESC;


-- name: q5_monthly_rating_trend
-- Q5 (extra). Is the average rating going up or down from month to month?
-- Uses: JOIN, GROUP BY, LAG, CASE.
-- ORACLE: no change (LAG works the same).
WITH monthly AS (
    SELECT d.year_num,
           d.month_num,
           d.month_name,
           COUNT(*)                  AS orders,
           COUNT(f.rating)           AS rated_orders,
           ROUND(AVG(f.rating), 3)   AS avg_rating
    FROM fact_orders f
    JOIN dim_date d ON d.date_key = f.date_key
    GROUP BY d.year_num, d.month_num, d.month_name
)
SELECT year_num,
       month_num,
       month_name,
       orders,
       LAG(orders) OVER (ORDER BY year_num, month_num)                         AS prev_month_orders,
       rated_orders,
       avg_rating,
       LAG(avg_rating) OVER (ORDER BY year_num, month_num)                     AS prev_month_avg_rating,
       ROUND(avg_rating - LAG(avg_rating) OVER (ORDER BY year_num, month_num), 3) AS rating_change,
       CASE WHEN LAG(avg_rating) OVER (ORDER BY year_num, month_num) IS NULL THEN 'First month'
            WHEN avg_rating > LAG(avg_rating) OVER (ORDER BY year_num, month_num) THEN 'Up'
            WHEN avg_rating < LAG(avg_rating) OVER (ORDER BY year_num, month_num) THEN 'Down'
            ELSE 'No change'
       END                                                                     AS trend
FROM monthly
ORDER BY year_num, month_num;


-- name: q6_restaurant_ranking_after_cleaning
-- Q4. Which restaurants rank highest and lowest after cleaning?
-- Eligible = at least 30 rated orders. Ties are broken by more rated orders.
-- Median delivery time is left to Power BI. Uses: JOIN, GROUP BY, RANK window function.
-- ORACLE: could add MEDIAN(f.delivery_time_min) as median_delivery_min (SQLite has no MEDIAN).
WITH per_restaurant AS (
    SELECT r.restaurant_name,
           r.cuisine,
           r.area,
           COUNT(*)                     AS orders,
           COUNT(f.rating)              AS rated_orders,
           AVG(f.rating)                AS avg_rating_exact,
           AVG(f.delivery_time_min)     AS avg_delivery_exact
    FROM fact_orders f
    JOIN dim_restaurant r ON r.restaurant_key = f.restaurant_key
    GROUP BY r.restaurant_key, r.restaurant_name, r.cuisine, r.area
    HAVING COUNT(f.rating) >= 30
)
SELECT RANK() OVER (ORDER BY avg_rating_exact DESC, rated_orders DESC) AS rank_after,
       restaurant_name,
       cuisine,
       area,
       orders,
       rated_orders,
       ROUND(avg_rating_exact, 3)    AS avg_rating,
       ROUND(avg_delivery_exact, 1)  AS avg_delivery_min
FROM per_restaurant
ORDER BY rank_after, restaurant_name;


-- name: q7_ranking_before_vs_after
-- Q4 (continued). Does the ranking change after cleaning?
-- Before = raw orders, names exactly as written, every row counted, ratings 1 to 5 only.
-- Uses: JOIN, GROUP BY, CASE, RANK window function.
-- ORACLE: replace CAST(rating AS REAL) with CAST(rating AS NUMBER) (Oracle has no REAL in CAST).
WITH raw_rated AS (
    SELECT restaurant                      AS restaurant_as_written,
           COUNT(*)                        AS rated_orders,
           AVG(CAST(rating AS REAL))       AS avg_rating_exact
    FROM audit_raw_orders
    WHERE rating IN ('1', '2', '3', '4', '5')
    GROUP BY restaurant
    HAVING COUNT(*) >= 30
),
rank_raw_cte AS (
    SELECT restaurant_as_written,
           RANK() OVER (ORDER BY avg_rating_exact DESC, rated_orders DESC) AS rank_before
    FROM raw_rated
),
clean_rated AS (
    SELECT r.restaurant_name,
           COUNT(f.rating)  AS rated_orders,
           AVG(f.rating)    AS avg_rating_exact
    FROM fact_orders f
    JOIN dim_restaurant r ON r.restaurant_key = f.restaurant_key
    GROUP BY r.restaurant_key, r.restaurant_name
    HAVING COUNT(f.rating) >= 30
),
rank_clean_cte AS (
    SELECT restaurant_name,
           RANK() OVER (ORDER BY avg_rating_exact DESC, rated_orders DESC) AS rank_after
    FROM clean_rated
)
SELECT c.restaurant_name,
       b.rank_before,
       c.rank_after,
       b.rank_before - c.rank_after AS places_gained,
       CASE WHEN b.rank_before IS NULL            THEN 'Not eligible before cleaning'
            WHEN b.rank_before > c.rank_after     THEN 'Moved up'
            WHEN b.rank_before < c.rank_after     THEN 'Moved down'
            ELSE                                       'No change'
       END AS rank_movement
FROM rank_clean_cte c
LEFT JOIN rank_raw_cte b ON b.restaurant_as_written = c.restaurant_name
ORDER BY c.rank_after, c.restaurant_name;
