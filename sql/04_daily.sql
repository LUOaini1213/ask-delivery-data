-- 第 4 步：日汇总表。一行是「哪天下单 × 收货州 × 商品大类」，列都是能直接相加的数。
-- 查数只碰这张表：里面没有订单号、买家编号或卖家编号；订单少的日子，一行可能只有一单。
CREATE OR REPLACE TABLE daily AS
SELECT order_date, state, region, category,
       count(*)                                    AS orders,
       CAST(sum(is_canceled) AS BIGINT)            AS canceled_orders,
       count(goods_value)                          AS priced_orders,
       round(coalesce(sum(goods_value), 0), 2)     AS goods_value,
       round(coalesce(sum(freight), 0), 2)         AS freight,
       CAST(sum(is_delivered) AS BIGINT)           AS delivered_orders,
       round(coalesce(sum(delivery_days), 0), 2)   AS delivery_days_sum,
       CAST(coalesce(sum(is_on_time), 0) AS BIGINT)   AS on_time_orders,
       CAST(coalesce(sum(is_within_7d), 0) AS BIGINT) AS within_7d_orders,
       count(handling_days)                        AS handling_orders,
       round(coalesce(sum(handling_days), 0), 2)   AS handling_days_sum,
       count(transit_days)                         AS transit_orders,
       round(coalesce(sum(transit_days), 0), 2)    AS transit_days_sum,
       CAST(sum(review_count) AS BIGINT)           AS reviews,
       CAST(sum(bad_review_count) AS BIGINT)       AS bad_reviews
FROM fact_orders
GROUP BY order_date, state, region, category
ORDER BY order_date, state, category;
