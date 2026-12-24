-- 第 1 步：把 7 个原始文件和 2 张自己写的对照表读进来，只取用得到的列。
CREATE OR REPLACE TABLE raw_orders AS
SELECT order_id, customer_id, order_status,
       order_purchase_timestamp      AS bought_at,
       order_approved_at             AS paid_at,
       order_delivered_carrier_date  AS picked_up_at,
       order_delivered_customer_date AS received_at,
       order_estimated_delivery_date AS promised_at
FROM read_csv('{raw}/olist_orders_dataset.csv', header = true, sample_size = -1);

CREATE OR REPLACE TABLE raw_items AS
SELECT order_id, order_item_id, product_id, seller_id, price, freight_value
FROM read_csv('{raw}/olist_order_items_dataset.csv', header = true, sample_size = -1);

CREATE OR REPLACE TABLE raw_customers AS
SELECT customer_id, customer_unique_id, customer_city, customer_state
FROM read_csv('{raw}/olist_customers_dataset.csv', header = true, sample_size = -1);

CREATE OR REPLACE TABLE raw_sellers AS
SELECT seller_id, seller_state
FROM read_csv('{raw}/olist_sellers_dataset.csv', header = true, sample_size = -1);

CREATE OR REPLACE TABLE raw_products AS
SELECT product_id, product_category_name
FROM read_csv('{raw}/olist_products_dataset.csv', header = true, sample_size = -1);

CREATE OR REPLACE TABLE raw_reviews AS
SELECT order_id, review_score
FROM read_csv('{raw}/olist_order_reviews_dataset.csv', header = true, sample_size = -1,
              quote = '"', escape = '"');
