# Software Requirements Specification: Food Delivery Analysis

**Domain:** Travel, Transport and Food

## 1. Introduction

### 1.1 Purpose
This document states what the Food Delivery Analysis system must do and how it will be tested. It is meant for the student developer, project guide and evaluators.

### 1.2 Problem
Missing ratings, very long delivery times and duplicate orders can give a delivery platform wrong results about service quality and restaurant performance.

### 1.3 Scope
- **In:** data generation, cleaning, a SQLite star schema, SQL analysis of ratings and delivery times, KPIs and charts, a Jupyter notebook, restaurant ranking in a Power BI dashboard, an Excel Power Query version and automated tests.
- **Out:** live data, mobile or web apps, route planning and machine learning predictions.

### 1.4 Terms

| Term | Meaning |
| --- | --- |
| Raw data | The dataset as downloaded, with no changes |
| Duplicate order | A repeated record with the same order ID and the same values in all other fields |
| Conflicting record | Records that share an order ID but differ in another field |
| Long delivery | Delivery time greater than Q3 + 1.5 × IQR |
| Rated order | An order with a valid rating |
| Eligible restaurant | A restaurant with at least 30 rated orders |

## 2. Overall description

The system is a batch pipeline: synthetic CSV files are generated and cleaned in Python, loaded into a SQLite star schema and queried with SQL, summarised as KPIs, charts and a notebook, and shown in a Power BI dashboard. An Excel Power Query workbook repeats the cleaning as a cross-check, and a test script checks the pipeline.

### 2.1 Users

| User | Need |
| --- | --- |
| Delivery platform manager | See restaurant rankings and delivery problems |
| Operations team | Find where long deliveries occur |
| Data analyst (student) | Run the cleaning and queries, and check results |
| Project guide or evaluator | Verify the method and outputs |

### 2.2 Assumptions
- The synthetic data is suitable for testing the method; it does not describe real businesses.
- Each row represents one order.
- Delivery time is in minutes, or can be converted to minutes.
- Ratings use a 1 to 5 scale.
- At least some restaurants have 30 or more rated orders. If not, the threshold will be revised and documented.

### 2.3 Constraints
- The project must be completed in 6 weeks.
- Tools are Python, SQL (SQLite), Power BI and Excel.
- Only synthetic data is used, generated with a fixed seed (42).
- Findings apply only to this dataset. Some patterns, such as lower ratings for long deliveries, are built into the generator.
- Power BI Desktop requires Windows.
- The Power BI and Excel steps are documented in guides and checked against expected values calculated in Python; they cannot be run by the test script.

## 3. Functional requirements

Priority: **High** means required for acceptance, **Medium** means expected, and **Low** means optional.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR1 | Load the raw CSV file in Python without changing the original file. | High |
| FR2 | Check that all required fields exist, and stop with a clear message if any is missing. | High |
| FR3 | Remove duplicate orders, keeping one copy of each. | High |
| FR4 | Move conflicting records to a separate review file and exclude them from the cleaned data. | High |
| FR5 | Flag missing ratings and keep them empty, without replacing them with zero or an average. | High |
| FR6 | Flag invalid values (rating outside the scale, delivery time of zero or less) and treat them as missing. | High |
| FR7 | Calculate the IQR limit from valid delivery times and flag long deliveries without deleting them. | High |
| FR8 | Record each cleaning step, its rule and the number of rows or values affected. | High |
| FR9 | Save the cleaned data as a CSV file and a SQLite table. | High |
| FR10 | Use SQL to report the percentage of missing ratings, overall and by restaurant. | High |
| FR11 | Use SQL to compare the average rating of long and other deliveries, and report the share of long deliveries. | High |
| FR12 | Rank eligible restaurants by average rating in Power BI, breaking ties by rated order count. | High |
| FR13 | Show order count, rated order count and median delivery time for each ranked restaurant. | High |
| FR14 | Compare restaurant ranks before and after cleaning. | High |
| FR15 | Let dashboard users filter by restaurant and order date. | Medium |
| FR16 | Show long deliveries by time of day. | Low |
| FR17 | Before analysis, remove extra spaces and standardise letter case in restaurant and area names, matching restaurants to the master list. | High |
| FR18 | Generate the raw CSV files in `data/raw` using a fixed seed, with a separate answer key of injected problems. | High |
| FR19 | Store the cleaned data in a SQLite star schema (one fact table, four dimension tables) with primary keys, foreign keys and CHECK constraints, and load the audit tables with it. | High |
| FR20 | Provide 7 SQL queries that use JOIN, GROUP BY, CASE and a window function, run them from Python and save each result as a CSV file. | High |
| FR21 | Compute the KPIs into `reports/kpis.json` and create 4 charts (monthly trend, region, category, problem area) as PNG files with titles and axis labels. | High |
| FR22 | Provide a Jupyter notebook with a markdown explanation before every code cell, ending with insights and recommendations that cite numbers. | Medium |
| FR23 | Provide a Power BI model (star schema, marked date table, DAX measures) and a 3-page report with one drill-through page. | High |
| FR24 | Provide an Excel Power Query version of the cleaning, pivot tables, a slicer dashboard and cross-check formulas. | Medium |
| FR25 | Provide an automated test script that checks duplicate keys, required fields, value ranges, Python totals against SQL totals and fact-to-dimension matches, prints PASS or FAIL per case and saves `reports/test_results.csv`. | High |

## 4. Non-functional requirements

| ID | Requirement | How it is measured |
| --- | --- | --- |
| NFR1 | **Accuracy:** dashboard figures match the data. | Overall totals and 5 sample restaurants match SQL results; averages agree to 2 decimal places. |
| NFR2 | **Reproducibility:** the same input gives the same output. | Two runs on the same file give identical row counts and values. |
| NFR3 | **Performance:** cleaning is fast enough for repeated use. | Cleaning finishes within 2 minutes for up to 100,000 rows on the student's laptop. |
| NFR4 | **Responsiveness:** the dashboard reacts quickly. | Each filter updates within 5 seconds in 5 trials. |
| NFR5 | **Usability:** a new user can read the dashboard. | At least 4 of 5 test users find the top-ranked restaurant within 1 minute. |
| NFR6 | **Maintainability:** code is easy to follow. | Every Python function has a docstring and every SQL query has a purpose comment. |
| NFR7 | **Privacy:** personal details are not exposed. | Cleaned files and dashboard contain no names, phone numbers, emails or street addresses of people. |
| NFR8 | **Testability:** the pipeline can be checked automatically. | The test script runs from the main folder, exits with an error when any case fails, and catches deliberately inserted errors (a duplicate order, a rating of 9, a blank customer ID, a missing dimension row, a changed SQL amount, a wrong time key). |

## 5. Data requirements

**Source:** synthetic data created by `generate_data.py` (seed 42).

| File | Rows | Use |
| --- | --- | --- |
| `data/raw/orders.csv` | 10,350 | Main input for cleaning and analysis |
| `data/raw/restaurants.csv` | 50 | Master list of restaurant names |
| `data/raw/customers.csv` | 2,000 | Reference only |
| `data/answer_key/injected_issues.csv` | 4,300 | Testing only; never used for cleaning |

The order file also has `customer_id`, `area` and `order_amount`.

**Injected problems (counts per original order):** 300 exact duplicates; 50 conflicting records; missing ratings (1,200), delivery times (200) and restaurant names (30); invalid ratings (100), delivery times (80) and dates (40); inconsistent restaurant (1,500) and area (800) text.

**Required order fields**

| Field | Type | Required | Rule |
| --- | --- | --- | --- |
| order_id | Text | Yes | Not empty; unique after cleaning |
| restaurant | Text | Yes | Not empty; one consistent spelling or ID per restaurant |
| order_datetime | Date and time | Yes | Valid date and time |
| delivery_time_min | Number | Yes (column) | Greater than 0, or flagged as missing |
| rating | Number | Yes (column) | Within the rating scale, or empty |

- Rows with an empty order ID or restaurant, or an invalid date, go to the review file.
- Added fields: `rating_missing` and `long_delivery` (true or false). `long_delivery` is empty when delivery time is missing.
- The "before cleaning" ranking uses the raw data, with names exactly as written and each row counted, with the same 30-order threshold and tie rule. Ratings that are empty, not numbers or outside 1 to 5 are ignored.

## 6. Acceptance criteria

| No. | The project is accepted when | Covers |
| --- | --- | --- |
| AC1 | The raw file is unchanged, and a test file with a missing column produces a clear error. | FR1, FR2 |
| AC2 | The cleaned data has no repeated order IDs, and all removed or set-aside rows are accounted for. | FR3, FR4 |
| AC3 | A test file with known missing and invalid values is flagged correctly, with no zero-filling, and results agree with the answer key. | FR5, FR6 |
| AC4 | The long-delivery flags match a manual IQR check on a sample. | FR7 |
| AC5 | The cleaning log, cleaned CSV and SQLite table are produced, and their row counts agree. | FR8, FR9 |
| AC6 | SQL queries run without errors and return the required percentages and comparisons. | FR10, FR11 |
| AC7 | The dashboard shows only eligible restaurants, with correct ranks, measures and before-and-after changes. | FR12, FR13, FR14 |
| AC8 | The date and restaurant filters work. | FR15 |
| AC9 | All non-functional measures in Section 4 are met. | NFR1 to NFR8 |
| AC10 | Restaurant and area names have one spelling each after cleaning. | FR17 |
| AC11 | Two runs of the generator produce identical files. | FR18 |
| AC12 | The star schema loads with no foreign-key violations, the 7 queries run without errors, and their result files are created. | FR19, FR20 |
| AC13 | `kpis.json` and the 4 charts are created, and the KPI figures agree with the SQL results. | FR21 |
| AC14 | The notebook runs from top to bottom without errors and ends with insights and recommendations that cite numbers. | FR22 |
| AC15 | Power BI figures agree with the expected values in the Power BI guide, and the Excel cross-check formulas show PASS. | FR23, FR24 |
| AC16 | `tests/test_pipeline.py` prints PASS for every case (52 of 52 on the final data) and saves `reports/test_results.csv`. | FR25 |

FR16 is optional and does not affect acceptance.
