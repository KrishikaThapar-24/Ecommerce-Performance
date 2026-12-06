-- Row counts
SELECT 'orders' table_name, COUNT(*) row_count FROM raw.orders
UNION ALL SELECT 'items', COUNT(*) FROM raw.order_items
UNION ALL SELECT 'payments', COUNT(*) FROM raw.order_payments
UNION ALL SELECT 'reviews', COUNT(*) FROM raw.order_reviews;

-- Duplicate natural keys
SELECT order_id, order_item_id, COUNT(*) FROM raw.order_items
GROUP BY 1,2 HAVING COUNT(*)>1;
SELECT order_id, COUNT(*) FROM raw.orders GROUP BY 1 HAVING COUNT(*)>1;

-- Orphan checks
SELECT COUNT(*) AS orphan_item_orders
FROM raw.order_items i LEFT JOIN raw.orders o USING(order_id) WHERE o.order_id IS NULL;
SELECT COUNT(*) AS orphan_items_products
FROM raw.order_items i LEFT JOIN raw.products p USING(product_id) WHERE p.product_id IS NULL;

-- Reconciliation: item-grain total should match order-grain sum, without payment fan-out.
SELECT SUM(price) AS raw_item_gms FROM raw.order_items;
SELECT SUM(gms_brl) AS order_level_gms FROM (
 SELECT order_id,SUM(price) gms_brl FROM raw.order_items GROUP BY order_id
) x;
