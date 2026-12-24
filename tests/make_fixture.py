"""造一小套假数据给测试用。全部是虚构的，编号一看就知道不是真的。

    python tests/make_fixture.py

除了随机的订单，还故意放进容易算错的情况：承诺当天晚上才送到、刚好 7 天整、
付款和交货的先后记反、状态是已签收却没有签收时间、一单三条评价、没有商品明细、两件商品一样贵。
"""
import csv
import datetime as dt
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent / "fixture"
STATES = ["SP", "RJ", "MG", "RS", "BA", "RR"]
KINDS = ["cama_mesa_banho", "beleza_saude", "moveis_sala", "automotivo", ""]


def stamp(t):
    return t.strftime("%Y-%m-%d %H:%M:%S") if t else ""


def write(name, header, rows):
    HERE.mkdir(exist_ok=True)
    with open(HERE / name, "w", encoding="utf-8", newline="") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(header)
        out.writerows(rows)


def main():
    rng = random.Random(3)
    orders, items, buyers, reviews = [], [], [], []

    def add(number, bought, status, paid, handed, received, promised, state, goods, stars):
        order = f"fake-order-{number:04d}"
        orders.append([order, f"fake-buyer-{number:04d}", status] + [stamp(t) for t in (bought, paid, handed, received, promised)])
        buyers.append([f"fake-buyer-{number:04d}", f"fake-person-{number % 300:04d}", "00000", "fake city", state])
        for i, (product, price, freight) in enumerate(goods):
            items.append([order, i + 1, product, f"fake-seller-{number % 7}", stamp(bought), f"{price:.2f}", f"{freight:.2f}"])
        for i, star in enumerate(stars):
            reviews.append([f"fake-review-{number:04d}-{i}", order, star, "", 'he said "ok", fine' if i == 0 else "", stamp(bought), stamp(bought)])

    for n in range(1, 401):
        bought = dt.datetime(2017, 1, 1) + dt.timedelta(minutes=rng.randrange(600 * 1440))
        paid = bought + dt.timedelta(minutes=rng.randrange(5, 2000))
        handed = paid + dt.timedelta(hours=rng.randrange(1, 200))
        received = handed + dt.timedelta(hours=rng.randrange(10, 700))
        promised = (bought + dt.timedelta(days=rng.randrange(8, 40))).replace(hour=0, minute=0, second=0)
        status = rng.choices(["delivered", "shipped", "canceled", "unavailable"], [88, 5, 4, 3])[0]
        goods = [(f"fake-product-{rng.randrange(10)}", rng.randrange(500, 90000) / 100, rng.randrange(0, 6000) / 100)
                 for _ in range(rng.choice([1, 1, 1, 2, 3]))]
        stars = [rng.choice([1, 2, 3, 4, 5, 5, 5]) for _ in range(rng.choices([0, 1, 2], [3, 94, 3])[0])]
        if status != "delivered":
            received = None
        if status in ("canceled", "unavailable"):
            handed = None
        if status == "unavailable":
            goods = []
        add(n, bought, status, paid, handed, received, promised, rng.choice(STATES), goods, stars)

    day = dt.datetime(2018, 3, 5, 10, 0, 0)
    hours = lambda h: day + dt.timedelta(hours=h)
    one = [("fake-product-1", 50.0, 10.0)]
    promised = dt.datetime(2018, 3, 12)
    add(501, day, "delivered", hours(1), hours(20), dt.datetime(2018, 3, 12, 23, 50), promised, "SP", one, [5])  # 承诺当天深夜送到：准时
    add(502, day, "delivered", hours(1), hours(20), dt.datetime(2018, 3, 13, 0, 5), promised, "SP", one, [1])  # 过了零点：晚到
    add(503, day, "delivered", hours(1), hours(20), hours(168), promised, "SP", one, [2])  # 刚好 168 小时：算 7 天内
    add(504, day, "delivered", hours(1), hours(20), hours(168) + dt.timedelta(seconds=1), promised, "SP", one, [3])  # 多一秒：不算
    add(505, day, "delivered", hours(30), hours(20), hours(100), promised, "RJ", one, [4])  # 先交货后付款：备货天数不算
    add(506, day, "delivered", hours(1), hours(120), hours(100), promised, "RJ", one, [4])  # 先签收后交货：运输天数不算
    add(507, day, "delivered", hours(1), hours(20), None, promised, "MG", one, [5])  # 没有签收时间：不算签收
    add(508, day, "delivered", None, hours(20), hours(90), promised, "MG", one, [1, 2, 5])  # 三条评价，没有付款时间
    add(509, day, "canceled", hours(1), hours(20), hours(100), promised, "MG", one, [1])  # 取消了却有签收时间：不算签收
    add(510, day, "delivered", hours(1), hours(20), hours(50), promised, "BA",
        [("fake-product-1", 80.0, 5.0), ("fake-product-2", 80.0, 5.0)], [5])  # 一样贵：算第一件的类别
    add(511, dt.datetime(2016, 10, 3), "delivered", dt.datetime(2016, 10, 3, 5), dt.datetime(2016, 10, 5),
        dt.datetime(2016, 10, 12), dt.datetime(2016, 10, 20), "RR", one, [5])  # 数据不全的年份

    write("olist_orders_dataset.csv", ["order_id", "customer_id", "order_status", "order_purchase_timestamp", "order_approved_at",
                                       "order_delivered_carrier_date", "order_delivered_customer_date", "order_estimated_delivery_date"], orders)
    write("olist_order_items_dataset.csv", ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"], items)
    write("olist_customers_dataset.csv", ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"], buyers)
    write("olist_sellers_dataset.csv", ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
          [[f"fake-seller-{i}", "00000", "fake city", STATES[i % 6]] for i in range(7)])
    write("olist_products_dataset.csv", ["product_id", "product_category_name"], [[f"fake-product-{i}", KINDS[i % 5]] for i in range(10)])
    write("olist_order_reviews_dataset.csv", ["review_id", "order_id", "review_score", "review_comment_title", "review_comment_message",
                                              "review_creation_date", "review_answer_timestamp"], reviews)
    print("orders", len(orders), "items", len(items), "reviews", len(reviews))


if __name__ == "__main__":
    main()
