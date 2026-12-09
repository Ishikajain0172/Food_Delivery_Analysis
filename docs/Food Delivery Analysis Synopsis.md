# Food Delivery Analysis: Project Synopsis

**Domain:** Travel, Transport and Food

## Problem

Food delivery platforms use order data to check service quality and restaurant performance. Missing ratings, very long delivery times and duplicate orders can make the results wrong. This project cleans and studies the data to help the platform make better decisions.

## Objectives

1. Remove all duplicate orders using clear matching rules and report row counts before and after.
2. Find the percentage of missing ratings, overall and by restaurant, without filling them with zero.
3. Flag very long deliveries using the IQR rule (a standard outlier test) and compare their ratings with other orders.
4. Rank restaurants with at least 30 rated orders in Power BI, before and after cleaning.

## Scope

- **In:** data cleaning, analysis of ratings and delivery times, restaurant ranking and a dashboard.
- **Out:** live data, mobile or web apps, route planning and machine learning predictions.

## Data source

A public food delivery dataset (name and link: to be added). Needed fields: order ID, restaurant, order date and time, delivery time and rating. These will be checked before the dataset is finalised.

## Tools

- **Python:** data cleaning.
- **SQL:** ratings and delivery-time queries on the cleaned data, using SQLite.
- **Power BI:** restaurant ranking dashboard with average rating, order count and median delivery time.

## Deliverables

Cleaned dataset, Python code, SQL queries, Power BI dashboard, cleaning log and a short final report.

## 6-week plan

| Week | Work | Output |
| --- | --- | --- |
| 1 | Choose dataset, check required fields and explore it in Python | Data summary |
| 2 | Handle duplicates and missing ratings in Python and log each change | Cleaned dataset |
| 3 | Query delivery times in SQL and flag long ones | Delivery analysis |
| 4 | Query ratings in SQL and compare rankings before and after cleaning | Findings and ranking table |
| 5 | Build the Power BI dashboard | Dashboard |
| 6 | Check results, write report, prepare presentation | Final submission |

## Expected outcome

A clean dataset and a simple dashboard that show data quality problems, long delivery patterns and restaurant rankings, so the platform knows where to improve.
