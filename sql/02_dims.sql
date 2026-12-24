-- 第 2 步：维度表。州和大区的中英文名、商品大类的归法都是自己写的对照表。
CREATE OR REPLACE TABLE dim_state AS
SELECT state, name_zh, name_en, region
FROM read_csv('{config}/states.csv', header = true);

CREATE OR REPLACE TABLE dim_category AS
SELECT product_category_name, "group" AS category
FROM read_csv('{config}/categories.csv', header = true);

CREATE OR REPLACE TABLE dim_date AS
SELECT CAST(d AS DATE)           AS order_date,
       year(d)                   AS year,
       quarter(d)                AS quarter,
       month(d)                  AS month,
       isodow(d)                 AS weekday
FROM (SELECT unnest(generate_series(DATE '2016-09-01', DATE '2018-10-31', INTERVAL 1 DAY)) AS d);
