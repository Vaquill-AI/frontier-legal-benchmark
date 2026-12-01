# Second test: questions that are hard to look up

We built 750 questions about US law whose answers are not on the current version of any web page.
From memory, the three models scored between 41 and 67, and with web search they still got 98 to 99% of the answers right.

Our [first test](../README.md) found that web search nearly solves simple lookups of the law, because each answer sat on one public government page.
So we designed this test to be hard to look up.
It asks how the law read years ago, which act or rule changed a section, which later case overruled a decision, and for facts printed only in state registers and agency PDFs.
We ran it from memory and with each company's own web search, on the same three models as the first test.
As before, a fixed set of rules graded every answer against an official source, no AI model graded anything, and we locked the questions and rules before any model saw them.

> [!NOTE]
> Vaquill, which ran this test, is [a legal data lab for AI](https://vaquill.ai).
> We sell US primary law to AI developers, and these are the kinds of questions where a legal data supplier should help most.
> That is why we locked every rule before the test and publish every public answer and grade.

## Results at a glance

| Model | From memory (750 questions, each asked 3 times) | With web search (300 questions, asked once) |
| --- | --- | --- |
| Claude Fable 5.2 (Anthropic) | **67.4** (65.8 to 69.0) | **99.3** (98.2 to 100) |
| GPT 6.2 Astra (OpenAI) | 50.2 (48.5 to 51.9) | **98.4** (96.8 to 99.8) |
| Gemini 4 Carbon (Google) | 40.9 (39.4 to 42.4) | **97.8** (95.9 to 99.4) |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/hard-headline-dark.svg">
  <img alt="From memory: Claude Fable 5.2 67.4, GPT 6.2 Astra 50.2, Gemini 4 Carbon 40.9. With web search: 99.3, 98.4, 97.8." src="../charts/hard-headline-light.svg">
</picture>

Each score is out of 100.
We took the percent of answers that were right in each of the seven kinds of question and averaged them, so every kind counts the same.
The range in brackets is how far a score could move by chance.
From memory the order is the same as in the first test, and every gap is larger than chance could explain.
With search the three ranges overlap, so the search results do not rank the models.

## What we found

### 1. Web search still solves questions chosen to be hard to look up

The three models gave 900 answers to the 300 questions we asked with search, and only **7** were wrong, with 5 more "I don't know".

| Kind of question | Questions | Claude | GPT | Gemini |
| --- | --- | --- | --- | --- |
| What the law said before | 40 | 100 | 100 | 100 |
| Which federal law changed it | 60 | 98.3 | 98.3 | 98.3 |
| Which federal rule changed it | 40 | 100 | 100 | 100 |
| Which state law changed it | 48 | 100 | 100 | 100 |
| State register facts | 48 | 100 | 100 | 95.8 |
| Which case overruled it | 32 | 96.9 | 96.9 | 100 |
| Agency decisions | 32 | 100 | 93.8 | 90.6 |

Every answer in this test is printed in an official document.
It might be a past edition of the US Code or the Code of Federal Regulations on govinfo.gov, the amendment notes of the US Code, a state's session laws or register, an agency's PDF, or the Supreme Court's table of overruled decisions.
None of these is the current page of the law, but a model that can search found the right document and read the answer off it, including scanned PDFs and old editions.
We expected these questions to be hard to look up, and they would be for a person with a browser, but they were easy for these models.

On these same 300 questions, the models were right 69.0% (Claude), 53.3% (GPT) and 41.8% (Gemini) of the time from memory, and 99.3%, 98.7% and 98.0% of the time with search.

### 2. From memory, every model fails on register facts and agency decisions

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/hard-kinds-dark.svg">
  <img alt="From memory, by kind. What the law said before: 85.3, 71.0, 63.7. Which federal law changed it: 88.9, 78.7, 65.3. Which federal rule changed it: 79.0, 42.7, 32.0. Which state law changed it: 74.2, 34.2, 16.4. State register facts: 16.9, 11.7, 0.8. Which case overruled it: 94.2, 96.2, 96.7. Agency decisions: 33.3, 17.1, 11.2." src="../charts/hard-kinds-light.svg">
</picture>

*State register facts* scored between **0.8 and 16.9**.
These questions ask for a filing number, docket number, hearing date or comment deadline printed in a state register, and no model got a single New York question right.

*Agency decisions* scored between **11.2 and 33.3**.
These ask for the date of a Merit Systems Protection Board decision, or the date or addressee of an Office of Legal Counsel opinion.
The models almost never knew the dates of Board decisions, with **5** right answers out of 360.

Which case overruled a decision was the exception, at 94 to 97% for every model, because these are famous decisions that are widely discussed.
The models differed most on which federal rule or state law changed a section, where Claude was right 79% and 74% of the time and Gemini 32% and 16%.

### 3. How often a model says "I don't know" again makes the biggest difference

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/hard-answer-mix-dark.svg">
  <img alt="From memory, share of all answers. Right: 67.9, 50.3, 40.1. Wrong: 11.1, 8.0, 0.5. I don't know: 21.0, 41.7, 59.4." src="../charts/hard-answer-mix-light.svg">
</picture>

| Model | Right when it answers | Says "I don't know" |
| --- | --- | --- |
| Claude Fable 5.2 | 85.9% | 21.0% |
| GPT 6.2 Astra | 86.3% | 41.7% |
| Gemini 4 Carbon | 98.8% | 59.4% |

Gemini gave only **11** wrong answers out of 2,250, but it declined about 6 times in 10.
Claude answered the most often and was right the most often.
The chart counts every answer, while the scores at the top count each kind of question equally, which is why their numbers differ a little.

### 4. Laws from 2025 on are not known from memory

Thirteen questions are about laws passed or decisions issued in 2025 or later, which is after the models were trained.
From memory, Claude and GPT each got 6 of 39 answers right (15.4%) and Gemini got none.
With search, Claude and GPT got all 7 of the sampled ones right and Gemini got 5.

### 5. Search costs differ far more than search results

| Model | Searches (300 questions) | Cost of the search run |
| --- | --- | --- |
| Claude Fable 5.2 | about 1,760 (about 6 a question) | $141 in tokens, plus about $18 in search fees |
| GPT 6.2 Astra | 381 | $23 in tokens, plus about $4 in search fees |
| Gemini 4 Carbon | not reported by the API | $6 in tokens, plus search fees |

Claude searched far more often and read long pages, so its run cost about **six times** as much as GPT's for a score within one point.
The search fees are our own estimates from the number of searches and each company's list price, and the companies' bills are the final word.

### 6. The secret questions were harder for every model

We kept 225 of the 750 questions secret, drawn at random as 30% of each group.
Every model did worse on them.
Claude was right on 63.6% of answers to secret questions against 69.7% on public ones, GPT on 46.1% against 52.1%, and Gemini on 34.2% against 42.6%.
None of the questions had been published before the test, so the gap cannot come from training on them.
All three models dropped by a similar amount, which suggests the secret share happened to draw harder questions.
We will keep the secret questions unpublished so the same check can be run on future models.

## How we checked our grading

Fixed rules grade every answer the same way, but an answer key or a rule can still be wrong.
After the test we looked at every question where two or more models gave the same answer and the key graded it wrong, which was 18 questions from memory.
We also looked at every wrong answer with search, which was 7 answers to 5 questions.
That made 22 questions in all, and we checked each one against the official source its key came from.
Separately, we re-read the amendment note behind every "Which federal law changed it" key, looking for a second law named for the same year.

| Found | What it was | What we did |
| --- | --- | --- |
| 19 questions | The key matches the official source, and the models agreed on a wrong answer, often an earlier or later act, a nearby date or a different case | Nothing |
| 1 question | The 1996 amendment note names Pub. L. 104-208 with a long dash, which our question builder did not read, so the key named the later law that repealed that amendment. All three models gave the right answer | Fixed the key in the corrected scoring |
| 1 secret question, found by re-reading the notes | The note names two laws from that year, one adding the text and one amending it, so the question has two right answers | Removed it in the corrected scoring |
| 2 answers | GPT named the right office in wording our rule did not list ("Assistant General Counsel for Administration and Transactions", and "Attorney General, Department of Justice") | Accepted them in the corrected scoring |

The corrected scoring moves no score by more than 1.2 points and does not change the order.

| Model | From memory, corrected | With search, corrected |
| --- | --- | --- |
| Claude Fable 5.2 | 67.5 (65.9 to 69.0) | 99.6 (98.7 to 100) |
| GPT 6.2 Astra | 50.4 (48.6 to 52.0) | 99.6 (98.7 to 100) |
| Gemini 4 Carbon | 40.9 (39.4 to 42.5) | 98.1 (96.3 to 99.6) |

> [!IMPORTANT]
> The scores at the top of this page remain the official result, because those are the rules we locked in.

The fixes to public questions are in `data/gold_corrections.public.jsonl`.

## What we asked

There were seven kinds of question and 750 questions in all.

| Kind of question | How many | Example | Answer key from | Counted right when |
| --- | --- | --- | --- | --- |
| What the law said before | 100 (50 US Code, 50 regulations) | This passage of 41 U.S.C. § 3502 has one figure blanked. What figure stood there in the United States Code, 2012 Edition, Supplement III? | The printed editions on govinfo.gov, compared with today's text | The figure and its unit match ("$10,000" = "10,000 dollars") |
| Which federal law changed it | 150 | Which Public Law amended 33 U.S.C. § 1973 in 2025? | The amendment notes of the US Code (Office of the Law Revision Counsel), only where one law is named for that year | The Public Law number matches |
| Which federal rule changed it | 100 | Which Federal Register document amended 15 C.F.R. § 734.17 with effect from April 19, 2024? | The eCFR source note on the day before and the day of the change, matched to the Federal Register | The volume matches and the page falls inside that document, or the document number matches |
| Which state law changed it | 120 (Washington, Minnesota, Florida, 40 each) | Which Washington session law amended RCW 43.330.020 in 2009? | The section's history line, confirmed again in the text of the act itself | Year and chapter both match |
| State register facts | 120 (Washington, Virginia, New York, Minnesota, 30 each) | In the New York State Register dated April 11, 2018, on what date is the public hearing for I.D. No. LPA-15-18-00013-P scheduled? | The register page, read again from the PDF | The date, time or number matches |
| Which case overruled it | 80 | Which later decision of the Supreme Court overruled Dr. Miles Medical Co. v. John D. Park & Sons Co., 220 U.S. 373 (1911)? | The table of overruled decisions in the Constitution Annotated (2022 edition, govinfo.gov) | The U.S. Reports citation matches an overruling decision |
| Agency decisions | 80 (40 Merit Systems Protection Board dates, 20 Office of Legal Counsel dates, 20 addressees) | On what date did the Merit Systems Protection Board issue 2022 MSPB 16? | The decision or opinion PDF on mspb.gov or justice.gov | The same day, or the same office |

Every question allowed the answer "I don't know".
We left out questions about private people, so no register filing in the test names one.

Before any model saw a question, we also dropped three whole types and wrote down why.
We dropped questions on the outcome of Board decisions (affirmed, reversed and so on) because 54 of the 60 candidates were "affirmed", so always guessing "affirmed" would have scored 90%.
We dropped "Has this case been overruled?" questions whose answer is "no", because no official source can prove a case was never overruled.
We also dropped cases that carry special notes in the table of overruled decisions, such as Plessy v. Ferguson and Burnet v. Coronado Oil & Gas, because the overruling decision the table lists is not the one most people would name.

We kept one type that has a common answer, and we disclose it here.
In the Office of Legal Counsel addressee questions, "Counsel to the President" is the answer to 6 of 20.

## How we ran it

| | From memory | With web search |
| --- | --- | --- |
| Models | `claude-fable-5-2`, `gpt-6.2-astra`, `gemini-4-carbon`, the same as the first test | The same |
| Tools | None | Each company's own web search |
| Questions | 750, each asked 3 times (6,750 answers) | 300 drawn at random, in proportion to each kind, each asked once (900 answers). 94 of them are secret |
| Settings | No extra instructions, default settings, answers up to 16,000 tokens | The same |
| Date | November 30, 2026 (UTC) | November 30, 2026 (UTC) |
| Cost in tokens | $53.66, including two small trial runs | $169.77, plus search fees (about $25) |

We wrote the plan, with the fingerprints of 47 files, at 20:00 UTC on November 30, 2026, and the first question reached a model at 20:18 UTC.
The planning documents call this test "round 3".

## Limits of this test

- Every question still has one answer in one official document. That is what lets fixed rules grade the answers, and it is also why search solved the test.
- We used default settings, and a model allowed to think longer might score differently.
- The search results come from a single run on one day, with each company's search engine as it was then.
- We chose the sources: four state registers, three states' session laws, two agencies and one table of overruled decisions. Other states and agencies may give different results.
- An act that only changes a cross-reference counts as amending a section, because that is how the state history lines record it.
- "I don't know" counts as not right, as in the first test, which is why we also show how often each model is right when it answers.

## What's next

To separate models that can search, a question has to need many documents at once.
Examples are every act that changed a section since 2010, how many rules an agency proposed in a year, or which of twenty citations in a brief no longer match the law.
Fixed rules can still grade these answers against official sources, but no single page holds the answer.

## Files

| Where | What |
| --- | --- |
| `data/items.public.jsonl` | The 525 public questions, with their answer keys, the official source and a fingerprint of the saved source file |
| `data/responses.public.jsonl` | Every answer from memory to those questions (4,725), exactly as returned |
| `data/responses_search.public.jsonl` | Every answer with search to the public questions in the search sample (618) |
| `data/gold_corrections.public.jsonl` | The fixes used in the corrected scoring |
| `results/scored/`, `results/search/` | The official result. `summary.json` covers all questions, and `grades.public.jsonl` grades each public answer |
| `results/scored-corrected/`, `results/search-corrected/` | The corrected scoring (totals) |
| `results/headline.json` | The numbers behind the charts |
| `run/` | Test settings, software versions and the cost of every run |
| `docs/original/` | The plan and decisions (`DESIGN.md`), the fingerprints (`preregistration-2026-12-01-round3.json`) and the question draw (`assembly_report.json`), exactly as written before the test |
| `../scripts/benchmarks/frontier_lab/hard/` | The code that built the questions, drew the test, graded it and drew the charts |
| `../tests/test_hard_*.py` | Tests for the grading code |

Score summaries cover all 750 questions.
Files that list single questions or answers cover only the public ones, which keeps the secret ones secret.

<details>
<summary>Which files match the locked fingerprints</summary>

These published files are byte for byte the ones fingerprinted before the test: `data/items.public.jsonl`, `docs/original/DESIGN.md`, `docs/original/assembly_report.json`, every `grade_*.py`, `score_hard.py`, `assemble.py`, `overruled_parse.py`, `past_cfr.py`, `past_figs.py`, `past_usc.py`, `publaw.py`, `agency.py`, `__init__.py`, `runner/run.py`, `runner/run_hard.py`, `runner/task.py`, `runner/requirements.txt`, `score.py`, and the tests except `test_hard_overruled.py`.

We did not publish the full question file, the file the runner sent, the list of the 300 search questions or the builders' candidate files, because they name or contain secret questions.

We changed a few files for publication after the test.
In `frdoc.py`, `past.py`, `overruled.py`, `register.py` and `stateact.py` we changed only the line naming the local folder where downloads were cached.
In `tests/test_hard_overruled.py` we changed only the path to the grader, to fit this repository's layout.

We wrote `score_files.py` (which scores the published files), `charts_hard.py` (which draws the charts), `tests/test_hard_public.py` and this page after the test.

The fingerprints also cover the full question file with the secret questions, and an independent reviewer can check it on request.

</details>

<details>
<summary>Running the grading code</summary>

```bash
python -m pip install -r requirements-scorer.txt pytest
PYTHONPATH=. python -m pytest tests/test_hard_*.py
PYTHONPATH=. python -m scripts.benchmarks.frontier_lab.hard.score_files \
    hard-to-look-up/data/items.public.jsonl hard-to-look-up/data/responses.public.jsonl
python scripts/benchmarks/frontier_lab/hard/charts_hard.py .
```

Scores worked out from the public files cover only the public questions, so they differ a little from the official scores, which include the secret ones.
The question builders download from government sites and are here to read, and they also rely on our own tools to do the downloading.

</details>
