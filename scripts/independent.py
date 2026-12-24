"""另一段独立的代码：不看数仓、不看 SQL，直接用 pandas 从原始文件算 13 个指标。

它有两个用处：核对数仓（check_metrics.py），给评测题算标准答案（make_gold.py）。
为了保持独立，这里不 import askdata，也不读 config/metrics.json，口径按文字说明另写一遍。
"""
import csv
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DAY = np.timedelta64(1, "D")

METRICS = ["orders", "delivered_orders", "cancel_rate", "goods_value", "freight_total",
           "freight_per_order", "freight_ratio", "delivery_days", "handling_days", "transit_days",
           "on_time_rate", "within_7d_rate", "bad_review_rate"]


def load(raw=ROOT / "data" / "raw"):
    """读原始文件，拼成一单一行，只放算指标要用的列。"""
    raw = Path(raw)
    times = {"order_purchase_timestamp": "bought", "order_approved_at": "paid",
             "order_delivered_carrier_date": "handed", "order_delivered_customer_date": "received",
             "order_estimated_delivery_date": "promised"}
    orders = pd.read_csv(raw / "olist_orders_dataset.csv", parse_dates=list(times)).rename(columns=times)

    buyers = pd.read_csv(raw / "olist_customers_dataset.csv", usecols=["customer_id", "customer_state"])
    orders["state"] = orders["customer_id"].map(buyers.set_index("customer_id")["customer_state"])
    with open(ROOT / "config" / "states.csv", encoding="utf-8") as handle:
        region_of = {row["state"]: row["region"] for row in csv.DictReader(handle)}
    orders["region"] = orders["state"].map(region_of)

    items = pd.read_csv(raw / "olist_order_items_dataset.csv",
                        usecols=["order_id", "order_item_id", "product_id", "price", "freight_value"])
    per_order = items.groupby("order_id")[["price", "freight_value"]].sum()
    orders = orders.join(per_order, on="order_id")

    products = pd.read_csv(raw / "olist_products_dataset.csv", usecols=["product_id", "product_category_name"])
    with open(ROOT / "config" / "categories.csv", encoding="utf-8") as handle:
        group_of = {row["product_category_name"]: row["group"] for row in csv.DictReader(handle)}
    items["group"] = items["product_id"].map(products.set_index("product_id")["product_category_name"]).map(group_of)
    dearest = items.sort_values(["order_id", "price", "order_item_id"], ascending=[True, False, True])
    dearest = dearest.drop_duplicates("order_id").set_index("order_id")["group"]
    orders["category"] = orders["order_id"].map(dearest).fillna("other")

    stars = pd.read_csv(raw / "olist_order_reviews_dataset.csv", usecols=["order_id", "review_score"])
    orders["reviews"] = orders["order_id"].map(stars.groupby("order_id").size()).fillna(0)
    low = stars[stars["review_score"].isin([1, 2])]
    orders["low_reviews"] = orders["order_id"].map(low.groupby("order_id").size()).fillna(0)

    got = (orders["order_status"] == "delivered") & orders["received"].notna()
    orders["got"] = got
    orders["days"] = ((orders["received"] - orders["bought"]) / DAY).where(got)
    orders["prep"] = ((orders["handed"] - orders["paid"]) / DAY).where(got)
    orders["road"] = ((orders["received"] - orders["handed"]) / DAY).where(got)
    orders.loc[orders["prep"] < 0, "prep"] = np.nan
    orders.loc[orders["road"] < 0, "road"] = np.nan
    late = orders["received"].dt.normalize() > orders["promised"].dt.normalize()
    orders["punctual"] = (~late).where(got)
    orders["date"] = orders["bought"].dt.normalize()
    return orders[["date", "state", "region", "category", "order_status", "price", "freight_value",
                   "reviews", "low_reviews", "got", "days", "prep", "road", "punctual"]]


def value(part, metric):
    """在一批订单上算一个指标。算不出（没有分母）返回 None。"""
    got = part[part["got"]]

    def share(top, bottom):
        return float(top) / float(bottom) if bottom else None

    if metric == "orders":
        return float(len(part))
    if metric == "delivered_orders":
        return float(len(got))
    if metric == "cancel_rate":
        return share((part["order_status"] == "canceled").sum(), len(part))
    if metric == "goods_value":
        return float(part["price"].sum())
    if metric == "freight_total":
        return float(part["freight_value"].sum())
    if metric == "freight_per_order":
        return share(part["freight_value"].sum(), part["price"].notna().sum())
    if metric == "freight_ratio":
        return share(part["freight_value"].sum(), part["price"].sum())
    if metric == "delivery_days":
        return share(got["days"].sum(), got["days"].notna().sum())
    if metric == "handling_days":
        return share(got["prep"].sum(), got["prep"].notna().sum())
    if metric == "transit_days":
        return share(got["road"].sum(), got["road"].notna().sum())
    if metric == "on_time_rate":
        return share(got["punctual"].astype(float).sum(), len(got))
    if metric == "within_7d_rate":
        return share((got["days"] <= 7).sum(), len(got))
    if metric == "bad_review_rate":
        return share(part["low_reviews"].sum(), part["reviews"].sum())
    # 下面几个不在 13 个指标里，只有个别考题的原文问到，算标准答案时才用
    if metric == "within_7d_orders":
        return float((got["days"] <= 7).sum())
    if metric == "on_time_orders":
        return float(got["punctual"].astype(float).sum())
    if metric == "canceled_orders":
        return float((part["order_status"] == "canceled").sum())
    if metric == "freight_share_paid":
        return share(part["freight_value"].sum(), part["price"].sum() + part["freight_value"].sum())
    if metric == "canceled_goods_value":
        return float(part.loc[part["order_status"] == "canceled", "price"].sum())
    raise KeyError(metric)


def bucket(part, dim):
    """按一个维度给每一单贴标签。"""
    date = part["date"]
    if dim == "day":
        return date.dt.strftime("%Y-%m-%d")
    if dim == "week":
        return (date - pd.to_timedelta(date.dt.day_of_week, unit="D")).dt.strftime("%Y-%m-%d")
    if dim == "month":
        return date.dt.strftime("%Y-%m")
    if dim == "quarter":
        return date.dt.year.astype(str) + "-Q" + date.dt.quarter.astype(str)
    if dim == "year":
        return date.dt.year.astype(str)
    if dim == "weekday":
        return (date.dt.day_of_week + 1).astype(str)
    return part[dim]
