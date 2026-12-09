# Food Delivery Analysis

**Domain:** Travel, Transport and Food

## Problem statement

A food delivery platform depends on accurate order, delivery-time and rating data to judge service quality and restaurant performance. However, missing ratings, very long delivery times and duplicate orders can distort order counts, averages and restaurant rankings, leading to poor business decisions. This project will use a public food delivery dataset to clean these issues in Python, analyse ratings and delivery times in SQL, and rank restaurants in Power BI.

## Measurable objectives

1. **Clean the data:** Identify all duplicate orders using defined matching rules, remove them in Python, and report row counts before and after, with zero duplicates remaining.
2. **Assess missing ratings:** Calculate the percentage of missing ratings overall, by restaurant and by delivery-time band, and flag every missing value instead of treating it as zero.
3. **Analyse delivery times:** Flag unusually long deliveries (for example, using the IQR rule), and use SQL to compare their share and average rating with those of other orders.
4. **Rank restaurants:** Build a Power BI dashboard ranking all eligible restaurants (for example, at least 30 rated orders) by average rating, with order count and median delivery time shown alongside.

## Business questions

1. How many orders are duplicates, and how much do they inflate total orders and revenue?
2. What percentage of orders have no rating, and which restaurants or delivery-time bands have the most missing ratings?
3. What share of deliveries are unusually long, and which restaurants, areas or time slots account for most of them?
4. How do average ratings differ across delivery-time bands?
5. Which restaurants rank highest and lowest, and does the ranking change after cleaning the data?

## Dataset assumptions

The dataset is assumed to have order ID, customer, restaurant, order date and time, order amount, delivery time, rating and area. If amount, area or timestamp is missing, drop that part of the related question. The 30-order cut-off is a starting point, so lower it if the dataset is small.
