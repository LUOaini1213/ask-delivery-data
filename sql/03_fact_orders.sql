-- 第 3 步：明细表，一个订单一行。指标的判断都在这里定死，后面只做加总。
CREATE OR REPLACE TABLE fact_orders AS
WITH item_totals AS (
    SELECT order_id,
           count(*)           AS item_count,
           sum(price)         AS goods_value,
           sum(freight_value) AS freight,
           -- 一单有多类商品时，算作最贵那一件的类别和卖家；价钱一样取第一件
           first(product_id ORDER BY price DESC, order_item_id) AS main_product,
           first(seller_id  ORDER BY price DESC, order_item_id) AS main_seller
    FROM raw_items
    GROUP BY order_id
),
review_totals AS (
    SELECT order_id,
           count(*)                              AS review_count,
           count(*) FILTER (review_score <= 2)   AS bad_review_count
    FROM raw_reviews
    GROUP BY order_id
),
timed AS (
    SELECT o.*,
           order_status = 'delivered' AND received_at IS NOT NULL AS delivered
    FROM raw_orders o
)
SELECT o.order_id,
       CAST(o.bought_at AS DATE)                              AS order_date,
       o.order_status,
       c.customer_unique_id,
       c.customer_city,
       c.customer_state                                       AS state,
       s.region,
       coalesce(dc.category, 'other')                         AS category,
       it.main_seller                                         AS seller_id,
       rs.seller_state,
       coalesce(it.item_count, 0)                             AS item_count,
       it.goods_value,
       it.freight,
       CAST(o.order_status = 'canceled' AS INTEGER)           AS is_canceled,
       CAST(o.delivered AS INTEGER)                           AS is_delivered,
       -- 送达天数：从下单到签收，24 小时算一天
       CASE WHEN o.delivered
            THEN round(epoch(o.received_at - o.bought_at) / 86400.0, 4) END AS delivery_days,
       -- 准时：签收日期不晚于承诺日期。承诺时间存的是当天零点，所以只比日期
       CASE WHEN o.delivered
            THEN CAST(CAST(o.received_at AS DATE) <= CAST(o.promised_at AS DATE) AS INTEGER) END AS is_on_time,
       CASE WHEN o.delivered
            THEN CAST(epoch(o.received_at - o.bought_at) <= 7 * 86400 AS INTEGER) END AS is_within_7d,
       -- 备货天数：从付款通过到交给承运商。先后颠倒的记录不算
       CASE WHEN o.delivered AND o.picked_up_at >= o.paid_at
            THEN round(epoch(o.picked_up_at - o.paid_at) / 86400.0, 4) END AS handling_days,
       -- 运输天数：从交给承运商到签收。先后颠倒的记录不算
       CASE WHEN o.delivered AND o.received_at >= o.picked_up_at
            THEN round(epoch(o.received_at - o.picked_up_at) / 86400.0, 4) END AS transit_days,
       coalesce(rv.review_count, 0)                           AS review_count,
       coalesce(rv.bad_review_count, 0)                       AS bad_review_count
FROM timed o
JOIN raw_customers c      ON c.customer_id = o.customer_id
JOIN dim_state s          ON s.state = c.customer_state
LEFT JOIN item_totals it  ON it.order_id = o.order_id
LEFT JOIN raw_products p  ON p.product_id = it.main_product
LEFT JOIN dim_category dc ON dc.product_category_name = p.product_category_name
LEFT JOIN raw_sellers rs  ON rs.seller_id = it.main_seller
LEFT JOIN review_totals rv ON rv.order_id = o.order_id;
