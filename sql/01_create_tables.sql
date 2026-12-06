CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS mart;

CREATE TABLE IF NOT EXISTS raw.orders (
 order_id VARCHAR(40), customer_id VARCHAR(40), order_status VARCHAR(30),
 order_purchase_timestamp TIMESTAMP, order_approved_at TIMESTAMP,
 order_delivered_carrier_date TIMESTAMP, order_delivered_customer_date TIMESTAMP,
 order_estimated_delivery_date TIMESTAMP
);
CREATE TABLE IF NOT EXISTS raw.customers (
 customer_id VARCHAR(40), customer_unique_id VARCHAR(40),
 customer_zip_code_prefix INTEGER, customer_city VARCHAR(120), customer_state CHAR(2)
);
CREATE TABLE IF NOT EXISTS raw.order_items (
 order_id VARCHAR(40), order_item_id INTEGER, product_id VARCHAR(40),
 seller_id VARCHAR(40), shipping_limit_date TIMESTAMP, price NUMERIC(12,2),
 freight_value NUMERIC(12,2)
);
CREATE TABLE IF NOT EXISTS raw.order_payments (
 order_id VARCHAR(40), payment_sequential INTEGER, payment_type VARCHAR(40),
 payment_installments INTEGER, payment_value NUMERIC(12,2)
);
CREATE TABLE IF NOT EXISTS raw.order_reviews (
 review_id VARCHAR(40), order_id VARCHAR(40), review_score INTEGER,
 review_comment_title TEXT, review_comment_message TEXT,
 review_creation_date TIMESTAMP, review_answer_timestamp TIMESTAMP
);
CREATE TABLE IF NOT EXISTS raw.products (
 product_id VARCHAR(40), product_category_name VARCHAR(120),
 product_name_lenght INTEGER, product_description_lenght INTEGER,
 product_photos_qty INTEGER, product_weight_g INTEGER,
 product_length_cm INTEGER, product_height_cm INTEGER, product_width_cm INTEGER
);
CREATE TABLE IF NOT EXISTS raw.sellers (
 seller_id VARCHAR(40), seller_zip_code_prefix INTEGER,
 seller_city VARCHAR(120), seller_state CHAR(2)
);
CREATE TABLE IF NOT EXISTS raw.geolocation (
 geolocation_zip_code_prefix INTEGER, geolocation_lat NUMERIC(10,7),
 geolocation_lng NUMERIC(10,7), geolocation_city VARCHAR(120), geolocation_state CHAR(2)
);
CREATE TABLE IF NOT EXISTS raw.category_translation (
 product_category_name VARCHAR(120), product_category_name_english VARCHAR(120)
);
