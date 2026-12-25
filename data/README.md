# 数据说明

- `daily.csv.gz`：日汇总，一行是「哪天下单 × 收货州 × 商品大类」，由 Olist 公开的订单数据加总而来。没有订单号、买家编号或卖家编号；订单少的日子，一行可能只有一单。
- `raw_manifest.json`：原始文件的网址、大小和 SHA-256。
- `raw/`：原始文件，不进仓。用 `python scripts/fetch_data.py` 下载。

来源是 Olist 的官方仓库 https://github.com/olist/work-at-olist-data （附 MIT 许可）；同一份数据在 Kaggle 上标的是 CC BY-NC-SA 4.0。这里按更严的后者对待：`daily.csv.gz` 和网页里嵌的数据，署名 Olist，不作商业用途，沿用 CC BY-NC-SA 4.0（https://creativecommons.org/licenses/by-nc-sa/4.0/）。
