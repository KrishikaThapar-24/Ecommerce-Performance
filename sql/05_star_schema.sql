-- Dimensional serving layer. Run after raw CSV import.
CREATE SCHEMA IF NOT EXISTS dw;
CREATE OR REPLACE VIEW dw.dim_customer AS
SELECT customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state FROM raw.customers;
CREATE OR REPLACE VIEW dw.dim_seller AS
SELECT seller_id, seller_zip_code_prefix, seller_city, seller_state FROM raw.sellers;
CREATE OR REPLACE VIEW dw.dim_product AS
SELECT p.product_id, COALESCE(t.product_category_name_english,p.product_category_name,'unknown') AS category,
       p.product_category_name AS category_original, p.product_weight_g, p.product_length_cm,
       p.product_height_cm, p.product_width_cm
FROM raw.products p LEFT JOIN raw.category_translation t ON t.product_category_name=p.product_category_name;
CREATE OR REPLACE VIEW dw.dim_date AS
SELECT d::date AS date_key, EXTRACT(YEAR FROM d)::int AS calendar_year,
       EXTRACT(QUARTER FROM d)::int AS calendar_quarter, EXTRACT(MONTH FROM d)::int AS month_number,
       TO_CHAR(d,'Mon') AS month_name, TO_CHAR(d,'YYYY-MM') AS year_month
FROM generate_series('2016-01-01'::date,'2020-12-31'::date,'1 day'::interval) d;
-- Fact grain: one row per order line; price is additive GMS.
CREATE OR REPLACE VIEW dw.fact_order_items AS
SELECT i.order_id, i.order_item_id, i.product_id, i.seller_id, o.customer_id,
       o.order_purchase_timestamp::date AS purchase_date_key, i.price AS gms_brl, i.freight_value,
       o.order_status,
       CASE WHEN o.order_delivered_customer_date IS NOT NULL AND o.order_estimated_delivery_date IS NOT NULL
         AND o.order_delivered_customer_date > o.order_estimated_delivery_date THEN TRUE ELSE FALSE END AS is_late_delivery
FROM raw.order_items i JOIN raw.orders o ON o.order_id=i.order_id
WHERE o.order_status IN ('delivered','shipped','invoiced','processing','approved') AND o.order_purchase_timestamp IS NOT NULL;
-- Fact grain: one row per order; use for distinct order counts and delivery metrics.
CREATE OR REPLACE VIEW dw.fact_orders AS
WITH review_order AS (SELECT order_id, AVG(review_score::numeric) AS review_score FROM raw.order_reviews GROUP BY order_id)
SELECT o.order_id, o.customer_id, o.order_purchase_timestamp::date AS purchase_date_key, o.order_status,
       r.review_score,
       CASE WHEN o.order_status='delivered' AND o.order_delivered_customer_date IS NOT NULL
         AND o.order_estimated_delivery_date IS NOT NULL
         AND o.order_delivered_customer_date > o.order_estimated_delivery_date THEN TRUE ELSE FALSE END AS is_late_delivery
FROM raw.orders o LEFT JOIN review_order r ON r.order_id=o.order_id
WHERE o.order_status IN ('delivered','shipped','invoiced','processing','approved') AND o.order_purchase_timestamp IS NOT NULL;
CREATE OR REPLACE VIEW dw.seller_monthly_gms AS
SELECT seller_id, DATE_TRUNC('month',purchase_date_key)::date AS sales_month, SUM(gms_brl) AS actual_gms_brl
FROM dw.fact_order_items GROUP BY seller_id, DATE_TRUNC('month',purchase_date_key)::date;
