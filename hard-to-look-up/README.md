# Second test: questions that are hard to look up

**In one line:** we built questions whose answers are not on today's version of any web page, and web search still answered 98 to 99% of them; from memory, the models scored 41 to 67.

Our [first test](../README.md) found that with web search, simple lookups of the law are nearly solved, because each answer sat on one public government page.
So we built a second test on purpose to be hard to look up: the law as it read years ago, which act or rule changed a section, facts printed only in state registers and agency PDFs, and which later case overruled a decision.
We ran it from memory and with each company's own web search, on the same three models as the first test.
As before, every answer was graded by fixed rules against an official source, no AI model graded any answer, and we locked the questions and rules before any model saw them.

> **Who made this.** [Vaquill](https://vaquill.ai), a legal data lab for AI.
> We sell US primary law to AI developers, and these are the questions where a legal data supplier should help most.
> That is why we locked every rule before the test and publish every public answer and grade.

## At a glance

| Model | From memory (750 questions, each asked 3 times) | With web search (300 questions, asked once) |
| --- | --- | --- |
| Claude Fable 5.2 (Anthropic) | **67.4** (65.8 to 69.0) | **99.3** (98.2 to 100) |
| GPT 6.2 Astra (OpenAI) | 50.2 (48.5 to 51.9) | **98.4** (96.8 to 99.8) |
| Gemini 4 Carbon (Google) | 40.9 (39.4 to 42.4) | **97.8** (95.9 to 99.4) |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/hard-headline-dark.svg">
  <img alt="From memory: Claude Fable 5.2 67.4, GPT 6.2 Astra 50.2, Gemini 4 Carbon 40.9. With web search: 99.3, 98.4, 97.8." src="../charts/hard-headline-light.svg">
</picture>

Scores are out of 100: the percent of answers that were right in each of the seven kinds of question, averaged with each kind counted equally.
The range in brackets shows how far a score could move by chance.
From memory, the order is the same as in the first test, and every gap is larger than chance.
With search, the three ranges overlap, so the search results do not rank the models.

## What we found

### 1. Web search still solves questions chosen to be hard to look up

On the 300 questions asked with search, the three models got 7 answers wrong and said "I don't know" 5 times, out of 900 answers.

| Kind of question | Questions | Claude | GPT | Gemini |
| --- | --- | --- | --- | --- |
| What the law said before | 40 | 100 | 100 | 100 |
| Which federal law changed it | 60 | 98.3 | 98.3 | 98.3 |
| Which federal rule changed it | 40 | 100 | 100 | 100 |
| Which state law changed it | 48 | 100 | 100 | 100 |
| State register facts | 48 | 100 | 100 | 95.8 |
| Which case overruled it | 32 | 96.9 | 96.9 | 100 |
| Agency decisions | 32 | 100 | 93.8 | 90.6 |

Each answer in this test is printed somewhere official: a past edition of the US Code or the Code of Federal Regulations on govinfo.gov, the amendment notes of the US Code, a state's own session laws and register, an agency's PDF, or the Supreme Court's table of overruled decisions.
None of them is on the current page of the law, but a model that can search finds the right document and reads the answer off it, including scanned PDFs and old editions.
Our idea of "hard to look up" was hard for a person with a browser, not for these models.

On the same 300 questions, the models were right 69.0% (Claude), 53.3% (GPT) and 41.8% (Gemini) of the time from memory, and 99.3%, 98.7% and 98.0% with search.

### 2. From memory, register facts and agency decisions are where every model fails

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/hard-kinds-dark.svg">
  <img alt="From memory, by kind. What the law said before: 85.3, 71.0, 63.7. Which federal law changed it: 88.9, 78.7, 65.3. Which federal rule changed it: 79.0, 42.7, 32.0. Which state law changed it: 74.2, 34.2, 16.4. State register facts: 16.9, 11.7, 0.8. Which case overruled it: 94.2, 96.2, 96.7. Agency decisions: 33.3, 17.1, 11.2." src="../charts/hard-kinds-light.svg">
</picture>

- **State register facts** (the filing number, docket number, hearing date or comment deadline printed in a state register): 0.8 to 16.9.
  No model got any New York question right.
- **Agency decisions** (the date of a Merit Systems Protection Board decision, the date and the addressee of an Office of Legal Counsel opinion): 11.2 to 33.3.
  The dates of Board decisions were almost never known: 5 right answers out of 360.
- **Which case overruled it** is the exception: 94 to 97% for every model.
  These are famous decisions that are discussed widely.
- The biggest gaps between models are on which federal rule or state law changed a section: Claude was right 79 and 74% of the time, Gemini 32 and 16%.

### 3. The biggest difference is again how often a model says "I don't know"

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/hard-answer-mix-dark.svg">
  <img alt="From memory, share of all answers. Right: 67.9, 50.3, 40.1. Wrong: 11.1, 8.0, 0.5. I don't know: 21.0, 41.7, 59.4." src="../charts/hard-answer-mix-light.svg">
</picture>

| Model | Right when it answers | Says "I don't know" |
| --- | --- | --- |
| Claude Fable 5.2 | 85.9% | 21.0% |
| GPT 6.2 Astra | 86.3% | 41.7% |
| Gemini 4 Carbon | 98.8% | 59.4% |

Gemini was wrong on only 11 of 2,250 answers, but declined 6 times in 10.
Claude answered the most and was right the most.
The shares in this chart count every answer, so they differ a little from the scores above, which count each kind of question equally.

### 4. Laws from 2025 on are not known from memory

13 questions are about laws passed or decisions issued in 2025 or later, after the models' training.
From memory, Claude and GPT each got 6 of 39 answers right (15.4%) and Gemini none.
With search, Claude and GPT got all 7 of the sampled ones right and Gemini 5.

### 5. Search costs differ far more than search results

| Model | Searches (300 questions) | Cost of the search run |
| --- | --- | --- |
| Claude Fable 5.2 | about 1,760 (about 6 a question) | $141 in tokens, plus about $18 in search fees |
| GPT 6.2 Astra | 381 | $23 in tokens, plus about $4 in search fees |
| Gemini 4 Carbon | not reported by the API | $6 in tokens, plus search fees |

Claude searched far more and read long pages, which made its run about six times as costly as GPT's for a result within one point.
Search fees are our estimates from the number of searches and each company's list price; the companies' bills are the final word.

### 6. The secret questions were harder for every model

We kept 225 of the 750 questions secret (30% of each group, drawn at random).
Every model did worse on them: Claude 63.6 against 69.7 on the public questions, GPT 46.1 against 52.1, Gemini 34.2 against 42.6 (percent of answers right).
No question had been published before the test, so this cannot come from training on our questions.
All three models drop by a similar amount, which points to the questions drawn into the secret share, not to the models.
The secret questions stay unpublished, so the same check can be repeated on future models.

## How we checked our grading

Fixed rules are consistent, but an answer key or a rule can still be wrong.
After the test, we looked at every question where two or more models agreed on the same answer that the key graded wrong (18 questions from memory), and at every wrong answer with search (7 answers to 5 questions), 22 questions in all.
We checked each against the official source the key came from.
We also re-read the amendment note behind every "Which federal law changed it" key, looking for a second law named for the same year.

| Found | What it was | What we did |
| --- | --- | --- |
| 19 questions | The key matches the official source. The models agree on a wrong answer, often an earlier or later act, a nearby date, or a different case | Nothing |
| 1 question | The 1996 amendment note names Pub. L. 104-208 with a long dash, which our question builder did not read, so the key named the later law that repealed that amendment. All three models gave the right answer | Key fixed in the corrected scoring |
| 1 secret question, found by re-reading the notes | The note names two laws from that year, one adding the text and one amending it, so the question has two right answers | Removed in the corrected scoring |
| 2 answers | GPT named the right office in a form our rule did not list ("Assistant General Counsel for Administration and Transactions", and "Attorney General, Department of Justice") | Accepted in the corrected scoring |

The corrected scoring moves no score by more than 1.2 points and changes no order:

| Model | From memory, corrected | With search, corrected |
| --- | --- | --- |
| Claude Fable 5.2 | 67.5 (65.9 to 69.0) | 99.6 (98.7 to 100) |
| GPT 6.2 Astra | 50.4 (48.6 to 52.0) | 99.6 (98.7 to 100) |
| Gemini 4 Carbon | 40.9 (39.4 to 42.5) | 98.1 (96.3 to 99.6) |

The scores at the top of this page stay the official result, because those are the rules we locked in.
The fixes to public questions are in `data/gold_corrections.public.jsonl`.

## What we asked

Seven kinds of question, 750 in all.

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
Questions about private people were left out: no register filing in the test names a private person.

Before any model saw a question, we also dropped three whole types, with the reasons written down:

- **Board decision outcomes** (affirmed, reversed and so on): 54 of 60 candidates were "affirmed", so always guessing "affirmed" would score 90%.
- **"Has this case been overruled?" with a "no" answer**: no official source can prove a case was never overruled.
- **Cases with special notes in the overruled-decisions table** (Plessy v. Ferguson and Burnet v. Coronado Oil & Gas), whose listed overruling decision is not the one most people would name.

One type has a common answer that we kept and disclose: for the Office of Legal Counsel addressee questions, "Counsel to the President" is the answer to 6 of 20.

## How we ran it

| | From memory | With web search |
| --- | --- | --- |
| Models | `claude-fable-5-2`, `gpt-6.2-astra`, `gemini-4-carbon`, the same as the first test | The same |
| Tools | None | Each company's own web search |
| Questions | 750, each asked 3 times (6,750 answers) | 300 drawn at random, in proportion to each kind, each asked once (900 answers). 94 of them are secret |
| Settings | No extra instructions, default settings, answers up to 16,000 tokens | The same |
| Date | November 30, 2026 (UTC) | November 30, 2026 (UTC) |
| Cost in tokens | $53.66, including two small trial runs | $169.77, plus search fees (about $25) |

The plan, with the fingerprints of 47 files, was written at 20:00 UTC on November 30, 2026, and the first question reached a model at 20:18 UTC.
The planning documents call this test "round 3".

## Limits of this test

- **One page versus many.** Every question still has one answer in one official document. That is what makes fixed-rule grading possible, and it is also why search solved it.
- **Default settings.** Letting a model think longer could change its score.
- **One day, one pass with search.** The search results are one run, with each company's search engine as it was that day.
- **Sources we chose.** Four state registers, three states' session laws, two agencies and one table of overruled decisions. Other states and agencies may differ.
- **An act that only changes a cross-reference counts as amending a section,** because that is how the state history lines record it.
- **"I don't know" counts as not right,** as in the first test, which is why we also show how often each model is right when it answers.

## What's next

To separate models that can search, a question has to need many documents at once: every act that changed a section since 2010, how many rules an agency proposed in a year, or which of twenty citations in a brief no longer match the law.
The answers can still be graded by fixed rules against official sources, but they cannot be read off one page.

## Files

| Where | What |
| --- | --- |
| `data/items.public.jsonl` | The 525 public questions, with their answer keys, the official source and a fingerprint of the saved source file |
| `data/responses.public.jsonl` | Every answer from memory to those questions (4,725), exactly as returned |
| `data/responses_search.public.jsonl` | Every answer with search to the public questions in the search sample (618) |
| `data/gold_corrections.public.jsonl` | The fixes used in the corrected scoring |
| `results/scored/`, `results/search/` | The official result: `summary.json` covers all questions, `grades.public.jsonl` grades each public answer |
| `results/scored-corrected/`, `results/search-corrected/` | The corrected scoring (totals) |
| `results/headline.json` | The numbers behind the charts |
| `run/` | Test settings, software versions and the cost of every run |
| `docs/original/` | The plan and decisions (`DESIGN.md`), the fingerprints (`preregistration-2026-12-01-round3.json`) and the question draw (`assembly_report.json`), exactly as written before the test |
| `../scripts/benchmarks/frontier_lab/hard/` | The code that built the questions, drew the test, graded it and drew the charts |
| `../tests/test_hard_*.py` | Tests for the grading code |

Score summaries cover all 750 questions.
Files that list single questions or answers cover only the public ones, so the secret ones stay secret.

<details>
<summary>Which files match the locked fingerprints</summary>

These published files are byte for byte the ones fingerprinted before the test: `data/items.public.jsonl`, `docs/original/DESIGN.md`, `docs/original/assembly_report.json`, every `grade_*.py`, `score_hard.py`, `assemble.py`, `overruled_parse.py`, `past_cfr.py`, `past_figs.py`, `past_usc.py`, `publaw.py`, `agency.py`, `__init__.py`, `runner/run.py`, `runner/run_hard.py`, `runner/task.py`, `runner/requirements.txt`, `score.py`, and the tests except `test_hard_overruled.py`.
Not published, because they name or contain secret questions: the full question file, the file the runner sent, the list of the 300 search questions, and the builders' candidate files.

Changed for publication, after the test:

- `frdoc.py`, `past.py`, `overruled.py`, `register.py` and `stateact.py`: only the line naming the local folder where downloads were cached.
- `tests/test_hard_overruled.py`: only the path to the grader, for this repository's layout.

Written after the test: `score_files.py` (scores the published files), `charts_hard.py` (the charts), `tests/test_hard_public.py`, and this page.

The fingerprints also cover the full question file with the secret questions, so an independent reviewer can check it on request.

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

The scores from the public files cover the public questions only, so they differ a little from the official scores, which include the secret ones.
The question builders download from government sites and are here to read; they also use our own tools for the download agent.

</details>
