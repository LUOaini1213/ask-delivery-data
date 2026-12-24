# Product brief: ask delivery data in one sentence

> Users and rollout figures are assumptions; no user research was done. The data is a public sample of Brazilian e-commerce orders from 2016 to 2018.

**Who and why.** Regional managers, customer-service leads and operations assistants who cannot write SQL. They want one number they can quote within a minute. The failure to avoid is a wrong number that looks normal, not a missing answer.

**What it does.** A question in Chinese or English becomes a small table: metric, split, place, period. A dictionary reads the words and a language model reads the meaning. If they agree and nothing is missing, a program writes the SQL from an allow-list and returns the figure, a chart, the definition, the dates, the SQL and one sentence of explanation. If something is unclear or the two readings differ, it asks. If the data is not there, it says so. Text from the model never enters the SQL.

| Priority | Scope | Status |
|---|---|---|
| Must have | One figure; asking back; saying "we do not have it"; definition, dates and SQL with every answer; no personal data, no changes | Done |
| Should have | Rankings, monthly trends, two periods side by side; Chinese and English; one checked sentence; words it did not understand | Done |
| Later | Limits by person and state; remembering choices; weekly list of unknown words; currencies and time zones | Not done |
| Will not do | Forecasts, reasons, single buyers or sellers, edits | – |

| Acceptance | Target | First test, 60 unseen questions | After fixes, 40 new ones | 40 casually worded |
|---|---|---|---|---|
| Wrong but looks normal | at most 5% | 2 (3.3%) | 0 (0%) | 4 (10%) |
| Right | at least 75% | 45 (75%) | 35 (88%) | 27 (68%) |
| Unclear questions asked back correctly | at least 8 in 10 | 13 of 13 | 10 of 10 | 3 of 3 |
| Questions it must decline | all | 10 of 12 | 5 of 5 | 3 of 7 |
| Model-written sentences shown without a false claim | all | 21 shown, 4 wrong | 14 shown, 1 wrong | not tested |

Two things still fall short. With casual wording the system misses three targets (silent errors, share right, questions it must decline), so the first step is a shadow run by the data team only. Sentences written by the model are not reliable enough, so people see the ones written by the program.

**Rollout.** (1) Shadow run by the data team, 200 questions checked by hand. (2) Ten users in one region for two weeks. (3) One department. (4) Everyone. A step back is triggered by one wrong figure that would have changed a decision, or by a lower test score after a model or dictionary change.

**What to watch.** Main figure: questions answered each week that were not rephrased or disliked. Must not get worse: errors reported, and silent errors in a weekly sample of 30. For improvement: how often it asks, how often people give up, topics it does not have, words it did not understand, waiting time.
