# Project walkthrough and interview explanation

## Architecture
Source CSVs → raw relational layer → quality checks → item-grain/order-grain transformations → Gold KPI marts → Excel/PPT/Streamlit/Power BI → forecast.

## Why star-schema thinking matters
- Fact order items: one row per order line; additive price and freight measures.
- Fact orders: one row per order; delivery status, dates, order-level review.
- Dimensions: customer, product/category, seller, date, region.
- Never join payments and order items before summing item price: an order can have multiple payment rows and multiple item rows, multiplying GMS.

## Why two grains?
GMS is naturally additive at item grain. Delivery and order count are order-grain metrics. Reviews can have multiple records per order, so review scores are averaged per order before joining. This prevents fan-out.

## GMS caveat
Olist does not publish an Amazon-specific GMS definition. This project defines a transparent proxy as the sum of item prices for eligible order statuses, excluding freight. State this definition in interviews rather than claiming it is Olist's official accounting metric.

## Forecast caveat
The data ends in 2018. A forecast based on this dataset is an exercise in forecasting workflow and model validation, not a prediction of today's marketplace. Explain the holdout evaluation and baseline before making claims about accuracy.

## Suggested demo
1. Show SQL tables, keys, indexes and views.
2. Explain the fan-out problem and how item GMS is aggregated before dimension joins.
3. Run the pipeline and open the data-quality report.
4. Filter the Streamlit dashboard by category/region (extend with filters if desired).
5. Show seller scorecard target attainment and RAG logic.
6. Explain forecast method and limitations.
