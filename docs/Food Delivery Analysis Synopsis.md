# Food Delivery Analysis: Project Synopsis

**Domain:** Travel, Transport and Food

## Problem

Food delivery platforms use order data to check service quality and restaurant performance. Missing ratings, very long delivery times and duplicate orders can make the results wrong. This project builds a repeatable, tested way to clean and analyse order data, so the platform can make better decisions.

## Objectives

1. Remove duplicates, set aside conflicting records, fix inconsistent text and invalid values, and report row counts before and after.
2. Find the percentage of missing ratings, overall and by restaurant, without filling them with zero.
3. Flag very long deliveries using the IQR rule (a standard outlier test) and compare their ratings with other orders.
4. Rank restaurants with at least 30 rated orders, before and after cleaning, and show the ranking in Power BI.

## Scope

- **In:** synthetic data generation, data cleaning, a SQLite star schema, SQL queries, KPIs and charts, a Jupyter notebook, a Power BI dashboard, an Excel Power Query version, and automated tests.
- **Out:** real or live data, mobile or web apps, route planning and machine learning predictions.

## Data source

A synthetic dataset generated in Python with a fixed seed (42): 10,350 order rows (10,000 order IDs), 50 restaurants and 2,000 customers. Known data-quality problems are added on purpose, with a separate answer key, so the cleaning can be tested. All data is invented, so findings do not describe real businesses.

## Tools

- **Python (pandas, matplotlib):** data generation, cleaning, KPIs, charts and tests. A Jupyter notebook explains each step.
- **SQL (SQLite):** a star schema (one fact table and four dimension tables) and 7 queries on ratings and delivery times.
- **Power BI:** a 3-page dashboard with restaurant ranking, built on the cleaned CSV files.
- **Excel:** the same cleaning with Power Query, pivot tables and a slicer dashboard, used to cross-check the Python results.

## Deliverables

Raw and cleaned datasets, Python code, SQL schema and queries, data-quality log, KPI file and charts, Jupyter notebook, Power BI dashboard and theme, Excel workbook, test script with results, and a final report.

## 6-week plan

| Week | Work | Output |
| --- | --- | --- |
| 1 | Generate the dataset, write the data dictionary and explore the data | Raw data and dictionary |
| 2 | Clean the data in Python and log each change | Cleaned data and quality log |
| 3 | Build the SQLite star schema and run the SQL queries | Database and query results |
| 4 | Compute KPIs and charts, and write the notebook | KPI file, charts, notebook |
| 5 | Build the Power BI dashboard and the Excel version | Dashboard and workbook |
| 6 | Run the tests, write the final report and prepare the presentation | Test results and final submission |

## Expected outcome

A tested cleaning pipeline and a simple dashboard that show data quality problems, long-delivery patterns and restaurant rankings. On the synthetic data, cleaning turns 10,350 raw rows into 9,883 clean orders, with 167 set aside for review and 300 duplicates removed. All 52 automated tests pass. The same method could later be applied to real platform data.
