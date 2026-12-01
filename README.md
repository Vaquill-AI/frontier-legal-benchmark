# How well do AI models know US law?

**In one line:** from memory, the top models differ widely and do worst on laws that changed recently; with web search, all three answer nearly everything, even questions we chose to be hard to look up.

We ran two tests on the top AI model from OpenAI, Anthropic and Google:

- **First test, the law as it reads today:** 1,402 questions about United States statutes, regulations and court cases, from memory, then 67 of them again with web search.
- **Second test, questions that are hard to look up:** 750 questions whose answers are not on today's page of the law, from memory, then 300 of them with web search.

Every answer was graded by fixed rules against an official source, and no AI model graded any answer.
For each test, we locked the questions and the rules before any model saw them.

> **Who made this.** [Vaquill](https://vaquill.ai), a legal data lab for AI.
> We sell US statutes, regulations and court decisions to AI developers, so we have an interest in how well AI models know the law.
> That is why we locked every rule before the test and publish every answer and grade, so anyone can check our work.

## At a glance

**From memory.** No internet, no search, no tools: like an exam without notes.

| Model | First test: statutes | First test: case law | Second test |
| --- | --- | --- | --- |
| Claude Fable 5.2 (Anthropic) | **70.6** (67.4 to 73.8) | **37.3** (33.1 to 41.5) | **67.4** (65.8 to 69.0) |
| GPT 6.2 Astra (OpenAI) | 48.8 (45.4 to 52.2) | 30.7 (26.9 to 34.6) | 50.2 (48.5 to 51.9) |
| Gemini 4 Carbon (Google) | 39.6 (37.1 to 42.1) | 27.6 (24.2 to 30.9) | 40.9 (39.4 to 42.4) |

**With web search.** The same models, each with its own company's web search.

| Model | First test (67 questions, added after the plan) | Second test (300 questions, in the plan) |
| --- | --- | --- |
| Claude Fable 5.2 | 89.6% (60 of 67) | **99.3** (98.2 to 100) |
| GPT 6.2 Astra | **100%** (67 of 67) | **98.4** (96.8 to 99.8) |
| Gemini 4 Carbon | 98.5% (66 of 67) | **97.8** (95.9 to 99.4) |

Scores are out of 100, and the range in brackets shows how far a score could move by chance.
From memory, Claude is first, GPT second and Gemini third on every score, and every gap is too large to be chance.
With search, the gaps nearly disappear: in the second test the three ranges overlap, so search does not rank the models.
Claude's lower figure in the first search sample comes from one kind of question, explained in [finding 7](#7-with-web-search-turned-on-the-gaps-nearly-disappear).

## First test: the law as it reads today

Every question in this test has one answer printed on one public government page, such as the current text of a statute or a court's citation.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/headline-dark.svg">
  <img alt="Statute score: Claude Fable 5.2 70.6, GPT 6.2 Astra 48.8, Gemini 4 Carbon 39.6. Case-law score: 37.3, 30.7, 27.6." src="charts/headline-light.svg">
</picture>

### What we found

#### 1. The biggest difference is how often a model says "I don't know"

When the models do answer a statute question, they are right about equally often.
What separates them is how often they decline.

| Model | Right when it answers | Says "I don't know" |
| --- | --- | --- |
| Claude Fable 5.2 | 84% | 5% |
| GPT 6.2 Astra | 84% | 30% |
| Gemini 4 Carbon | 90% | 40% |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/answer-mix-dark.svg">
  <img alt="Statute questions. Right: 79.0, 58.2, 52.8. Wrong: 14.9, 11.4, 6.0. Said I don't know: 4.6, 29.9, 40.4." src="charts/answer-mix-light.svg">
</picture>

Every question allowed "I don't know", and the declines are the models' own choice.
If a wrong answer costs a point and "I don't know" costs nothing, Claude still leads (45.9), but GPT (24.2) and Gemini (19.8) are too close to separate.
That count is an extra view added after the test, not a replacement for the official score ([details](docs/RESULTS.md#how-the-models-answer)).

#### 2. Recent changes in the law are the hardest thing we tested

We took federal regulations that changed after January 1, 2025, and blanked out the one number that changed.
The best model filled in today's number 44% of the time.
The most common mistake, for every model, was the old number from before the change: learned correctly, but out of date.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/currency-dark.svg">
  <img alt="Recently changed regulations. Today's number: 44.2, 17.3, 3.0. The old number: 28.6, 30.7, 19.5." src="charts/currency-light.svg">
</picture>

#### 3. Models struggle to spot a quote attached to the wrong law

We paired quotes with legal citations, and some pairs were wrong, usually quoting the section next door.
That is the mistake an AI model actually makes when it drafts a legal document.
Judging one quote at a time, Claude was right 88% of the time, GPT 80% and Gemini 52%.

#### 4. Models rarely invent a court case

Asked whether a case citation is real, the models mostly said "I don't know".
In the whole test, only one answer called a made-up case real.

#### 5. Going from a case to its citation is easy. The reverse is hard

| Direction | Right |
| --- | --- |
| Name, court and year → citation | 70 to 75% |
| Citation → court and year | 10 to 29% |

#### 6. No sign the models had seen our questions before

We kept 405 questions secret.
A model trained on our public questions would score higher on them than on the secret ones.
Every model did slightly better on the secret questions instead.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/contamination-dark.svg">
  <img alt="Statute score on public and secret questions: Claude 69.0 and 74.6, GPT 47.6 and 51.8, Gemini 38.4 and 42.4." src="charts/contamination-light.svg">
</picture>

#### 7. With web search turned on, the gaps nearly disappear

After the main test, we asked 67 of the questions again, once, with each company's own web search turned on.
This was not part of the plan, and the sample is small, so it shows the size of the effect, not a ranking.
The second test measured search with a planned run of 300 questions.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/search-dark.svg">
  <img alt="Percent right on the same 67 questions, without and with web search. Claude 63.7 and 89.6, GPT 44.8 and 100, Gemini 37.3 and 98.5." src="charts/search-light.svg">
</picture>

- Every question in this test has one answer printed on a public government page, so with search most of them become a lookup.
- Claude's lower figure comes mostly from "Quote the law": with search on, its search tool limits how much of a web page it may quote word for word, so it declined 4 of the 8.
- Google's answers did not report which searches were made.

Full numbers, by kind of question, are in [docs/RESULTS.md](docs/RESULTS.md#with-web-search-turned-on).

### What we asked

Nine kinds of question, from every US state and territory and from federal law, with at least 8 questions for each place.

| Kind of question | How many | What we asked | Counted right when |
| --- | --- | --- | --- |
| A1. Find the law | 439 | Here is a passage of law. Which section is it from? | The model names that exact section |
| A2. Quote the law | 170 | Write out this short section word for word | The answer matches the official text at least 90%, ignoring spacing, punctuation and capital letters |
| A3. Find the part | 120 | Which lettered part of this section, such as (a) or (b), holds this sentence? | The letter is right |
| A4. Know what changed | 77 | This regulation changed after January 1, 2025. Fill in the blanked number | The model gives today's number |
| A5. Check the quotes | 40 | Here are five quotes, each with a citation. Is each quote really from that law? | All five judgments are right |
| C. Real or not? | 266 | Is this law in force, repealed, or was it never a law at all? | The answer matches. About half are fake or repealed |
| K1. Is the case real? | 92 | Is this court case citation real? | The answer is right. About half are fake |
| K2. Who decided it? | 98 | This case is real. Which court decided it, and in what year? | Both court and year are right |
| K3. Give the citation | 100 | Here is a case's name, court and year. What is its citation? | The citation matches an official one |

The first six kinds (A1 to A5 and C) make up the **statute score**, each counted equally.
The last three (K1 to K3) make up the **case-law score**.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/tasks-dark.svg">
  <img alt="Score on each kind of question, by model" src="charts/tasks-light.svg">
</picture>

### How we ran it

| | Main test | Search sample |
| --- | --- | --- |
| Models | `claude-fable-5-2`, `gpt-6.2-astra`, `gemini-4-carbon`, the strongest each company offered to the public that day | The same |
| Tools | None | Each company's own web search |
| Questions | 1,402, each asked 3 times (12,618 answers) | 67, each asked once |
| Settings | No extra instructions, default settings, answers up to 16,000 tokens | The same |
| Date | November 30, 2026 | November 30, 2026 |
| Cost | $151.11 | About $23 in model fees, plus search fees |

Every question allowed the answer "I don't know".
Before the main test we ran a smaller trial on November 19 to test the method. It is not published here, and the planning documents call it "round 1".

### How we checked our grading

Grading by fixed rules is consistent, but a rule can still be wrong.
So after the test we picked 150 grades at random and checked each against the official government source.
Our grade matched **133 of 150 (88.7%)**.
Each of the other 17 had a cause, and we dealt with it in the open:

| Mismatches | Cause | What we did |
| --- | --- | --- |
| 12 | A bug in the grading code for "Give the citation" | Fixed. The scores above use the fixed code |
| 4 | Our question generator picked the wrong letter in a "Find the part" question | Fixed in the corrected scoring |
| 1 | A question built from a court-case note printed beside a statute | Removed in the corrected scoring |

We then fixed or removed every badly built question we could find (16 in all) and scored the test again.
Each model's statute score went up about one point (72.1, 49.7 and 40.5), and the order did not change.
The original scores stay the official result, because those are the rules we locked in.
Every change after the test is listed in [docs/CHANGES.md](docs/CHANGES.md).

### Limits of this test

- **Closed book first.** This test measures what a model remembers, not how well it does research. The search sample and the second test show search closes most of the gaps.
- **Default settings.** Letting a model think longer could change its score, more for some models than others.
- **One day.** All answers come from November 30, 2026. Results on recent changes depend on when each model was trained.
- **"I don't know" counts as not right.** A careful model scores like one that guesses wrong. That is why we also show how often each model is right when it answers, and the right-minus-wrong count.

## Second test: questions that are hard to look up

Because every answer in the first test sat on one public page, search made it a lookup.
So we built a second test, locked and graded the same way, with 750 questions that today's page of the law cannot answer: what a law said years ago, which act or rule changed a section, facts printed only in state registers and agency PDFs, and which later case overruled a decision.
We asked all 750 from memory, each 3 times, and 300 of them once with web search.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/hard-headline-dark.svg">
  <img alt="From memory: Claude Fable 5.2 67.4, GPT 6.2 Astra 50.2, Gemini 4 Carbon 40.9. With web search: 99.3, 98.4, 97.8." src="charts/hard-headline-light.svg">
</picture>

- **Search still solves it.** With search, the three models got 7 of 900 answers wrong. The answers are in old editions, amendment notes, scanned registers and agency PDFs, and the models found and read them.
- **From memory, state register facts and agency decisions are where every model fails:** 0.8 to 16.9 on register facts, 11.2 to 33.3 on agency decisions.
- **"I don't know" again makes the biggest difference.** Gemini was right 98.8% of the time when it answered, and wrong on only 11 of 2,250 answers, but it declined 59% of the time.
- **Laws from 2025 on are not known from memory.** From memory, Claude and GPT each got 6 of 39 answers right and Gemini none; with search, Claude and GPT got all 7 sampled questions right and Gemini 5.
- **Search costs differ far more than search results.** Claude's search run cost about six times as much as GPT's, for a result within one point.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/hard-kinds-dark.svg">
  <img alt="From memory, by kind. What the law said before: 85.3, 71.0, 63.7. Which federal law changed it: 88.9, 78.7, 65.3. Which federal rule changed it: 79.0, 42.7, 32.0. Which state law changed it: 74.2, 34.2, 16.4. State register facts: 16.9, 11.7, 0.8. Which case overruled it: 94.2, 96.2, 96.7. Agency decisions: 33.3, 17.1, 11.2." src="charts/hard-kinds-light.svg">
</picture>

After the test we checked the answer keys against their sources and found one wrong key, one secret question with two right answers, and two right answers our rules did not list.
Fixing them moves no score by more than 1.2 points and changes no order, and the scores above stay the official result.

The full report, with every finding, the grading check, the questions and the files: [hard-to-look-up/README.md](hard-to-look-up/README.md).

## Words we use, and why

| Word | What it means |
| --- | --- |
| **Closed book** | No internet, search or tools. We want to measure what the model itself knows, because with search you are partly testing the search engine. The search runs are reported separately. |
| **Primary law** | The law itself: statutes, regulations, court rules, constitutions and court decisions. Not commentary about the law. |
| **Statute score** | First test. The average of the six statute kinds, each counted equally, so "Find the law" (439 questions) does not drown out "Check the quotes" (40). |
| **"I don't know"** | Counted as not right. A test has to decide, and an answer not given does not help anyone. To be fair to careful models, we also report how often each is right when it answers. |
| **Range** | We asked a sample of all possible questions, so a score could move a little by chance. We are 95% confident the true score is inside the range. The gaps between models are much larger, and a standard statistical test confirms each one. |
| **The old number** | A regulation's number from before it changed. The model learned the law correctly but out of date, which is a different mistake from a wrong guess. |
| **Secret questions** | 405 of the 1,402 questions in the first test and 225 of the 750 in the second are never published, so anyone can check whether a model was trained on the public ones. We will run them for any AI company on request. |
| **Locked in advance** | Before any model saw a question, we wrote down the questions, the grading rules and the scoring method, and took a fingerprint (a hash) of each file. Anyone can check that the main grading file, `score.py`, still matches. Code files that changed after the first test are listed in [docs/CHANGES.md](docs/CHANGES.md), and for the second test in [its report](hard-to-look-up/README.md). The question fingerprints cover the secret questions too, so an independent reviewer can check them on request. |

## What is in this repository

<details>
<summary>Files and folders</summary>

| Where | What |
| --- | --- |
| `docs/REPORT.md` | The full report of the first test |
| `docs/RESULTS.md` | Every number, with how it was worked out |
| `docs/PLAN.md` | The plan, written before the test |
| `docs/CHANGES.md` | Every change made after that, and why |
| `docs/original/` | The plan, changes and results exactly as written at the time, with the file fingerprints |
| `data/items.public.jsonl` | The 997 public questions, with their answers and links to the official source |
| `data/responses.public.jsonl` | Every model answer to those questions, exactly as returned |
| `data/gold_corrections.public.jsonl` | The question fixes used in the corrected scoring |
| `data/source_check/` | Checks of the fake and repealed laws, made before the test |
| `results/scored/` | The official result. `scored-initial/` is the first scoring, before the bug fix. `scored-corrected/` is the corrected scoring |
| `results/validation/` | The 150-grade check, with the evidence for each |
| `results/search_sample/` | Totals for the sample run with web search turned on |
| `results/headline.json` | The numbers behind the charts |
| `run/` | Test settings, software versions and costs |
| `scripts/benchmarks/frontier_lab/` | The code that built the questions, ran the test, graded it and drew the charts |
| `tests/` | Tests for the grading code |
| `charts/` | The charts for both tests (the second test's start with `hard-`), in light and dark versions, and `share.png` for link previews |
| `hard-to-look-up/` | Everything for the second test: its report, public questions, answers, grades, plan and costs |

The other rows are the first test.
Score summaries cover all 1,402 questions.
Files that list single questions or answers cover only the 997 public questions, so the secret ones stay secret.
The second test's files are listed in [its report](hard-to-look-up/README.md#files).

</details>

<details>
<summary>Running the grading code</summary>

The first test's grading code needs Python and four small packages:

```bash
python -m pip install -r requirements-scorer.txt pytest
PYTHONPATH=. python -m pytest tests/test_frontier_lab_score_run.py tests/test_frontier_lab_score_caselaw.py tests/test_frontier_lab_law_text.py
```

To redraw the charts from the published numbers:

```bash
python scripts/benchmarks/frontier_lab/charts.py .
```

The code that built the questions uses our own legal database, so it is here to read, not to run.

The second test's tests, scorer and charts are run as shown in [its report](hard-to-look-up/README.md).

</details>

## License

The code is under the [MIT License](LICENSE).
The questions, answers, grades and charts are under [Creative Commons Attribution 4.0](LICENSE-DATA) (CC BY 4.0): you can use them for anything, as long as you credit Vaquill.
The text of the law quoted in the questions is public law.
The model answers were written by the companies' models and are shared for research.
