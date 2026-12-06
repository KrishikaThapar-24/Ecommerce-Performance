# Data dictionary

| Source | Grain | Primary / natural key | Main use |
|---|---|---|---|
| orders | One row per order | order_id | Status and lifecycle timestamps |
| customers | One row per customer order key | customer_id | Customer geography |
| order_items | One row per item line | order_id + order_item_id | Merchandise price, freight, seller, product |
| order_payments | One row per payment sequence | order_id + payment_sequential | Payment method and value; not joined to GMS fact |
| order_reviews | One row per review | review_id | Review score and comments |
| products | One row per product | product_id | Product/category attributes |
| sellers | One row per seller | seller_id | Seller geography and scorecard |
| geolocation | Many coordinate rows per ZIP prefix | No unique key | Optional mapping / geo enrichment |
| category translation | One row per category | product_category_name | English category label |

All monetary values are in Brazilian reais (BRL). Timestamps are parsed as datetimes by pandas. The pipeline uses the supplied category translation file and keeps the Portuguese category as a fallback.
