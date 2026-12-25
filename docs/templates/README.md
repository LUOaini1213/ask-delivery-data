# 用一句话查物流数据

不会写 SQL（查数据库用的语句）的人，用一句中文或英文，就能查巴西一个电商平台 {{orders}} 个真实订单的物流数字；每个答案都写明这个数怎么算、是哪段时间，并附上 SQL。
{{test_total}} 道没见过的题，只看第一次成绩：答对 {{ours_right}} 道，**答错但看着正常的 {{ours_silent}} 道**；让同一个本机小模型直接写 SQL，是 {{sql_right}} 道和 {{sql_silent}} 道，后来允许它追问再答一遍，是 {{sa_right}} 道和 {{sa_silent}} 道。
最大的局限：这些题是另一个小模型照题卡写的，问法规整；换成 {{free_total}} 句大白话，看着正常的错有 {{free_ours_silent}} 道，没有达到自己定的线（5%）。数据是 2016 到 2018 年的公开样本，不是任何公司的内部数据。

**打开网页就能试**：[在线网页](https://luoaini1213.github.io/ask-delivery-data/)，或者下载后双击 `web/index.html`，不用联网，手机也能看。

![网页截图：问「2018 年上半年哪个州送得最慢」，给出一句解读、条形图、口径和提醒](docs/img/page_answer.png)

## 为什么做这个

用大模型查数，最怕的不是答不出来，而是给了一个错的数，看上去却很正常。试的时候真遇到过：问「退货率」，库里没有，它拿取消率顶上；问「5 月米纳斯吉拉斯州的订单」，没说哪一年，它自己挑了 2018 年。这个项目就围着一件事做：**宁可多问一句，也不给看不出来的错数。**

## 成绩

第一次考试，{{test_total}} 道题（中文 40 道，英文 20 道），每种做法只答一次：

{{score_table}}

- 「看着正常的错」：给了数，但不是问的人要的，既没有反问，也没有说做不到。没说清却不问、库里没有却硬答，都算。有的答案下面会写明哪几个字没读懂，评分时不看这个提醒，照样算错。「没说清时处理对」：问到了缺的那一样；个别题说「没有」也算对。
- 「大模型选指标」和「直接写 SQL」按设计不会追问，没说清的 {{vague_total}} 道一定拿不到分。**只看说得清楚的 {{clear_total}} 道**，看着正常的错是：本方案 {{ours_clear_silent}} 道，大模型选指标 {{pick_clear_silent}} 道，直接写 SQL {{sql_clear_silent}} 道。
- **给「直接写 SQL」也补上追问，差距小了一半左右。** 复核时补考：同样的题，允许它追问，说明里写清什么算没说清。第一次的 {{test_total}} 道答对 {{sa_right}} 道，看着正常的错 {{sa_silent}} 道；第二次的 {{s2_total}} 道是 {{sa2_right}} 道和 {{sa2_silent}} 道。这是看过成绩以后补的，不算第一次成绩。
- **代价是多问。** 同样这 {{clear_total}} 道，本方案直接答对 {{ours_clear_right}} 道，大模型选指标是 {{pick_clear_right}} 道，因为词典不认识的说法，本方案宁可停下来问。提问的人答一句以后，{{open_total}} 道该给数的题能对 {{ours_after}} 道。
- **照这次的教训改完，又用 {{s2_total}} 道新题考了一次**：本方案答对 {{s2_ours_right}} 道，看着正常的错 {{s2_ours_silent}} 道；大模型选指标是 {{s2_pick_right}} 道和 {{s2_pick_silent}} 道，直接写 SQL 是 {{s2_sql_right}} 道和 {{s2_sql_silent}} 道。
- **换成大白话，成绩会掉。** 复核的另一个 AI 助手不看题卡，写了 {{free_total}} 句平常说话的问题，标准答案先定好再答，同样只答一次：本方案答对 {{free_ours_right}} 道，看着正常的错 {{free_ours_silent}} 道；直接写 SQL、允许追问的是 {{free_sql_ask_right}} 道和 {{free_sql_ask_silent}} 道；只靠词典的是 {{free_words_right}} 道和 {{free_words_silent}} 道。题少，三种做法差得不多，分不出谁更好。
- **词典已经很强，大模型加的不多。** 只靠词典，第一次答对 {{words_right}} 道、看着正常的错 {{words_silent}} 道，第二次是 {{s2_words_right}} 道和 {{s2_words_silent}} 道。加上大模型以后只好一点点，题少，差两道说明不了太多。
- 前三种做法用同一个本机小模型 qwen3.5:4b，看到同样的指标定义和五个例子，都被告知哪些不能查；本方案另有两个「该追问」的例子。换更大的模型，直接写 SQL 很可能更准，差距会变小，这里没有测。跑的时候笔记本还在忙别的，耗时只能当个大概。
- 评分办法在出题以前就写好提交了，看到成绩以后没有改，见 [评分办法](docs/评分办法.md)。每道错题和原因，见 [成绩与教训](docs/成绩与教训.md)。

![四种做法的成绩](docs/img/page_scores.png)

## 怎么做到的

| 步骤 | 做法 | 代码 |
|---|---|---|
| 1. 建小数仓 | 原始文件变成一单一行的明细，再加总成「哪天下单 × 收货州 × 商品大类」。{{metric_count}} 个指标的口径写死在一处 | `sql/`、`config/metrics.json` |
| 2. 核对指标 | 另写一段代码，用 pandas 直接从原始文件重算，{{metric_checks}} 个数逐个比，对不上 {{metric_wrong}} 个（另有 {{metric_empty}} 格没有分母，两边都说算不出来） | `scripts/independent.py`、`scripts/check_metrics.py` |
| 3. 读问题 | 词典读字面，大模型读意思，各读一遍。指标对不上就问；词典没认出来的，大模型要能指出是原话里哪几个字。时间和地名只由程序读 | `src/askdata/rules.py`、`src/askdata/approaches.py` |
| 4. 没说清就问 | 缺时间、缺年份、指标说得笼统、地方含糊，或者两边读法不一致，都先追问，给选项 | 同上 |
| 5. 程序拼 SQL | 指标、分组、州名只能从名单里选；大模型写的字不进 SQL | `src/askdata/sqlgen.py` |
| 6. 一句解读 | 大模型写，程序核对数字、方向、地名和指标，对不上就换成程序写的。第一次考试放行的 {{sentence_passed}} 句逐句复读过，{{sentence_passed_wrong}} 句说了事实里没有的话；补了两项核对以后，第二次放行 {{s2_sentence_passed}} 句，{{s2_sentence_passed_wrong}} 句说错 | `src/askdata/approaches.py` |
| 7. 网页 | 同一份词典、同一套规矩，用 JavaScript 另写一遍，在浏览器里算 | `web/src/engine.js` |

口径（一个数怎么算）一变，数字就变。原始数据里的承诺时间是当天零点，直接比时刻，会把承诺当天送到的 {{clock_orders}} 单都算成迟到，准时率是 {{clock_on_time}}；只比日期，是 {{total_on_time}}。这里用后一种，并写在每个答案下面。

## 文档

- [产品文档](docs/产品文档.md)（[English](docs/product_brief_en.md)）：给谁用、优先级、流程、验收标准、上线步骤、看哪些数。用户是设想的，没有做过访谈。
- [竞品调研](docs/竞品调研.md)（[English](docs/competitor_summary_en.md)）：Quick BI 智能小Q、帆软 FineChatBI、Tableau、Power BI Copilot 各看七件事，另加一节给海外团队用要多想什么。只读官方文档，没有试用。
- [使用手册](docs/使用手册.md)：怎么问，哪些不能问，答案不对找谁。
- [指标口径](docs/指标口径.md)：{{metric_count}} 个指标各是怎么算的，来自哪张表，全部数据是多少。
- [设计说明](docs/设计说明.md)、[评分办法](docs/评分办法.md)、[成绩与教训](docs/成绩与教训.md)。

## 哪些是真的，哪些不是

| 类别 | 内容 |
|---|---|
| 真实公开数据 | 订单、运费、各个时间点、评价。来自 Olist，原始文件不进仓 |
| 自己定的 | 指标口径；73 个葡萄牙语类别归成 14 个大类；州和大区的中文名 |
| 模型写的 | 考题（gemma3:4b）和练习题（qwen2.5:3b、phi4-mini:3.8b）；{{free_total}} 句大白话（复核的 AI 助手）；标准答案该怎么答，由 AI 助手逐题读原文后定，数字由程序算 |
| 虚构 | `tests/fixture/` 里的 411 个小订单，只给测试用 |
| 设想的 | 产品文档里的用户、上线人数和门槛；指标的负责人都是占位 |

## 局限

- 两次考试一共 {{all_questions}} 道题，差一两道说明不了什么。题目由小模型照题卡写，题卡上有指标的定义，所以问法离定义比较近，对四种做法都有利；真人会有错别字、半句话和黑话。
- 标准答案该怎么定、解读有没有说错，都是做系统的 AI 助手读过以后判断的。另一个 AI 助手从原始文件重算了全部标准答案里的数，也另写程序重新打了分，都对得上；但没有人复核过，仍可能有偏向。和题卡不一样的、判成说错的，理由都写在 `eval/` 里，可以逐条查。
- 平常说话的问法是最弱的一块：{{free_total}} 句里有 {{free_ours_silent}} 句给了错数却看着正常，网页上的词典版是 {{free_words_silent}} 句。每一句错在哪，见 [成绩与教训](docs/成绩与教训.md)。
- 词典是一条一条写出来的，换一个行业要重写。网页里能随便问的是词典版，不是大模型版。
- 没有按人限定能看哪些州，没有多币种和多时区，不记得上一句问了什么。
- 数据只完整到 2018 年 8 月，只是平台订单的一部分。

## 怎么运行

需要 Python 3.11 和 Node（只有测试和截图用得到 Node）。

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt    # Linux 和 macOS 用 .venv/bin/python
.venv/Scripts/python -m pytest                             # {{tests}} 个测试，不联网，不用大模型
.venv/Scripts/python scripts/run_all.py                    # 下载数据，全部重算，打分，生成网页和文档
```

`run_all.py` 用存下来的大模型回答打分。要让大模型重新答一遍，先装 Ollama 和 `qwen3.5:4b`，再加 `--ask-model`。文档里的数字都由 `scripts/build_docs.py` 从 `results/` 填，出处在 `results/facts.json`。故意改坏 {{broken_total}} 处关键代码，测试抓到 {{broken_caught}} 处，见 `results/broken_on_purpose.json`。

## 数据和许可

- 数据：[olist/work-at-olist-data](https://github.com/olist/work-at-olist-data) 的一个固定提交，每个文件的 SHA-256 在 `data/raw_manifest.json`。那个仓附的是 MIT 许可（Copyright (c) 2019 @olist）；同一份数据在 [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) 上标的是 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)（署名、非商业、相同方式共享）。这里按更严的后者对待。
- `data/daily.csv.gz` 和网页里的数据由它加总而来，同样按 CC BY-NC-SA 4.0 提供，不作商业用途。
- 代码：MIT，见 `LICENSE`。作者 Wenjie Luo，在 AI 助手协助下完成，包括代码、测试、文档，以及读题定标准答案。

## English summary

Ask delivery data in one sentence, in Chinese or English. The data is a public sample of {{orders}} real orders from a Brazilian marketplace (Olist, 2016 to 2018). A dictionary reads the words and a local language model reads the meaning; if they agree and nothing is missing, a program writes the SQL from an allow-list. If something is unclear, it asks; if the data is not there, it says so. Every answer comes with its definition, dates and SQL, and the numbers in the one-sentence explanation are checked by code. On {{test_total}} questions written by another model that never saw the code, scored once under rules fixed in advance: {{ours_right}} right and {{ours_silent}} wrong but normal-looking, against {{sql_right}} and {{sql_silent}} when the same small model writes SQL directly ({{sa_right}} and {{sa_silent}} once it was allowed to ask back, a later addition), and {{words_right}} and {{words_silent}} for keyword rules alone. The price is more questions back to the user. After fixing what the test showed, a second set of {{s2_total}} new questions gave {{s2_ours_right}} right and {{s2_ours_silent}} silent errors. The page in `web/index.html` works offline and runs the keyword version; the model's answers are recorded. On {{free_total}} casually worded questions written later by a reviewer (another AI assistant) it did worse: {{free_ours_right}} right and {{free_ours_silent}} silent errors, above its own 5% limit. Limits: small test sets, expected answers never checked by a person, old public data. Built with AI assistance.
