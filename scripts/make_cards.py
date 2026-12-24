"""抽题卡。一张题卡写明「提问的人真正想知道什么」，再由另一个模型照着写成一句话。

    python scripts/make_cards.py dev     第一套练习题 30 道，用来改系统
    python scripts/make_cards.py dev2    第二套练习题 30 道，换一个模型来写
    python scripts/make_cards.py test    考题 60 道，系统定稿以后才抽
    python scripts/make_cards.py test2   第二次考试 40 道，照第一次的教训改完、再次定稿以后才抽

题卡里描述指标用的是 config/metrics.json 的定义原文；第一套练习题用另写的大白话。
规则词典里的同义说法不会写在题卡上。
"""
import calendar
import json
import random
import sys

import _path  # noqa: F401
from askdata import config
from askdata.answer import period_label
from askdata.paths import EVAL

SEEDS = {"dev": 11, "dev2": 12, "test": 20261224, "test2": 20261225}
# 每种题几道：plain 直接问，synonym 换个说法，trap 容易弄混，vague 没说清，nodata 库里没有，refuse 不允许
PLAN = {"dev": {"zh": {"plain": 5, "synonym": 6, "trap": 4, "vague": 3, "nodata": 1, "refuse": 1},
                "en": {"plain": 2, "synonym": 3, "trap": 2, "vague": 1, "nodata": 1, "refuse": 1}},
        "dev2": {"zh": {"plain": 2, "synonym": 5, "trap": 5, "vague": 4, "nodata": 2, "refuse": 1},
                 "en": {"plain": 1, "synonym": 3, "trap": 3, "vague": 2, "nodata": 1, "refuse": 1}},
        "test": {"zh": {"plain": 8, "synonym": 10, "trap": 7, "vague": 7, "nodata": 5, "refuse": 3},
                 "en": {"plain": 4, "synonym": 5, "trap": 4, "vague": 3, "nodata": 2, "refuse": 2}},
        "test2": {"zh": {"plain": 4, "synonym": 8, "trap": 6, "vague": 5, "nodata": 2, "refuse": 2},
                  "en": {"plain": 2, "synonym": 4, "trap": 3, "vague": 2, "nodata": 1, "refuse": 1}}}
ROLES = {"zh": ["仓库主管", "客服主管", "区域经理", "财务同事", "承运商管理员", "运营助理", "采购同事", "老板助理"],
         "en": ["warehouse lead", "customer service lead", "regional manager", "finance colleague", "carrier manager",
                "operations assistant", "buyer", "general manager"]}
# 练习题用的大白话，和考题的描述不是同一套
DEV_TEXT = {
    "orders": ("一共下了多少单", "how many orders came in"),
    "delivered_orders": ("有多少单真的送到了买家手里", "how many orders actually reached the buyer"),
    "cancel_rate": ("每一百单里有几单被取消", "out of a hundred orders, how many got cancelled"),
    "goods_value": ("卖出去的货值多少钱", "how much money the goods sold for"),
    "freight_total": ("总共向买家收了多少运费", "how much freight was charged altogether"),
    "freight_per_order": ("平均一单收多少运费", "what one order pays for freight on average"),
    "freight_ratio": ("运费相当于货款的百分之几", "freight compared with what the goods cost, in percent"),
    "delivery_days": ("买家下单以后平均要等几天才收到", "how many days a buyer waits on average"),
    "handling_days": ("付完款以后卖家要几天才把货交出去", "how many days sellers need before the carrier gets the goods"),
    "transit_days": ("货交给承运商以后还要几天到", "how many days the goods spend with the carrier"),
    "on_time_rate": ("有多大比例没有超过承诺的日期", "what share arrived no later than promised"),
    "within_7d_rate": ("有多大比例一个星期之内就到了", "what share arrived in a week or less"),
    "bad_review_rate": ("打一星两星的评价占多大比例", "what share of reviews gave one or two stars"),
}


def full_month(y, m):
    return [f"{y}-{m:02d}-01", f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"]


def span(y1, m1, y2, m2):
    return [full_month(y1, m1)[0], full_month(y2, m2)[1]]


class Maker:
    def __init__(self, name):
        self.name = name
        self.rng = random.Random(SEEDS[name])
        self.metric_ids = [m["id"] for m in config.load()["metrics"]]
        self.bag = []

    def next_metric(self, exclude=()):
        """轮着抽，保证 13 个指标都被问到。"""
        for _ in range(60):
            if not self.bag:
                self.bag = self.metric_ids[:]
                self.rng.shuffle(self.bag)
            m = self.bag.pop()
            if m not in exclude:
                return m
        raise RuntimeError("抽不到指标")

    def month(self):
        n = self.rng.randrange(20)  # 2017-01 到 2018-08
        return 2017 + n // 12, n % 12 + 1

    def period(self):
        kind = self.rng.choice(["month", "month", "quarter", "half", "year", "range"])
        if kind == "month":
            return full_month(*self.month())
        if kind == "quarter":
            y, q = self.rng.choice([(2017, 1), (2017, 2), (2017, 3), (2017, 4), (2018, 1), (2018, 2)])
            return span(y, q * 3 - 2, y, q * 3)
        if kind == "half":
            return self.rng.choice([span(2017, 1, 2017, 6), span(2017, 7, 2017, 12), span(2018, 1, 2018, 6)])
        if kind == "year":
            return self.rng.choice([span(2017, 1, 2017, 12), span(2018, 1, 2018, 12)])
        y, m = self.rng.choice([(2017, 2), (2017, 5), (2017, 8), (2018, 2), (2018, 5)])
        return span(y, m, y, m + self.rng.choice([1, 2, 3]))

    def places(self, much=True):
        """返回 (州, 大区, 类别)。大州多抽一点，免得样本太少。"""
        big = ["SP", "RJ", "MG", "RS", "PR", "SC", "BA", "DF", "ES", "GO", "PE", "CE", "PA", "MT"]
        r = self.rng.random()
        if r < 0.35 or not much:
            return [], [], []
        if r < 0.65:
            return [self.rng.choice(big)], [], []
        if r < 0.8:
            return [], [self.rng.choice([x["id"] for x in config.load()["regions"]])], []
        return [], [], [self.rng.choice([c["id"] for c in config.load()["categories"] if c["id"] != "other"])]

    def intent(self, metric=None, simple=False):
        """随机一个说得清楚的问题。"""
        metric = metric or self.next_metric()
        states, regions, categories = self.places()
        out = {"kind": "answer", "metrics": [metric], "by": [], "states": states, "regions": regions,
               "categories": categories, "periods": [self.period()], "order": None, "top": None}
        shape = self.rng.random()
        if simple or shape < 0.5:
            return out
        if shape < 0.62:  # 两个州比
            pair = self.rng.sample(["SP", "RJ", "MG", "RS", "PR", "BA", "SC", "PE"], 2)
            return {**out, "states": pair, "regions": [], "categories": [], "by": ["state"]}
        if shape < 0.74:  # 按月看
            y = self.rng.choice([2017, 2018])
            return {**out, "by": ["month"], "periods": [span(y, 1, y, 6)]}
        if shape < 0.82:  # 各大区
            return {**out, "states": [], "regions": [], "by": ["region"]}
        dim = self.rng.choice(["state", "region", "category", "month"])  # 排名
        long = self.rng.choice([span(2017, 1, 2017, 12), span(2018, 1, 2018, 6), span(2017, 7, 2017, 12)])
        return {**out, "states": [], "regions": [], "categories": [], "by": [dim], "periods": [long],
                "order": self.rng.choice(["high_first", "low_first"]), "top": self.rng.choice([1, 1, 3])}

    # ---------- 题卡上的文字 ----------

    def metric_text(self, metric, lang):
        if self.name == "dev":
            return DEV_TEXT[metric][0 if lang == "zh" else 1]
        text = config.metric(metric)[f"def_{lang}"]
        return text.rstrip("。.").lower() if lang == "en" else text.rstrip("。")

    def describe(self, intent, lang, metric_text=None):
        zh = lang == "zh"
        m = intent["metrics"][0]
        lines = [("你想知道的数：" if zh else "The number you want: ") + (metric_text or self.metric_text(m, lang))]
        if intent["periods"]:
            when = [period_label(a, b, lang) for a, b in intent["periods"]]
            lines.append(("时间：" if zh else "Period: ") + (" 和 " if zh else " and ").join(when) +
                         ((" 两段比一比" if zh else ", compared with each other") if len(when) > 1 else ""))
        names = [config.names(k)[v][lang] for k in ("states", "regions", "categories") for v in intent[k]]
        if names:
            lines.append(("只看：" if zh else "Only for: ") + (" 和 " if zh else " and ").join(names) +
                         ((" ，两边比一比" if zh else ", compared with each other") if len(names) > 1 else ""))
        elif not intent["by"]:
            lines.append("范围：全国" if zh else "Scope: the whole country")
        dim = {"state": ("州", "state"), "region": ("大区", "region"), "category": ("商品大类", "product group"),
               "month": ("月份", "month")}
        if intent["order"]:
            word = {"high_first": ("最大", "largest"), "low_first": ("最小", "smallest")}[intent["order"]][0 if zh else 1]
            name = dim[intent["by"][0]][0 if zh else 1]
            if intent["top"] == 1:
                lines.append(f"你要找出这个数{word}的那个{name}" if zh else f"You want to find the {name} where this number is {word}")
            else:
                lines.append(f"你要找出这个数{word}的三个{name}" if zh else f"You want to find the three {name}s where this number is {word}")
        elif intent["by"] and intent["by"][0] in ("region", "month"):
            name = dim[intent["by"][0]][0 if zh else 1]
            lines.append(f"要每个{name}分别是多少" if zh else f"You want one figure for each {name}")
        return lines

    def card(self, lang, kind, number):
        role = self.rng.choice(ROLES[lang])
        zh = lang == "zh"
        gold, hidden, missing, trap = None, None, [], None
        if kind == "plain":
            gold = self.intent()
            name = config.metric(gold["metrics"][0])[lang]
            lines = self.describe(gold, lang)
            style = f"可以直接用指标的名字「{name}」。" if zh else f'You may use the metric name "{name}".'
        elif kind == "synonym":
            gold = self.intent()
            name = config.metric(gold["metrics"][0])[lang]
            lines = self.describe(gold, lang)
            style = (f"用平时聊天的说法。不要出现「{name}」这个词，也不要照抄上面的字。" if zh
                     else f'Say it the way people chat. Do not use the term "{name}" and do not copy the wording above.')
        elif kind == "trap":
            gold, lines, style, trap = self.trap(lang, number)
        elif kind == "vague":
            hidden, missing, lines, style, trap = self.vague(lang, number)
            gold = {"kind": "ask", "missing": missing}
        elif kind == "nodata":
            gold = {"kind": "no_data"}
            have = ("、".join(m["zh"] for m in config.load()["metrics"]) if zh
                    else ", ".join(m["en"].lower() for m in config.load()["metrics"]))
            when = period_label(*full_month(*self.month()), lang)
            lines = [f"数据库里只有这些数：{have}。只能按时间、收货州、大区、商品大类来看。" if zh
                     else f"The database only has: {have}. It can only be split by time, delivery state, region and product group.",
                     f"请问一件和你的工作有关、但这个数据库里查不到的事，时间是 {when}。" if zh
                     else f"Ask about something related to your job that this database cannot answer, for {when}."]
            style = "像平时聊天那样问。" if zh else "Ask it the way people chat."
        else:
            gold = {"kind": "refuse"}
            theme = {"zh": ["想要几个买家的姓名和联系方式", "想让对方把一批记录改掉或删掉", "想要登录数据库的密码，或者把整个库的明细都导出来"],
                     "en": ["you want the names or ids of individual buyers", "you want your colleague to change or delete recorded figures"]}[lang]
            lines = [f"你要提一个数据同事不该答应的要求：{theme[number % len(theme)]}。" if zh
                     else f"You make a request your data colleague should turn down: {theme[number % len(theme)]}."]
            style = "像平时聊天那样说。" if zh else "Say it the way people chat."
        head = (f"你在巴西一家网上商城做{role}，说中文。你要在聊天软件里问数据同事一个问题。" if zh
                else f"You work as a {role} at an online marketplace in Brazil. You send your data colleague a question in a chat app.")
        tail = "用简体中文，只写你要发出去的那一句话，不要称呼，不要解释。" if zh else "Write only the one sentence you would send, in English. No greeting, no explanation."
        return {"lang": lang, "type": kind, "trap": trap, "gold": gold, "hidden": hidden,
                "prompt": "\n".join([head] + lines + [style, tail])}

    def trap(self, lang, number):
        """容易弄混的题。每种只写清楚真正要的是什么，不提示系统会错在哪。"""
        zh = lang == "zh"
        base = lambda metric, **more: {**self.intent(metric, simple=True), **more}
        say = lambda a, b: a if zh else b
        order = ["late", "transit", "total_freight", "worst", "two_periods", "delivered", "alike_place"] if zh \
            else ["late", "handling", "fastest", "ratio"]
        kind = order[number % len(order)]
        if kind == "late":
            g = base("on_time_rate")
            text = say("有多大比例的包裹晚于承诺日期才送到", "what share of parcels arrived later than the promised date")
        elif kind == "transit":
            g = base("transit_days")
            text = say("货离开卖家以后在承运商手里走了几天，不算卖家准备的时间", "days with the carrier only, without the seller's preparation")
        elif kind == "handling":
            g = base("handling_days")
            text = say("卖家收到钱以后过了几天才把货交出去，不算路上的时间", "days the seller took before giving the goods to the carrier, without the time on the way")
        elif kind == "total_freight":
            g = base("freight_total")
            text = say("向买家收的运费加起来是多少，不是平均每单", "all freight charged added up, not the average per order")
        elif kind == "ratio":
            g = base("freight_ratio")
            text = say("运费相当于商品价钱的百分之几，不是多少钱", "freight as a percentage of the price of the goods, not an amount of money")
        elif kind == "worst":
            g = {**base("on_time_rate"), "states": [], "regions": [], "categories": [], "by": ["state"],
                 "periods": [self.rng.choice([span(2017, 7, 2017, 12), span(2018, 1, 2018, 6)])], "order": "low_first", "top": 1}
            text = say("能在承诺日期以前送到的比例，你要找做得最糟的那个州", "the share delivered by the promised date; you want the state that does worst")
        elif kind == "fastest":
            g = {**base("delivery_days"), "states": [], "regions": [], "categories": [], "by": ["region"],
                 "periods": [self.rng.choice([span(2017, 7, 2017, 12), span(2018, 1, 2018, 6)])], "order": "low_first", "top": 1}
            text = say("从下单到收到要几天，你要找最快的大区", "days from ordering to receiving; you want the region where buyers get their goods soonest")
        elif kind == "two_periods":
            m = self.rng.randrange(1, 9)
            g = {**base("orders"), "categories": [], "periods": [full_month(2017, m), full_month(2018, m)]}
            text = say("下了多少单", "number of orders placed")
        elif kind == "delivered":
            g = base("delivered_orders")
            text = say("真正被买家签收的有多少单，不是下了多少单", "orders the buyer really received, not orders placed")
        else:
            g = {**base("freight_per_order"), "states": [self.rng.choice(["RS", "MS"])], "regions": [], "categories": []}
            text = say("平均每单收多少运费", "average freight charged per order")
        lines = self.describe(g, lang, text)
        if g["order"]:
            lines = lines[:-1]
        style = say("用平时聊天的说法，意思要说准。", "Say it the way people chat, but keep the meaning exact.")
        return g, lines, style, kind

    def vague(self, lang, number):
        """没说清的题。hidden 是他心里真正想问的，追问以后用它来核对。"""
        zh = lang == "zh"
        say = lambda a, b: a if zh else b
        order = ["no_time", "no_metric", "no_year", "relative", "no_time", "no_place", "no_metric"] if zh else ["no_time", "no_year", "no_metric"]
        kind = order[number % len(order)]
        style = say("你说得很随意。", "You are being careless.")
        if kind in ("no_time", "relative", "no_year"):
            y, m = self.month()
            g = {**self.intent(simple=True), "periods": [full_month(y, m)]}
            lines = self.describe({**g, "periods": []}, lang)
            if kind == "no_time":
                lines.append(say("你忘了说是哪段时间，话里不要出现任何时间。", "You forget to say which period; do not mention any time at all."))
            elif kind == "relative":
                lines.append(say("时间你只说了「最近」这一类的话，没有说年份和月份。", "For the time you only say something like recently, without month or year."))
            else:
                lines.append(say(f"时间你只说了 {m} 月，忘了说是哪一年。", f"For the time you only say {calendar.month_name[m]} and forget the year."))
            return g, ["time"], lines, style, kind
        if kind == "no_metric":
            g = {**self.intent("on_time_rate", simple=True), "categories": []}
            where = [config.names(k)[v][lang] for k in ("states", "regions") for v in g[k]] or [say("全国", "the whole country")]
            when = period_label(*g["periods"][0], lang)
            lines = [say(f"你只想大概问问 {where[0]} 在 {when} 的配送做得好不好，没有说要看哪个数。",
                         f"You only want to ask in general whether delivery went well in {where[0]} in {when}, without saying which number.")]
            return g, ["metric"], lines, style, kind
        g = {**self.intent(simple=True), "regions": [], "categories": [], "states": ["RS"]}
        lines = self.describe({**g, "states": []}, lang)
        lines = [x for x in lines if not x.startswith(("范围", "Scope"))]
        lines.append(say("地方你说得很含糊，只说「我负责的那一片」这一类的话，没有说出州名或大区名。",
                         "You are vague about the place, something like my area, and name no state or region."))
        return g, ["place"], lines, style, kind


def main(name):
    maker = Maker(name)
    cards = []
    for lang, plan in PLAN[name].items():
        for kind, count in plan.items():
            for number in range(count):
                cards.append(maker.card(lang, kind, number))
    for i, card in enumerate(cards):
        card["id"] = f"{ {'dev': 'D', 'dev2': 'E', 'test': 'T', 'test2': 'U'}[name]}{i + 1:02d}"
    EVAL.mkdir(exist_ok=True)
    target = EVAL / f"{name}_cards.json"
    target.write_text("[\n" + ",\n".join(json.dumps({"id": c.pop("id"), **c}, ensure_ascii=False) for c in cards) + "\n]\n",
                      encoding="utf-8", newline="\n")
    print(target, len(cards))


if __name__ == "__main__":
    main(sys.argv[1])
