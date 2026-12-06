CREATE OR REPLACE VIEW mart.v_order_kpis AS
WITH item_gms AS (
 SELECT order_id, SUM(price) AS gms_brl, COUNT(*) AS item_count
 FROM raw.order_items GROUP BY order_id
),
review_by_order AS (
 SELECT order_id, AVG(review_score::numeric) AS review_score
 FROM raw.order_reviews GROUP BY order_id
)
SELECT o.order_id, o.order_purchase_timestamp,
       DATE_TRUNC('month',o.order_purchase_timestamp)::date AS order_month,
       o.order_status, c.customer_state,
       COALESCE(i.gms_brl,0) AS gms_brl, COALESCE(i.item_count,0) AS item_count,
       r.review_score,
       CASE WHEN o.order_status='delivered'
         AND o.order_delivered_customer_date IS NOT NULL
         AND o.order_estimated_delivery_date IS NOT NULL
         AND o.order_delivered_customer_date > o.order_estimated_delivery_date
         THEN 1 ELSE 0 END AS is_late
FROM raw.orders o
LEFT JOIN raw.customers c ON c.customer_id=o.customer_id
LEFT JOIN item_gms i ON i.order_id=o.order_id
LEFT JOIN review_by_order r ON r.order_id=o.order_id
WHERE o.order_status IN ('delivered','shipped','invoiced','processing','approved')
  AND o.order_purchase_timestamp IS NOT NULL;

CREATE OR REPLACE VIEW mart.v_monthly_kpis AS
SELECT order_month,
       SUM(gms_brl) AS gms_brl,
       COUNT(DISTINCT order_id) AS orders,
       SUM(gms_brl)/NULLIF(COUNT(DISTINCT order_id),0) AS aov_brl,
       AVG(review_score) AS avg_review_score,
       SUM(is_late)::numeric/NULLIF(COUNT(*) FILTER (WHERE order_status='delivered'),0) AS late_delivery_rate
FROM mart.v_order_kpis
GROUP BY order_month;

CREATE OR REPLACE VIEW mart.v_category_kpis AS
SELECT COALESCE(t.product_category_name_english,p.product_category_name,'unknown') AS category,
       SUM(i.price) AS gms_brl, COUNT(*) AS item_count,
       COUNT(DISTINCT i.seller_id) AS seller_count
FROM raw.order_items i
JOIN raw.orders o ON o.order_id=i.order_id
LEFT JOIN raw.products p ON p.product_id=i.product_id
LEFT JOIN raw.category_translation t ON t.product_category_name=p.product_category_name
WHERE o.order_status IN ('delivered','shipped','invoiced','processing','approved')
GROUP BY 1;

CREATE OR REPLACE VIEW mart.v_seller_gms AS
SELECT i.seller_id, s.seller_state, SUM(i.price) AS gms_brl,
       COUNT(*) AS item_count
FROM raw.order_items i
JOIN raw.orders o ON o.order_id=i.order_id
LEFT JOIN raw.sellers s ON s.seller_id=i.seller_id
WHERE o.order_status IN ('delivered','shipped','invoiced','processing','approved')
GROUP BY i.seller_id,s.seller_state;
