# Power BI Guide: Food Delivery Analysis

Follow Part A to build the model, then Part B to build the report.

**Read this first**
- Your KPI list did not come through, so the measures use the KPIs from your notebook.
- Your data has no returns, discounts or products. Page 2 uses **region and cuisine** instead of product, and page 3 is **Delivery & Ratings Problems** instead of Returns & Discounts.
- Power BI cannot open SQLite files without an extra driver, so the star schema is built from the clean CSVs (`fact_orders`, `dim_restaurant`, `dim_customer`, `dim_date`).
- I could not run Power BI Desktop here, so the clicks are not tested in the app and menu names may differ slightly in your version. The "expected values" below were calculated in pandas on the same files, so use them to check your DAX.

---

## Part A: The model

### A1. Load the CSVs (Power Query)

1. Open **Power BI Desktop** and choose **Blank report**. Choose **File → Save as** and save it as `powerbi\Food_Delivery.pbix` inside your project folder.
2. Choose **Home → Get data → Text/CSV**. Select `data\clean\orders_clean.csv` and click **Open**.
3. In the preview window click **Transform Data** (not Load). The Power Query Editor opens.
4. In **Query Settings** on the right, change **Name** to `fact_orders`.
5. Check each column's data type by clicking the small icon left of its header. Set:
   - `order_id`, `customer_id`, `restaurant`: **Text**
   - `order_datetime`: **Date/Time**
   - `order_amount`: **Decimal number**
   - `delivery_time_min`, `rating`: **Whole number**
   - `rating_missing`, `long_delivery`: **True/False** (blank values stay empty on purpose)
6. Right-click the `area` header and choose **Remove**. Region comes from `dim_restaurant`, and the order's area always equals its restaurant's area.
7. Click the `order_datetime` header, then **Add Column → Duplicate Column**. Double-click the new header, rename it `order_date`, click its type icon and choose **Date**.
8. Choose **Home → New Source → Text/CSV** and open `restaurants_clean.csv`. Rename the query `dim_restaurant`. Rename the column `area` to `region` (double-click the header). All columns stay **Text**.
9. **New Source → Text/CSV** → `customers_clean.csv`. Rename the query `dim_customer`, rename `area` to `home_area`, and set `signup_date` to **Date**.
10. **New Source → Text/CSV** → `data_quality_log.csv`. Rename the query `data_quality_log` and set `rows_affected` to **Whole number**.
11. **New Source → Text/CSV** → `removed_duplicates.csv`. Rename the query `removed_duplicates` and set `order_amount` to **Decimal number**.
12. Click **Home → Close & Apply**.

If you move the project folder later, choose **Home → Transform data → Data source settings → Change Source** for each file.

### A2. Create the date table and mark it

1. Open **Report view** (top icon on the left bar). Choose **Modeling → New table** (in some versions: **Table tools → New table**).
2. Paste this into the formula bar and press **Enter**:

```dax
dim_date =
ADDCOLUMNS (
    CALENDAR ( MIN ( fact_orders[order_date] ), MAX ( fact_orders[order_date] ) ),
    "Year", YEAR ( [Date] ),
    "Month Number", MONTH ( [Date] ),
    "Month", FORMAT ( [Date], "MMM yyyy" ),
    "Month Sort", YEAR ( [Date] ) * 100 + MONTH ( [Date] ),
    "Weekday Number", WEEKDAY ( [Date], 2 ),
    "Weekday", FORMAT ( [Date], "ddd" ),
    "Is Weekend", WEEKDAY ( [Date], 2 ) >= 6
)
```
3. In the **Data** pane click `dim_date`, then choose **Table tools → Mark as date table**. Switch it on and choose `Date` as the date column. Click **OK**.
4. Click the `Month` column, then choose **Column tools → Sort by column → Month Sort**. Do the same for `Weekday` → `Weekday Number`.

### A3. Create the relationships (star schema)

1. Open **Model view** (third icon on the left bar). Drag `fact_orders` to the middle and the three dimension tables around it.
2. Drag `dim_date[Date]` onto `fact_orders[order_date]`. In the dialog set **Cardinality: One to many (1:*)**, **Cross filter direction: Single**, **Make this relationship active: ticked**. Click **Save**.
3. Drag `dim_restaurant[restaurant_name]` onto `fact_orders[restaurant]` with the same settings.
4. Drag `dim_customer[customer_id]` onto `fact_orders[customer_id]` with the same settings.
5. Check that each line has **1** at the dimension end and **\*** at `fact_orders`.
6. Leave `data_quality_log` and `removed_duplicates` unconnected. They only feed the data-quality cards.

### A4. Add helper columns to `fact_orders`

Click `fact_orders` in the Data pane, then choose **Table tools → New column** for each. Paste one at a time.

```dax
Day Part =
VAR h = HOUR ( fact_orders[order_datetime] )
RETURN SWITCH ( TRUE (), h < 12, "Morning", h < 17, "Afternoon", h < 21, "Evening", "Night" )
```
```dax
Day Part Sort =
VAR h = HOUR ( fact_orders[order_datetime] )
RETURN SWITCH ( TRUE (), h < 12, 1, h < 17, 2, h < 21, 3, 4 )
```
```dax
Delivery Band =
SWITCH (
    TRUE (),
    ISBLANK ( fact_orders[delivery_time_min] ), "Time not recorded",
    fact_orders[long_delivery] = TRUE (), "Long (above limit)",
    fact_orders[delivery_time_min] < 30, "Under 30 min",
    fact_orders[delivery_time_min] < 45, "30 to 44 min",
    "45 min up to limit"
)
```
```dax
Delivery Band Sort =
SWITCH (
    TRUE (),
    ISBLANK ( fact_orders[delivery_time_min] ), 5,
    fact_orders[long_delivery] = TRUE (), 4,
    fact_orders[delivery_time_min] < 30, 1,
    fact_orders[delivery_time_min] < 45, 2,
    3
)
```

Then click `Day Part` and choose **Column tools → Sort by column → Day Part Sort**. Do the same for `Delivery Band` → `Delivery Band Sort`.

### A5. Create the measures

1. Choose **Home → Enter data**. Name the table `_Measures`, leave the single column empty and click **Load**.
2. Right-click `_Measures` in the Data pane and choose **New measure**. Paste one measure at a time (the `//` line is a comment and can stay).
3. Select each measure and set its format under **Measure tools** (Currency, Percentage or Decimal places) as in the table in A6.
4. When finished, right-click the empty column in `_Measures` and choose **Hide in report view**.

**Orders and revenue**
```dax
// Number of cleaned orders.
Orders = COUNTROWS ( fact_orders )
```
```dax
// Total value of cleaned orders (rupees).
Revenue = SUM ( fact_orders[order_amount] )
```
```dax
// Average value of one order.
Avg Order Value = DIVIDE ( [Revenue], [Orders] )
```

**Ratings**
```dax
// Orders that have a valid rating.
Rated Orders = COUNT ( fact_orders[rating] )
```
```dax
// Average rating of rated orders only, so missing ratings are never counted as 0.
Avg Rating = AVERAGE ( fact_orders[rating] )
```
```dax
// Orders with no usable rating (missing, or invalid and emptied during cleaning).
Missing Ratings = CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[rating_missing] = TRUE () )
```
```dax
// Share of orders with no usable rating.
Missing Rating % = DIVIDE ( [Missing Ratings], [Orders] )
```

**Delivery**
```dax
// Mean delivery time in minutes (orders with a time only).
Avg Delivery Min = AVERAGE ( fact_orders[delivery_time_min] )
```
```dax
// Middle delivery time, less affected by very long deliveries than the mean.
Median Delivery Min = MEDIAN ( fact_orders[delivery_time_min] )
```
```dax
// Orders that have a recorded delivery time (the base for the long-delivery share).
Orders With Delivery Time = COUNT ( fact_orders[delivery_time_min] )
```
```dax
// Deliveries above the IQR limit (54.5 minutes).
Long Deliveries = CALCULATE ( COUNTROWS ( fact_orders ), fact_orders[long_delivery] = TRUE () )
```
```dax
// Share of timed orders that were very long.
Long Delivery % = DIVIDE ( [Long Deliveries], [Orders With Delivery Time] )
```
```dax
// Average rating of long deliveries.
Avg Rating Long = CALCULATE ( [Avg Rating], fact_orders[long_delivery] = TRUE () )
```
```dax
// Average rating of timed, not-long deliveries.
// The extra check is needed because in DAX a blank equals FALSE, which would pull in orders with no time.
Avg Rating Other =
CALCULATE (
    [Avg Rating],
    FILTER (
        fact_orders,
        NOT ISBLANK ( fact_orders[delivery_time_min] ) && fact_orders[long_delivery] = FALSE ()
    )
)
```
```dax
// How many rating points long deliveries lose compared with other deliveries.
Rating Gap = [Avg Rating Long] - [Avg Rating Other]
```

**Month-on-month trend** (use with a month on the axis)
```dax
// Orders in the previous month.
Orders Prev Month = CALCULATE ( [Orders], DATEADD ( dim_date[Date], -1, MONTH ) )
```
```dax
// Average rating in the previous month.
Avg Rating Prev Month = CALCULATE ( [Avg Rating], DATEADD ( dim_date[Date], -1, MONTH ) )
```
```dax
// Change in average rating since last month (blank for the first month).
Rating Change vs Prev Month =
IF ( ISBLANK ( [Avg Rating Prev Month] ), BLANK (), [Avg Rating] - [Avg Rating Prev Month] )
```

**Restaurants**
```dax
// Restaurants with at least 30 rated orders (the ranking rule).
Eligible Restaurants =
COUNTROWS (
    FILTER ( VALUES ( dim_restaurant[restaurant_name] ), CALCULATE ( COUNT ( fact_orders[rating] ) ) >= 30 )
)
```
```dax
// Average rating plus a tiny bonus for more rated orders, so ties go to the restaurant with more ratings.
Rank Score = [Avg Rating] + [Rated Orders] / 1000000000
```
```dax
// Rank among eligible restaurants in the current selection (1 = best). Use ALL instead of ALLSELECTED for a fixed rank.
Restaurant Rank =
IF (
    [Rated Orders] >= 30,
    RANKX (
        FILTER ( ALLSELECTED ( dim_restaurant[restaurant_name] ), [Rated Orders] >= 30 ),
        [Rank Score], , DESC, Skip
    )
)
```
```dax
// Colour for chart columns: orange for the long-delivery band, blue for the rest.
Band Colour = IF ( SELECTEDVALUE ( fact_orders[Delivery Band] ) = "Long (above limit)", "#D9622B", "#2F6690" )
```

**Data quality** (these ignore slicers on purpose)
```dax
// Rows in the raw orders file, from the cleaning log.
Raw Rows = CALCULATE ( SUM ( data_quality_log[rows_affected] ), data_quality_log[issue] = "Rows loaded (orders.csv)" )
```
```dax
// Rows set aside for review during cleaning.
Rows Set Aside = CALCULATE ( SUM ( data_quality_log[rows_affected] ), data_quality_log[issue] = "Rows in orders_review.csv" )
```
```dax
// Exact duplicate rows that were removed.
Duplicate Rows Removed = COUNTROWS ( removed_duplicates )
```
```dax
// How much the duplicates would have inflated the order count.
Duplicate Order Inflation % = DIVIDE ( [Duplicate Rows Removed], CALCULATE ( [Orders], REMOVEFILTERS () ) )
```
```dax
// How much the duplicates would have inflated revenue.
Duplicate Revenue Inflation % = DIVIDE ( SUM ( removed_duplicates[order_amount] ), CALCULATE ( [Revenue], REMOVEFILTERS () ) )
```

### A6. Check your measures

With no slicers selected, put each measure in a **Card** visual. These are the values pandas gives on your files.

| Measure | Format | Expected value |
| --- | --- | --- |
| Orders | Whole number | 9,883 |
| Revenue | `"Rs "#,##0` | Rs 5,075,745 |
| Avg Order Value | `"Rs "#,##0.00` | Rs 513.58 |
| Rated Orders | Whole number | 8,602 |
| Avg Rating | 3 decimals | 3.788 |
| Missing Ratings | Whole number | 1,281 |
| Missing Rating % | Percentage, 2 decimals | 12.96% |
| Avg Delivery Min | 1 decimal | 36.0 |
| Median Delivery Min | 1 decimal | 33.0 |
| Orders With Delivery Time | Whole number | 9,607 |
| Long Deliveries | Whole number | 490 |
| Long Delivery % | Percentage, 2 decimals | 5.10% |
| Avg Rating Long | 2 decimals | 2.69 |
| Avg Rating Other | 2 decimals | 3.85 |
| Rating Gap | 2 decimals | -1.16 |
| Eligible Restaurants | Whole number | 45 |
| Raw Rows | Whole number | 10,350 |
| Rows Set Aside | Whole number | 167 |
| Duplicate Rows Removed | Whole number | 300 |
| Duplicate Order Inflation % | Percentage, 2 decimals | 3.04% |
| Duplicate Revenue Inflation % | Percentage, 2 decimals | 3.16% |

Also check these in a table with months:

| Month | Orders | Avg Rating | Rating Change vs Prev Month |
| --- | --- | --- | --- |
| Jun 2026 | 1,591 | 3.770 | blank |
| Jul 2026 | 1,677 | 3.780 | +0.010 |
| Aug 2026 | 1,642 | 3.823 | +0.042 |
| Sep 2026 | 1,671 | 3.804 | -0.018 |
| Oct 2026 | 1,715 | 3.760 | -0.045 |
| Nov 2026 | 1,587 | 3.791 | +0.031 |

In a table of restaurants, **Restaurant Rank** should show Classic Tandoor = 1 and Classic Bowl = 45, and 5 restaurants should be blank.

---

## Part B: The report

Use the default 16:9 page. Name the tabs exactly as below (right-click a tab → **Rename**). Keep every page to about 6 to 8 visuals.

### Page 1: Overview

| Question | Visual | Fields |
| --- | --- | --- |
| How are we doing overall? | 6 **Card** visuals in one row | Orders, Revenue, Avg Order Value, Avg Rating, Missing Rating %, Long Delivery % |
| Is the business growing and is quality steady? | **Line and clustered column chart** | X-axis `dim_date[Month]`, columns Orders, line Avg Rating. Set the secondary axis minimum to 3.0 and label it. |
| Which months moved most? | **Table** | Month, Orders, Avg Rating, Rating Change vs Prev Month (add a small up or down arrow by conditional formatting → Icons) |

**Slicers:** `dim_date[Date]` (style **Between**), `dim_restaurant[region]` (style **Tile**), `dim_restaurant[cuisine]` (style **Dropdown**).

### Page 2: Region and Cuisine

| Question | Visual | Fields |
| --- | --- | --- |
| Which regions have the most orders, and how are they rated? | **Clustered bar chart** | Y-axis region, X-axis Orders. Add Avg Rating to **Tooltips**. |
| Which cuisines earn the most revenue? | **Clustered bar chart** | Y-axis cuisine, X-axis Revenue. Add Avg Rating to **Tooltips**. |
| Where is the rating strong or weak? | **Matrix** | Rows region, Columns cuisine, Values Avg Rating, with a colour scale on the background |
| Which restaurants rank highest and lowest? | **Table** | Restaurant Rank, restaurant_name, Avg Rating, Rated Orders, Orders. In the **Filters** pane set *Restaurant Rank* to **is not blank** and sort by Restaurant Rank ascending. |

**Slicers:** the same three as page 1. Use **View → Sync slicers** and tick both pages so a choice carries over.

### Page 3: Delivery & Ratings Problems

| Question | Visual | Fields |
| --- | --- | --- |
| Where and when are deliveries too long? | **Matrix** | Rows Day Part, Columns region, Values Long Delivery %, with a colour scale on the background |
| Do long deliveries hurt ratings? | **Clustered column chart** | X-axis Delivery Band, Y-axis Avg Rating. Set **Colors → fx → Field value → Band Colour**. Show data labels. Add a **Card** for Rating Gap beside it. |
| Are missing ratings a problem anywhere? | **Clustered column chart** | X-axis Delivery Band, Y-axis Missing Rating % |
| How good was the raw data? | **Cards** (5) | Raw Rows, Duplicate Rows Removed, Rows Set Aside, Duplicate Order Inflation %, Duplicate Revenue Inflation % |

**Slicers:** `dim_date[Date]`, `dim_restaurant[region]`, `fact_orders[Day Part]` (tile). Sync the date and region slicers with the other pages. The data-quality cards ignore all slicers on purpose.

### Drill-through: Restaurant detail (a fourth, hidden page)

1. Add a new page and name it `Restaurant detail`.
2. In the **Visualizations** pane, drag `dim_restaurant[restaurant_name]` into **Drill through → Add drill-through fields here**. Set **Keep all filters** to **Off**.
3. Add: a **Card** with `restaurant_name`, cards for Orders, Avg Rating, Restaurant Rank, Missing Rating % and Long Delivery %, a **line and column chart** by Month (Orders and Avg Rating), and a **column chart** of Avg Rating by Delivery Band.
4. Right-click the page tab and choose **Hide page**.
5. To use it, right-click a restaurant in the ranking table on page 2 and choose **Drill through → Restaurant detail**. A back arrow appears at the top left of the detail page.

That makes 3 visible pages and 1 hidden drill-through page. If your guide wants exactly 3 pages in total, tell me and I will plan it differently.

### Formatting for readable colours

1. **Import the theme.** Choose **View → Themes → Browse for themes** and select `powerbi\Food_Delivery_Theme.json`.
2. **Use colour for meaning.** Blue `#2F6690` is normal, orange `#D9622B` is a problem, and grey `#6B7280` is for secondary text. Avoid more than three colours on a page.
3. **Don't use red and green together.** Blue and orange stay distinct for most colour-blind readers.
4. **Heatmaps:** use one colour only, from light orange `#FDE8D7` to orange `#D9622B`. Under **Cell elements → Background colour → fx → Gradient**, set these two colours and keep the cell text dark `#1F2937`. A darker end colour makes dark text hard to read.
5. **Text:** use Segoe UI. Make titles 14 pt bold, axis labels and data labels at least 10 pt, and card values 28 pt.
6. **Background:** use white or a very light grey page (`#F5F7FA`) with white visuals, thin borders and no shadows.
7. **Titles:** write each visual title as the question, for example "Where are deliveries too long?".
8. **Numbers:** show Rs with thousands separators (`"Rs "#,##0`), percentages with 1 or 2 decimals, and ratings with 2 decimals.
9. **Axes:** bar and column charts start at zero. If you start a rating axis at 3.0, label the axis so it is clear.
10. **Layout:** choose **View → Gridlines** and **Snap to grid**, and use **Format → Align** so visuals line up with equal gaps.
11. **Accessibility:** add **Alt text** to each visual (Format → General) and keep colour contrast high.

---

**Remember:** all data is synthetic, so the patterns on the dashboard (such as low ratings for long deliveries) are built in. Say so in your report.
