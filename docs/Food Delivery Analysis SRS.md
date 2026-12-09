# Software Requirements Specification: Food Delivery Analysis

**Domain:** Travel, Transport and Food

## 1. Introduction

### 1.1 Purpose
This document states what the Food Delivery Analysis system must do and how it will be tested. It is meant for the student developer, project guide and evaluators.

### 1.2 Problem
Missing ratings, very long delivery times and duplicate orders can give a delivery platform wrong results about service quality and restaurant performance.

### 1.3 Scope
- **In:** data cleaning, analysis of ratings and delivery times, restaurant ranking and a dashboard.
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

The system is a batch pipeline: a public CSV file is cleaned in Python, stored and queried in SQLite, and shown in a Power BI dashboard.

### 2.1 Users

| User | Need |
| --- | --- |
| Delivery platform manager | See restaurant rankings and delivery problems |
| Operations team | Find where long deliveries occur |
| Data analyst (student) | Run the cleaning and queries, and check results |
| Project guide or evaluator | Verify the method and outputs |

### 2.2 Assumptions
- A public dataset with the required fields is available.
- Each row represents one order.
- Delivery time is in minutes, or can be converted to minutes.
- Ratings use a 1 to 5 scale. This will be confirmed after choosing the dataset.
- At least some restaurants have 30 or more rated orders. If not, the threshold will be revised and documented.

### 2.3 Constraints
- The project must be completed in 6 weeks.
- Tools are Python, SQL (SQLite) and Power BI.
- Only historical, public data is used.
- Findings apply only to the chosen dataset.
- Power BI Desktop requires Windows.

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

## 5. Data requirements

**Source:** synthetic dataset (seed 42)

| Field | Type | Required | Rule |
| --- | --- | --- | --- |
| order_id | Text | Yes | Not empty; unique after cleaning |
| restaurant | Text | Yes | Not empty; one consistent spelling or ID per restaurant |
| order_datetime | Date and time | Yes | Valid date and time |
| delivery_time_min | Number | Yes (column) | Greater than 0, or flagged as missing |
| rating | Number | Yes (column) | Within the rating scale, or empty |

- Source column names may differ and will be mapped to the names above.
- Rows with an empty order ID or restaurant, or an invalid date, go to the review file.
- Added fields: `rating_missing` and `long_delivery` (true or false). `long_delivery` is empty when delivery time is missing.
- The "before cleaning" ranking uses the raw data with the same 30-order threshold and tie rule. Values that cannot be read as numbers are ignored.

## 6. Acceptance criteria

| No. | The project is accepted when | Covers |
| --- | --- | --- |
| AC1 | The raw file is unchanged, and a test file with a missing column produces a clear error. | FR1, FR2 |
| AC2 | The cleaned data has no repeated order IDs, and all removed or set-aside rows are accounted for. | FR3, FR4 |
| AC3 | A test file with known missing and invalid values is flagged correctly, with no zero-filling. | FR5, FR6 |
| AC4 | The long-delivery flags match a manual IQR check on a sample. | FR7 |
| AC5 | The cleaning log, cleaned CSV and SQLite table are produced, and their row counts agree. | FR8, FR9 |
| AC6 | SQL queries run without errors and return the required percentages and comparisons. | FR10, FR11 |
| AC7 | The dashboard shows only eligible restaurants, with correct ranks, measures and before-and-after changes. | FR12, FR13, FR14 |
| AC8 | The date and restaurant filters work. | FR15 |
| AC9 | All non-functional measures in Section 4 are met. | NFR1 to NFR7 |

FR16 is optional and does not affect acceptance.
