"""把调研写成一张表 research/cells.json。每一格：说了什么、出处网址、查看日期、在原文里能找到的几个关键词。

关键词只取几个字，用来让程序回头核对原文还在不在，不是摘抄。
found 为 false 的格子，表示翻过列出的页面，没有查到官方说明。
"""
import json
from pathlib import Path

DAY = "2026-12-24"
ALI = "https://help.aliyun.com/zh/quick-bi/"
FAN = "https://help.fanruan.com/finebi/"
TAB = "https://help.tableau.com/current/online/en-us/"
MS = "https://learn.microsoft.com/en-us/"

PRODUCTS = [
    {"id": "quickbi", "name": "Quick BI 智能小Q", "en": "Quick BI (Smart Q)",
     "now": "阿里云的 Quick BI 里，提问的功能叫「小Q问数」。",
     "sources": [[ALI + "user-guide/chat-bi-overview", ["小Q问数"]]]},
    {"id": "finechatbi", "name": "帆软 FineChatBI", "en": "FineChatBI",
     "now": "帆软的 FineChatBI，建在 FineBI 上。",
     "sources": [[FAN + "doc-view-2572.html", ["FineChatBI基于BI底座", "指标中心"]]]},
    {"id": "tableau", "name": "Tableau Agent", "en": "Tableau Agent",
     "now": "2023 年发布时叫 Tableau GPT，后来有了 Einstein Copilot for Tableau，现在叫 Tableau Agent。直接问指标的那一个叫 Tableau Agent in Pulse，原名 Enhanced Q&A（Discover）。没查到官方写明 Tableau GPT 直接改成了哪一个。",
     "sources": [["https://www.salesforce.com/news/stories/tableau-einstein-gpt-user-insights/", ["Tableau GPT"]],
                 ["https://www.salesforce.com/news/stories/tableau-ai-dreamforce-24/", ["Tableau Agent", "formerly Einstein Copilot for Tableau"]],
                 [TAB + "pulse_ask_discover_qa.htm", ["has been renamed to Tableau Agent in Pulse"]]]},
    {"id": "powerbi", "name": "Power BI Copilot", "en": "Power BI Copilot",
     "now": "正在换代：独立的 Copilot 页面 2027 年 1 月 15 日停用，由预览中的 Microsoft Copilot in Power BI and Fabric 接替；报表侧边栏里的 Copilot 不受影响。",
     "sources": [[MS + "fabric/iq/connectors/copilot-power-bi-fabric", ["Standalone Power BI Copilot and App Copilot retire", "January 15, 2027", "report pane isn't retiring"]]]},
]

TOPICS = [
    ["query", "写 SQL 还是选指标", "Writes SQL or picks metrics"],
    ["define", "口径在哪配", "Where definitions live"],
    ["clarify", "会不会追问", "Asks back when unclear"],
    ["show", "能不能看到 SQL", "Shows the query"],
    ["access", "权限怎么管", "Access control"],
    ["tune", "怎么调准、怎么评测", "Tuning and testing"],
    ["price", "怎么收费", "Pricing"],
    ["language", "多语言提问", "Questions in several languages"],
    ["currency", "多币种", "Several currencies"],
    ["timezone", "多时区", "Several time zones"],
    ["residency", "数据放在哪、能不能出境", "Where data goes"],
]

CELLS = {
    "quickbi": {
        "query": ["生成 SQL 去查。文档写明问数过程会自动完成推理分析、SQL 生成和取数。", [[ALI + "user-guide/quick-bi-open-skill-manual", ["推理分析、SQL生成、OLAP取数"]]]],
        "define": ["管理员在「问数知识管理」里写业务定义、数据解释和同义词；还能开「强制改写」，把命中的词换成解释原文。",
                   [[ALI + "user-guide/knowledge-base-configuration", ["业务定义", "数据解释", "同义词", "强制改写"]]]],
        "clarify": ["会，要管理员打开「反问澄清」。缺时间、缺指标，或者对上好几个指标时反问；用户也可以跳过，直接要答案。",
                    [[ALI + "user-guide/global-configuration", ["是否开启反问澄清", "缺失时间要素、指标要素"]], [ALI + "user-guide/user-guide-for-smart-q-a", ["跳过，直接回答"]]]],
        "show": ["能。业务逻辑 SQL 和实际执行的 SQL 都能看。", [[ALI + "user-guide/user-guide-for-smart-q-a", ["支持查看业务逻辑SQL和执行SQL"]]]],
        "access": ["分两层：谁能用这个功能；每个人能问哪些数据集、分析主题和仪表板，可以设截止日期。数据集另有行级、列级权限，没查到官方写明问数时是否同样生效。",
                   [[ALI + "user-guide/permission-configuration", ["按数据集", "按分析主题", "设置截止日期"]], [ALI + "user-guide/advanced-configuration-overview", ["行级权限", "列级权限"]]]],
        "tune": ["调：改问法、改数据集、补知识库。「问数运营」能看近 90 天的提问、取数过程和赞踩，挑出来跟踪。评测：没查到内置的测试集。",
                 [[ALI + "getting-started/smartq-novice-guide", ["可对提问、数据集、知识库等调优"]], [ALI + "user-guide/ask-the-number-of-operations", ["近90天", "赞踩", "追踪列表"]]]],
        "price": ["先买 Quick BI：高级版年费 1,000 元起，专业版 120,000 元起；小Q问数另买，200 元一个账号（页面没写按年还是按月）。另有一个带智能分析的 AIPro 版，标价每席位每月 400 元。",
                  [[ALI + "product-overview/billing-methods-of-quick-bi", ["年费1000元起", "年费120000元起", "均为200元/个", "400元/席位/月"]]]],
        "language": ["界面能切中文和英文。没查到支持用哪些语言提问。", [["https://help.aliyun.com/zh/document_detail/698951.html", ["目前支持中英文切换"]]]],
        "currency": None, "timezone": None,
        "residency": ["国际站上，这个功能目前只在中国香港、马来西亚（吉隆坡）和新加坡三个地域开放。",
                      [["https://www.alibabacloud.com/help/en/quick-bi/user-guide/user-guide-for-smart-q-a", ["China (Hong Kong)", "Malaysia (Kuala Lumpur)", "Singapore"]]]],
    },
    "finechatbi": {
        "query": ["先变成一种看得懂、能改的分析指令，再去查数（官方叫 Text2DSL）。同一网站另有文章写的是 Text2SQL，说法不完全一致。",
                  [["https://www.finebi.com/blog/tag/finechabi", ["Text2DSL", "可理解、可干预的分析指令"]], ["https://www.finebi.com/uncategorized/syznwd", ["利用Text2SQL技术"]]]],
        "define": ["管理员在指标中心建指标，再配「业务用语」（同义词）和「业务规则」，例如没说日期就默认查今年。",
                   [[FAN + "doc-view-2572.html", ["指标中心"]], [FAN + "doc-view-2713.html", ["业务用语", "业务规则", "那么默认查询今年的数据"]]]],
        "clarify": ["会。对上多个主题或字段时弹出来让用户选，还能记住这次的选择。", [[FAN + "doc-view-2580.html", ["弹出主题中的字段给用户确认", "确认并记住我的选择"]]]],
        "show": ["能看到「解析思路」：用了哪张表、什么筛选、怎么汇总。没查到能直接看 SQL。", [[FAN + "doc-view-2580.html", ["解析思路，包含数据表、过滤条件、汇总方式"]]]],
        "access": ["先开「智能问答」的使用权限，再限定能问的范围：管理员预加载的数据，或者自己有编辑权限的分析主题。",
                   [[FAN + "doc-view-2590.html", ["有权限的预加载数据", "编辑权限的分析主题"]]]],
        "tune": ["调：「管理员监管」列出每个问题的歧义词、丢失词（一个字段也没对上的词）和用户反馈，照着去补业务用语。评测：没查到内置的测试集。",
                 [["https://help.fanruan.com/finebi6.X/doc-view-2659.html", ["歧义词", "丢失词", "用户反馈", "系统匹配上0个字段"]]]],
        "price": ["没有公开价，按功能模块、定制和部署报价，要联系销售。大模型的费用另算：用云上的按用量付，自己部署要准备显卡。",
                  [[FAN + "doc-view-922.html", ["具体费用需根据实际情况评估"]], [FAN + "doc-view-2670.html", ["token费用", "显卡要求"]]]],
        "language": ["界面能切换语言（V3.31.0 起）。没查到支持用哪些语言提问。", [[FAN + "doc-view-2683.html", ["FineChatBI支持切换语言", "V3.31.0"]]]],
        "currency": None, "timezone": None,
        "residency": ["装在自己的服务器上，大模型可以接本地的，也可以接云上的。没查到接云上大模型时会送出去哪些内容。",
                      [[FAN + "doc-view-2584.html", ["需准备两台服务器"]], [FAN + "doc-view-2670.html", ["云上大模型（推荐）或本地大模型"]]]],
    },
    "tableau": {
        "query": ["选指标。只回答 Pulse 里已经建好的指标，指标没用到的列答不了。", [[TAB + "pulse_ask_discover_qa.htm", ["It's scoped to metrics in Tableau Pulse", "can't answer questions about columns that aren't used in the metrics"]]]],
        "define": ["先建指标定义：度量、怎么汇总、用哪个日期字段、能按哪些维度筛。", [[TAB + "pulse_create_metrics.htm", ["metric definition", "Measure and aggregation", "Time dimension", "Adjustable metric filters"]]]],
        "clarify": ["没查到 Pulse 里会反问；它给推荐问题和后续问题。另一处官方写明：在做图时让它写计算公式，它还不会反问。",
                    [[TAB + "pulse_ask_discover_qa.htm", ["suggested initial and follow-up questions"]], [TAB + "web_author_einstein.htm", ["can't yet ask clarifying questions"]]]],
        "show": ["没查到能看 SQL。每条结论后面有链接，点开能看到依据的指标和图。", [[TAB + "pulse_ask_discover_qa.htm", ["Cross-check insight sources", "cite the metric source"]]]],
        "access": ["跟着数据源走：要有数据源的连接和查看权限；数据源上设的行级权限，在指标里照样生效。", [[TAB + "pulse_set_up.htm", ["Connect and View permission", "respects row-level security applied to the data source"]]]],
        "tune": ["调：少关注几个指标、问题问具体；用户可以点赞点踩。评测：没查到内置的测试集。",
                 [[TAB + "pulse_ask_discover_qa.htm", ["Limit the number of metrics"]], [TAB + "pulse_set_up.htm", ["thumbs-up or thumbs-down"]]]],
        "price": ["要买 Tableau+ 版（可以试用）。AI 用量不再按点数计费。价目页拒绝程序访问，没核到金额。",
                  [[TAB + "pulse_ask_discover_qa.htm", ["is a Tableau+ feature"]], ["https://help.tableau.com/current/tableau/en-us/tableau_gai_usage.htm", ["this usage is unmetered"]]]],
        "language": ["有。能认出提问用的语言，用同一种语言回答；官方也提醒中文等语言的结果可能不稳定。", [[TAB + "pulse_ask_discover_qa.htm", ["supports multilingual questions and responses", "for certain languages such as Chinese"]]]],
        "currency": ["能给指标选显示哪国货币的符号和格式。没查到换算。", [[TAB + "pulse_intro.htm", ["set which nation's currency to use"]]]],
        "timezone": ["站点能设时区，影响提取数据里取「今天」「现在」的计算。没查到指标按哪个时区分天。", [[TAB + "tz_for_extracts.htm", ["default time zone for extract-based data sources", "NOW() or TODAY()"]]]],
        "residency": ["云上版本就近选大模型的服务节点，看所连 Salesforce 在哪个地区；那个地区没有这个模型或者容量不够时，会转到美国处理。个人信息可以先打码。",
                      [["https://help.tableau.com/current/tableau/en-us/tableau_gai_einstein_trust.htm", ["Geo-aware routing", "the requests are routed to the US region", "Data Masking"]]]],
    },
    "powerbi": {
        "query": ["两样都有：先用数据模型里现成的指标；没有现成的，就生成 DAX 查询（Power BI 自己的查询语言）临时算。",
                  [[MS + "power-bi/create-reports/copilot-ask-data-question", ["using existing measures and columns", "generate DAX queries for ad hoc calculations"]]]],
        "define": ["在数据模型上做一遍「Prep data for AI」：选给 AI 看哪些字段，写业务说明，把常见问题绑到固定答案。",
                   [[MS + "power-bi/create-reports/copilot-prepare-data-ai", ["AI data schemas", "verified answers", "AI instructions"]]]],
        "clarify": ["会，但问的是另一件事：独立的 Copilot 拿不准该用哪份报表或数据模型时，会先问几个简单的问题。没查到它会追问口径或时间。",
                    [[MS + "power-bi/explore-reports/copilot-chat-with-data-standalone", ["identify the right report or semantic model", "asks simple clarifying questions"]]]],
        "show": ["能。在网页端看报表时提问，看得到生成的 DAX 查询、查询结果和每一步推理。",
                 [[MS + "power-bi/create-reports/copilot-ask-data-question", ["the generated DAX query, and the query results", "only when viewing reports in the Power BI service"]]]],
        "access": ["用登录的人本来的权限；数据模型上的行级、对象级权限继续有效。",
                   [[MS + "fabric/iq/connectors/copilot-power-bi-fabric", ["existing permissions of the signed-in user", "Row-level security (RLS) and object-level security (OLS)"]]]],
        "tune": ["官方写了评测做法：列一批有代表性的业务问题，先定好每题该用的指标、分组、日期、筛选和结果，再和回答对。",
                 [[MS + "power-bi/create-reports/copilot-ask-data-question", ["representative set of business questions", "Define the expected measure, grouping, date context, filters, and result"]]]],
        "price": ["现在的 Copilot 要有付费的 Fabric 容量（F2 起）或 Power BI Premium（P1 起），只有 Pro 账号不够；按用量扣容量。接替它的新版不要求 Fabric 容量。",
                  [[MS + "power-bi/create-reports/copilot-introduction", ["Paid Fabric capacity (F2 or higher) or Power BI Premium (P1 or higher)", "license alone isn't sufficient"]],
                   [MS + "fabric/fundamentals/copilot-fabric-consumption", ["metered by the number of tokens"]],
                   [MS + "fabric/iq/connectors/copilot-power-bi-fabric", ["doesn't require a Premium workspace"]]]],
        "language": ["官方写明，目前不正式支持英文以外的提问。", [[MS + "power-bi/create-reports/copilot-introduction", ["multilingual use isn't officially supported"]]]],
        "currency": ["Power BI 有做法：用汇率表加会变的数字格式，按国家换算和显示。没查到用 Copilot 提问时怎么指定币种。",
                     [[MS + "power-bi/create-reports/desktop-dynamic-format-strings", ["currency conversion", "exchange rate"]]]],
        "timezone": ["发布以后，「最近 7 天」这类相对日期一律按世界标准时间算；日期列不带时区。没查到 Copilot 另有规定。",
                     [[MS + "power-bi/visuals/desktop-slicer-filter-date-range", ["always based on the time in UTC", "don't include time zone info"]]]],
        "residency": ["默认在容量所在的地区处理。账号或容量在美国和欧盟以外时，Copilot 默认关闭，要管理员同意跨地区处理才能用。",
                      [[MS + "power-bi/create-reports/copilot-introduction", ["outside the United States or EU data boundary", "disabled by default"]],
                       [MS + "fabric/fundamentals/copilot-privacy-security", ["stays within your capacity's geographic region"]]]],
    },
}

# 没查到的格子：翻过哪些官方页面
LOOKED = {
    ("quickbi", "currency"): [ALI + "user-guide/prepare-data", ALI + "user-guide/knowledge-base-configuration", ALI + "user-guide/user-guide-for-smart-q-a"],
    ("quickbi", "timezone"): [ALI + "user-guide/global-configuration", ALI + "user-guide/user-guide-for-smart-q-a", ALI + "user-guide/configure-a-clock-widget"],
    ("finechatbi", "currency"): [FAN + "doc-view-2580.html", FAN + "doc-view-2713.html", FAN + "doc-view-2594.html"],
    ("finechatbi", "timezone"): [FAN + "doc-view-2580.html", FAN + "doc-view-2713.html", FAN + "doc-view-2594.html"],
}


def main():
    cells = []
    for p in PRODUCTS:
        for topic, _, _ in TOPICS:
            entry = CELLS[p["id"]][topic]
            if entry is None:
                cells.append({"product": p["id"], "topic": topic, "found": False, "text": "没查到", "checked_on": DAY,
                              "sources": [{"url": u, "words": []} for u in LOOKED[(p["id"], topic)]]})
            else:
                cells.append({"product": p["id"], "topic": topic, "found": True, "text": entry[0], "checked_on": DAY,
                              "sources": [{"url": u, "words": w} for u, w in entry[1]]})
    names = [{**p, "checked_on": DAY, "sources": [{"url": u, "words": w} for u, w in p["sources"]]} for p in PRODUCTS]
    out = {"checked_on": DAY, "products": names, "topics": [{"id": a, "zh": b, "en": c} for a, b, c in TOPICS], "cells": cells}
    target = Path(__file__).resolve().parent / "cells.json"
    target.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(target, len(cells), "格，没查到", sum(not c["found"] for c in cells))


if __name__ == "__main__":
    main()
