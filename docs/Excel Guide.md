# Excel Guide: Food Delivery Analysis

This guide cleans the raw data with Power Query, builds pivot tables, assembles a dashboard with slicers and gives formulas to cross-check every total.

**Read this first**
- Your question list did not come through, so the pivots answer the five questions from your project: duplicates, missing ratings, long deliveries, rating by delivery time, and restaurant ranking. The cleaning rules are the same as in `clean_data.py`.
- I could not run Excel here, so the clicks and the Power Query code are not tested in the app, and menu names may differ slightly in your version. Row counts and values below were calculated in Python on the same files, so use them to check each step.
- Use Excel for Microsoft 365 or Excel 2019 or later on Windows.

---

## Part A: Clean the data with Power Query

### The queries you will build

| Query | Built from | Purpose | Load to sheet? | Rows |
| --- | --- | --- | --- | --- |
| `raw_orders` | `data\raw\orders.csv` | Untouched copy, used for checks | Yes (table) | 10,350 |
| `restaurants` | `data\raw\restaurants.csv` | Official names for matching | No | 50 |
| `orders_standardised` | `raw_orders` | Fix text and match restaurant names | No | 10,350 |
| `orders_dedup` | `orders_standardised` | Remove exact duplicates | No | 10,050 |
| `duplicate_impact` | the two above | Count and value of removed duplicates | Yes (table) | 1 |
| `order_id_counts` | `orders_dedup` | How many rows share each order ID | No | |
| `orders_checked` | `orders_dedup` | Convert values safely and replace errors | No | 10,050 |
| `orders_review` | `orders_checked` | Rows set aside for a person to check | Yes (table) | 167 |
| `orders_valid` | `orders_checked` | Rows that pass every check | No | 9,883 |
| `LongLimit` | `orders_valid` | Long-delivery limit (IQR rule) | No | 54.5 |
| `orders_clean` | `orders_valid` | Final table for pivots | Yes (table) | 9,883 |

"Load to sheet" is controlled by right-clicking a query in the left pane of Power Query and ticking or unticking **Enable load**.

### A1. Load the raw files

1. Open Excel and a new workbook. Save it as `excel\Food_Delivery.xlsx` inside your project folder.
2. Choose **Data → Get Data → From File → From Text/CSV**. Select `data\raw\orders.csv` and click **Transform Data**.
3. In **Applied Steps** (right pane) delete the **Changed Type** step by clicking the **x** beside it. This keeps every column as text, so bad values such as `not recorded` or `9` do not turn into errors too early.
4. Rename the query to `raw_orders` (the **Name** box in the right pane).
5. Choose **Home → New Source → File → Text/CSV** and open `data\raw\restaurants.csv`. Delete **Changed Type**, rename the query `restaurants` and untick **Enable load**.
6. In `restaurants` choose **Add Column → Custom Column**, name it `name_key` and use:

```m
if [restaurant_name] = null then null else
Text.Lower(Text.Combine(List.Select(Text.Split(Text.Trim([restaurant_name]), " "), each _ <> ""), " "))
```

This lower-cases a name and squeezes repeated spaces, so `  SPICE  kitchen` and `Spice Kitchen` get the same key.

### A2. Fix text, match restaurant names and remove duplicates

1. Right-click `raw_orders` in the left pane and choose **Reference**. Rename the new query `orders_standardised` and untick **Enable load**.
2. Select the `area` column. Choose **Transform → Format → Trim**, then **Transform → Format → Capitalize Each Word**. This turns `  NORTH` and `north ` into `North`.
3. Choose **Add Column → Custom Column**, name it `name_key` and use:

```m
if [restaurant] = null or Text.Trim([restaurant]) = "" then null else
Text.Lower(Text.Combine(List.Select(Text.Split(Text.Trim([restaurant]), " "), each _ <> ""), " "))
```
4. Choose **Home → Merge Queries**. Top table: the current query, click the `name_key` column. Bottom table: `restaurants`, click its `name_key` column. **Join Kind: Left Outer**. Click **OK**.
5. Click the expand icon on the new column. Tick only `restaurant_name` and `cuisine`, untick **Use original column name as prefix**, and click **OK**.
6. Delete the old `restaurant` and `name_key` columns (right-click → **Remove**). Rename `restaurant_name` to `restaurant`. Restaurants that were blank or not in the master list are now **null**.
7. Right-click `orders_standardised` and choose **Reference**. Rename the new query `orders_dedup` and untick **Enable load**.
8. Click the first column header, hold **Shift** and click the last one, so all columns are selected. Choose **Home → Remove Rows → Remove Duplicates**. Do not run it on `order_id` alone, because that would silently drop one of two conflicting records.

**Check:** the row count is **10,050**, so 300 duplicates went. Click the status bar at the bottom left ("Column profiling based on top 1000 rows") and choose **entire data set** to see exact row counts.

### A3. Count the duplicates and their value

1. Choose **Home → New Source → Other Sources → Blank Query**, then **Home → Advanced Editor**. Replace everything with this, click **Done** and rename the query `duplicate_impact`:

```m
let
    Before = orders_standardised,
    After = orders_dedup,
    Amount = (t as table) => List.Sum(List.Transform(t[order_amount], each try Number.FromText(_, "en-US") otherwise null)),
    Rows = Table.RowCount(Before) - Table.RowCount(After),
    Value = Amount(Before) - Amount(After)
in
    #table({"duplicate_rows", "duplicate_revenue"}, {{Rows, Value}})
```

**Check:** one row, `duplicate_rows` = **300**, `duplicate_revenue` = **160,416.47**. Keep **Enable load** ticked.

### A4. Find conflicting records

1. Right-click `orders_dedup` → **Reference**. Rename it `order_id_counts`, untick **Enable load**.
2. Choose **Home → Remove Columns → Remove Other Columns** after selecting `order_id`. Then choose **Home → Group By**, group by `order_id`, new column name `copies`, operation **Count Rows**.

### A5. Replace errors and convert types

1. Right-click `orders_dedup` → **Reference**. Rename it `orders_checked`, untick **Enable load**.
2. **Home → Merge Queries**: this query's `order_id` with `order_id_counts` `order_id`, **Left Outer**. Expand only `copies`.
3. Add four custom columns (**Add Column → Custom Column**). Each uses `try ... otherwise null`, which replaces any error with an empty value:

`order_dt` (valid date and time, or empty):
```m
try DateTime.FromText([order_datetime], [Format = "yyyy-MM-dd HH:mm:ss", Culture = "en-US"]) otherwise null
```
`rating_clean` (a whole number from 1 to 5, otherwise empty):
```m
let n = try Number.FromText([rating], "en-US") otherwise null
in if n <> null and n >= 1 and n <= 5 and n = Number.RoundDown(n) then n else null
```
`delivery_clean` (a whole number above 0, otherwise empty):
```m
let n = try Number.FromText([delivery_time_min], "en-US") otherwise null
in if n <> null and n > 0 and n = Number.RoundDown(n) then n else null
```
`amount_clean`:
```m
try Number.FromText([order_amount], "en-US") otherwise null
```
4. Set the types: `order_dt` → **Date/Time**, `rating_clean` and `delivery_clean` → **Whole Number**, `amount_clean` → **Decimal Number**, `copies` → **Whole Number**.

If you prefer the menu route for a column that already has a number type, select it and choose **Transform → Replace Errors** and type `null`. The custom columns above also catch values such as `9` that are valid numbers but out of range.

### A6. Split into review and valid rows

**`orders_review`**
1. Right-click `orders_checked` → **Reference**. Rename it `orders_review`.
2. **Add Column → Custom Column**, name `review_reason`:

```m
if [copies] > 1 then "conflicting_record"
else if [restaurant] = null then "missing_or_unknown_restaurant"
else if [order_dt] = null then "invalid_datetime"
else null
```
3. Click the filter arrow on `review_reason` and untick **(null)**, so only rows with a reason remain.

**Check:** **167** rows (100 conflicting, 28 restaurant, 39 date).

**`orders_valid`**
1. Right-click `orders_checked` → **Reference**. Rename it `orders_valid` and untick **Enable load**.
2. Filter `copies` to **equals 1**, `restaurant` to **not null** (untick (null)), and `order_dt` to **not null**.
3. Delete `order_datetime`, `order_amount`, `rating`, `delivery_time_min` and `copies`. Rename `order_dt` → `order_datetime`, `amount_clean` → `order_amount`, `rating_clean` → `rating`, `delivery_clean` → `delivery_time_min`.

**Check:** **9,883** rows. 9,883 + 167 + 300 duplicates = 10,350.

### A7. The long-delivery limit and the final table

**`LongLimit`**: create a **Blank Query**, open the **Advanced Editor**, paste this and untick **Enable load**:

```m
let
    Times = List.RemoveNulls(orders_valid[delivery_time_min]),
    Q1 = List.Percentile(Times, 0.25, [PercentileMode = PercentileMode.ExcelInc]),
    Q3 = List.Percentile(Times, 0.75, [PercentileMode = PercentileMode.ExcelInc])
in
    Q3 + 1.5 * (Q3 - Q1)
```
**Check:** the value is **54.5**.

**`orders_clean`**: right-click `orders_valid` → **Reference**, rename it `orders_clean`, and add these custom columns:

| Column | Formula |
| --- | --- |
| `order_date` | `DateTime.Date([order_datetime])`, then set the type to **Date** |
| `month` | `Date.ToText(DateTime.Date([order_datetime]), "yyyy-MM")` |
| `day_part` | `let h = Time.Hour(DateTime.Time([order_datetime])) in if h < 12 then "1 Morning" else if h < 17 then "2 Afternoon" else if h < 21 then "3 Evening" else "4 Night"` |
| `rating_missing_flag` | `if [rating] = null then 1 else 0` |
| `long_delivery_flag` | `if [delivery_time_min] = null then null else if [delivery_time_min] > LongLimit then 1 else 0` |
| `delivery_band` | `if [delivery_time_min] = null then "5 Time not recorded" else if [long_delivery_flag] = 1 then "4 Long (above limit)" else if [delivery_time_min] < 30 then "1 Under 30 min" else if [delivery_time_min] < 45 then "2 30 to 44 min" else "3 45 min up to limit"` |

The numbers in front of the labels make pivot tables sort them in the right order. Set `rating_missing_flag` and `long_delivery_flag` to **Whole Number**.

### A8. Load everything

1. Check that **Enable load** is ticked only for `raw_orders`, `duplicate_impact`, `orders_review` and `orders_clean`.
2. Choose **Home → Close & Load**. Excel creates one sheet for each loaded query.
3. Rename the sheets `Raw`, `Duplicates`, `Review` and `Clean`. Click inside each table and, under **Table Design**, check the table names are `raw_orders`, `duplicate_impact`, `orders_review` and `orders_clean` (the formulas below use them).

---

## Part B: Pivot tables

Make a new sheet named `Pivots`. For the first pivot choose **Insert → PivotTable → From Table/Range**, type `orders_clean` as the table, and choose **Existing Worksheet** with a cell on `Pivots`. Build the other pivots the same way from `orders_clean`, a few columns apart. Excel then shares one data cache, which lets one slicer control every pivot.

To rename a value field, click it in the **Values** box → **Value Field Settings** → **Custom Name**. To change the calculation, use the same dialog (**Summarize Values By**).

| # | Question | Rows / Columns | Values |
| --- | --- | --- | --- |
| P0 | Headline numbers | none | Count of `order_id` named **Orders**; Sum of `order_amount` named **Revenue**; Average of `rating` named **Avg rating**; Average of `rating_missing_flag` named **Missing rating %**; Average of `long_delivery_flag` named **Long delivery %**; Average of `delivery_time_min` named **Avg delivery min** |
| P1 | Is the business growing and is quality steady? | Rows `month` | Count of `order_id` (**Orders**); Average of `rating` (**Avg rating**) |
| P2 | Which regions have the most orders, and how are they rated? | Rows `area` | **Orders**; **Avg rating** |
| P3 | Which cuisines earn the most? | Rows `cuisine` | Sum of `order_amount` (**Revenue**); **Avg rating** |
| P4 | Do long deliveries hurt ratings, and are ratings missing more in some bands? | Rows `delivery_band` | **Orders**; **Avg rating**; Average of `rating_missing_flag` (**Missing rating %**) |
| P5 | Where and when are deliveries too long? | Rows `day_part`, Columns `area` | Average of `long_delivery_flag` (**Long delivery %**) |
| P6 | Which restaurants have the most missing ratings? | Rows `restaurant` | **Orders**; **Missing rating %** |
| P7 | Which restaurants rank highest and lowest? | Rows `restaurant` | **Avg rating**; Count of `rating` (**Rated orders**); **Avg rating** a second time, with **Show Values As → Rank Largest to Smallest** (base field `restaurant`), named **Rank** |

Why averages of 0/1 flags work: the average of a column of 1s and 0s is the share of 1s. Blank flags are ignored, which gives the right base (orders that have a delivery time).

**Finishing touches**
- **Number formats:** right-click a value → **Number Format**. Use Percentage with 1 or 2 decimals for the flag fields, 2 decimals for ratings and `#,##0` for money.
- **P6 filter:** in the dropdown on **Row Labels** choose **Value Filters → Greater Than Or Equal To → Orders → 30**, then sort **Missing rating %** descending (**More Sort Options**).
- **P7 filter:** use **Value Filters → Greater Than Or Equal To → Rated orders → 30**, then sort **Avg rating** descending. Five restaurants have fewer than 30 rated orders and drop out, which leaves 45.
- **P5 colours:** select the value cells and choose **Home → Conditional Formatting → Color Scales → White to Orange** (or pick custom colours in **More Rules**).
- Question 1 (duplicates) is not a pivot: it uses the `duplicate_impact` table and the formulas in Part D.

**Expected values**

| P1 month | Orders | Avg rating |
| --- | --- | --- |
| 2026-06 | 1,591 | 3.77 |
| 2026-07 | 1,677 | 3.78 |
| 2026-08 | 1,642 | 3.82 |
| 2026-09 | 1,671 | 3.80 |
| 2026-10 | 1,715 | 3.76 |
| 2026-11 | 1,587 | 3.79 |

| P2 area | Orders | Avg rating |
| --- | --- | --- |
| North | 2,639 | 3.82 |
| South | 2,351 | 3.76 |
| East | 2,054 | 4.13 |
| Central | 1,971 | 3.64 |
| West | 868 | 3.31 |

| P3 cuisine | Revenue | Avg rating |
| --- | --- | --- |
| Biryani | 1,430,769 | 3.98 |
| North Indian | 1,256,724 | 3.85 |
| Chinese | 828,567 | 3.64 |
| Pizza | 794,884 | 3.49 |
| South Indian | 764,801 | 3.79 |

| P4 delivery band | Orders | Avg rating | Missing rating % |
| --- | --- | --- | --- |
| 1 Under 30 min | 3,429 | 3.84 | 13.12% |
| 2 30 to 44 min | 5,190 | 3.85 | 12.97% |
| 3 45 min up to limit | 498 | 3.91 | 10.64% |
| 4 Long (above limit) | 490 | 2.69 | 12.45% |
| 5 Time not recorded | 276 | 3.78 | 15.94% |

| P5 Long delivery % | Central | East | North | South | West |
| --- | --- | --- | --- | --- | --- |
| 1 Morning | 2.8% | 6.6% | 6.3% | 2.4% | 6.9% |
| 2 Afternoon | 5.0% | 4.5% | 6.3% | 4.9% | 4.2% |
| 3 Evening | 4.5% | 5.4% | 4.9% | 5.7% | 3.7% |
| 4 Night | 3.7% | 3.1% | 6.6% | 6.2% | 8.2% |

| P7 rank | Restaurant | Avg rating | Rated orders |
| --- | --- | --- | --- |
| 1 | Classic Tandoor | 4.56 | 164 |
| 2 | Golden Corner | 4.51 | 98 |
| 3 | Classic Corner | 4.48 | 263 |
| 4 | Tasty Tandoor | 4.38 | 166 |
| 5 | Happy House | 4.38 | 290 |
| 44 | Spice Corner | 3.03 | 327 |
| 45 | Classic Bowl | 3.00 | 265 |

P6 shows missing-rating shares from 8.8% to 18.8% across the 45 restaurants with at least 30 orders.

---

## Part C: The dashboard sheet

1. Add a sheet named `Dashboard`. Turn off **View → Gridlines** and set a white background.
2. **Title:** type "Food Delivery Dashboard" in `A1` (bold, 18 pt).
3. **Headline cards:** in row 3 to 5 make six boxes (merge two cells each for a card). In each, use `GETPIVOTDATA` on pivot P0 so the card follows the slicers. If P0 starts in `Pivots!A3`:

```
=GETPIVOTDATA("Orders",Pivots!$A$3)
=GETPIVOTDATA("Revenue",Pivots!$A$3)
=GETPIVOTDATA("Avg rating",Pivots!$A$3)
=GETPIVOTDATA("Missing rating %",Pivots!$A$3)
=GETPIVOTDATA("Long delivery %",Pivots!$A$3)
=GETPIVOTDATA("Avg delivery min",Pivots!$A$3)
```
Put a small label above each. Use a large number format (24 pt) and thin borders.
4. **Charts:** click inside each pivot, choose **PivotTable Analyze → PivotChart**, then cut the chart and paste it onto `Dashboard`.
   - P1 → **Combo**: Orders as columns, Avg rating as a line on the **secondary axis** (starting at 3.0, labelled).
   - P2 → **Clustered bar** of Orders.
   - P3 → **Clustered bar** of Revenue.
   - P4 → **Clustered column** of Avg rating; colour the "4 Long" column orange.
   - P5 and P7 → place these pivot tables directly on `Dashboard` (create them there, or move them with **PivotTable Analyze → Move PivotTable**) so the colour scale and the ranking table show.
5. **Slicers:** click inside any pivot and choose **Insert → Slicer**. Tick `area`, `cuisine`, `day_part` and `month`, and click **OK**. Then choose **Insert → Timeline** and tick `order_date` if you want a date range bar.
6. **Connect slicers to every pivot:** right-click each slicer → **Report Connections** and tick every pivot. A pivot missing from the list was not built from the same table: recreate it from `orders_clean`.
7. **Style the slicers:** on the **Slicer** tab set **Columns** to 2 or 3 and choose a blue style. Move them down the left side.
8. Arrange the charts in a grid with equal gaps (use **Format → Align**) and keep the same colours everywhere: blue `#2F6690` for normal, orange `#D9622B` for problems, grey for text.

---

## Part D: Cross-check formulas

Make a sheet named `Checks`. The formulas use the table names from step A8. The "expected" values come from Python on the same files.

| Check | Formula | Expected |
| --- | --- | --- |
| Raw rows | `=ROWS(raw_orders[order_id])` | 10,350 |
| Duplicates removed | `=duplicate_impact[duplicate_rows]` | 300 |
| Rows set aside | `=ROWS(orders_review[order_id])` | 167 |
| Clean rows | `=ROWS(orders_clean[order_id])` | 9,883 |
| Rows reconcile (must be 0) | `=ROWS(raw_orders[order_id])-duplicate_impact[duplicate_rows]-ROWS(orders_review[order_id])-ROWS(orders_clean[order_id])` | 0 |
| Order inflation from duplicates | `=duplicate_impact[duplicate_rows]/ROWS(orders_clean[order_id])` | 3.04% |
| Revenue inflation from duplicates | `=duplicate_impact[duplicate_revenue]/SUM(orders_clean[order_amount])` | 3.16% |
| Revenue | `=SUM(orders_clean[order_amount])` | 5,075,745 |
| Average order value | `=AVERAGE(orders_clean[order_amount])` | 513.58 |
| Rated orders | `=COUNT(orders_clean[rating])` | 8,602 |
| Average rating | `=AVERAGE(orders_clean[rating])` | 3.788 |
| Missing rating % | `=SUM(orders_clean[rating_missing_flag])/ROWS(orders_clean[order_id])` | 12.96% |
| Average delivery time | `=AVERAGE(orders_clean[delivery_time_min])` | 36.0 |
| Median delivery time | `=MEDIAN(orders_clean[delivery_time_min])` | 33.0 |
| Long-delivery limit (put in `B20`) | `=QUARTILE.INC(orders_clean[delivery_time_min],3)+1.5*(QUARTILE.INC(orders_clean[delivery_time_min],3)-QUARTILE.INC(orders_clean[delivery_time_min],1))` | 54.5 |
| Long deliveries | `=COUNTIF(orders_clean[delivery_time_min],">"&B20)` | 490 |
| Long delivery % | `=COUNTIF(orders_clean[delivery_time_min],">"&B20)/COUNT(orders_clean[delivery_time_min])` | 5.10% |
| Avg rating, long deliveries | `=AVERAGEIFS(orders_clean[rating],orders_clean[delivery_time_min],">"&B20)` | 2.69 |
| Avg rating, other deliveries | `=AVERAGEIFS(orders_clean[rating],orders_clean[delivery_time_min],"<="&B20)` | 3.85 |
| Orders, West | `=COUNTIFS(orders_clean[area],"West")` | 868 |
| Avg rating, West | `=AVERAGEIFS(orders_clean[rating],orders_clean[area],"West")` | 3.31 |
| Revenue, Biryani | `=SUMIFS(orders_clean[order_amount],orders_clean[cuisine],"Biryani")` | 1,430,769 |
| Missing rating %, long band | `=AVERAGEIFS(orders_clean[rating_missing_flag],orders_clean[delivery_band],"4 Long (above limit)")` | 12.45% |
| Avg rating, Classic Tandoor | `=AVERAGEIFS(orders_clean[rating],orders_clean[restaurant],"Classic Tandoor")` | 4.561 |
| Rated orders, Classic Tandoor | `=COUNTIFS(orders_clean[restaurant],"Classic Tandoor",orders_clean[rating],">=1")` | 164 |

**Pass or fail cells**

- Formula against an expected number, with a small tolerance (put the formula result in `B2` and the expected number in `C2`):
```
=IF(ABS(B2-C2)<0.005,"PASS","FAIL")
```
- A pivot against a formula (with no slicer selected):
```
=IF(GETPIVOTDATA("Orders",Pivots!$A$3)=ROWS(orders_clean[order_id]),"PASS","FAIL")
=IF(ROUND(GETPIVOTDATA("Revenue",Pivots!$A$3),2)=ROUND(SUM(orders_clean[order_amount]),2),"PASS","FAIL")
```
- Pivot grand totals against the table: compare a pivot's Grand Total cell to `=SUM(orders_clean[order_amount])` for P3, and to `=ROWS(orders_clean[order_id])` for the **Orders** column of P1 and P2.

If a formula check fails, check the table name, then check that the column in the pivot is a **Count** or **Sum** and not the other way round.

---

**Remember:** all data is synthetic, so effects such as lower ratings for long deliveries are built in. Say so in your report.
