# Four products that answer data questions in plain language

One-page summary of [竞品调研](竞品调研.md). Based on official documentation only, read on {{research_day}}; none of the products was tried hands-on. A script re-opened {{research_pages}} pages and checked {{research_keywords}} keywords; {{research_bad}} were missing. "Not found" means the official pages checked do not say; it does not mean the feature is missing.

| | Quick BI (Smart Q) | FineChatBI | Tableau Agent in Pulse | Power BI Copilot |
|---|---|---|---|---|
| Behind the answer | Generates SQL | Turns the question into a readable instruction ("Text2DSL"), then queries | Uses metrics defined in Pulse only | Uses measures in the model; writes a DAX query when none fits |
| Definitions live in | Business terms, explanations and synonyms kept by an admin | Metric centre, business terms and rules | Metric definitions | The semantic model, plus AI instructions and verified answers |
| Asks back when unclear | Yes, for a missing period or metric, if an admin turns it on | Yes, lets the user pick a topic or field | Not found | Only to find the right report or model, in the standalone Copilot |
| Shows the query | Yes, SQL | Shows tables, filters and aggregation; SQL not found | Links to the metrics used; SQL not found | Yes, DAX and each step |
| Access | By dataset, topic and dashboard, with an end date | By feature, preloaded data and own topics | Follows the data source, including row-level security | The signed-in user's own permissions, including row-level security |
| Testing | Usage log with likes and dislikes; test set not found | Log of ambiguous and unmatched words; test set not found | Likes and dislikes; test set not found | Official advice: prepare questions with expected results and compare |
| Price | From CNY 1,000 a year for the platform, plus CNY 200 per account for Q&A | No public price | Needs the Tableau+ edition | Needs paid Fabric capacity (F2 or higher) or Premium; its successor does not |

**Names change fast.** Tableau GPT was announced in 2023; the current feature is documented as Tableau Agent, and no official page was found that says which product Tableau GPT became. The standalone Power BI Copilot retires on 15 January 2027 and is replaced by Microsoft Copilot in Power BI and Fabric, now in preview.

**For teams abroad.** Only Tableau documents questions in several languages, and it warns that Chinese may be unstable; Microsoft states that languages other than English are not officially supported. No product documents how to name a currency in a question. Power BI computes relative dates in UTC. Tableau Cloud sends requests to the United States when the local region lacks the model or capacity; Power BI Copilot is off by default outside the US and EU. Quick BI offers this feature on its international site in Hong Kong, Kuala Lumpur and Singapore only. This is what the vendors say, not legal advice.

**Three things to take over.** Keep asking back on by default, let the user skip it, and remember the choice. Collect the words the system did not understand and hand them to the owner of the dictionary. Treat testing as part of the product: questions, expected answers and the scoring script live in this repository and can be re-run after every change.
