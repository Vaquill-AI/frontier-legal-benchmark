# How well do AI models know US law?

*Two locked tests of the top AI model from OpenAI, Anthropic and Google, graded by fixed rules against official sources.*

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/overview-dark.svg">
  <img alt="From memory, first test statute score and second test score: Claude Fable 5.2 70.6 and 67.4, GPT 6.2 Astra 48.8 and 50.2, Gemini 4 Carbon 39.6 and 40.9. With web search in the second test: 99.3, 98.4 and 97.8." src="charts/overview-light.svg">
</picture>

**Jump to** [Results](#results-at-a-glance) · [How the tests work](#how-the-tests-work) · [First test](#first-test-the-law-as-it-reads-today) · [Second test](#second-test-questions-that-are-hard-to-look-up) · [Terms](#terms-used-on-this-page) · [Files](#what-is-in-this-repository)

From memory, the three models are far apart, and all of them do worst on laws that changed recently.
With web search turned on, all three get almost every answer right, even on the questions we built to be hard to look up.

> [!NOTE]
> Vaquill, which ran these tests, is [a legal data lab for AI](https://vaquill.ai).
> We sell US statutes, regulations and court decisions to AI developers, so we have a stake in how well AI models know the law.
> That is the reason we locked every rule in advance and publish every answer and grade, so anyone can check our work.

## How the tests work

| | First test | Second test |
| --- | --- | --- |
| What it asks | The law as it reads today: statutes, regulations and court cases | What the current page of the law cannot answer, such as what a section said years ago or which act changed it |
| From memory | **1,402** questions, each asked 3 times | **750** questions, each asked 3 times |
| With web search | 67 questions, added after the plan | **300** questions, part of the plan |
| Kept secret | 405 questions | 225 questions |
| Full report | [Below](#first-test-the-law-as-it-reads-today) and in [docs/REPORT.md](docs/REPORT.md) | [hard-to-look-up/README.md](hard-to-look-up/README.md) |

Both tests followed the same steps, and no AI model graded any answer.

```mermaid
flowchart LR
    A["Build questions from<br/>official sources"] --> B["Lock questions and rules<br/>with file fingerprints"]
    B --> C["Ask each model<br/>from memory"]
    B --> D["Ask again with each<br/>company's web search"]
    C --> E["Grade by fixed rules<br/>against the official source"]
    D --> E
    E --> F["Score each kind of question<br/>and average them equally"]
    F --> G["Check the grades against sources<br/>and publish every answer"]
```

## Results at a glance

From memory means the model gets no internet, no search and no tools.
You can think of it as an exam without notes.

| Model | First test, statutes | First test, case law | Second test |
| --- | --- | --- | --- |
| Claude Fable 5.2 (Anthropic) | **70.6** <sub>67.4 to 73.8</sub> | **37.3** <sub>33.1 to 41.5</sub> | **67.4** <sub>65.8 to 69.0</sub> |
| GPT 6.2 Astra (OpenAI) | 48.8 <sub>45.4 to 52.2</sub> | 30.7 <sub>26.9 to 34.6</sub> | 50.2 <sub>48.5 to 51.9</sub> |
| Gemini 4 Carbon (Google) | 39.6 <sub>37.1 to 42.1</sub> | 27.6 <sub>24.2 to 30.9</sub> | 40.9 <sub>39.4 to 42.4</sub> |

With web search, each model used its own company's search tool.

| Model | First test, 67 questions[^sample] | Second test, 300 questions |
| --- | --- | --- |
| Claude Fable 5.2 | 89.6% (60 of 67) | **99.3** <sub>98.2 to 100</sub> |
| GPT 6.2 Astra | **100%** (67 of 67) | **98.4** <sub>96.8 to 99.8</sub> |
| Gemini 4 Carbon | 98.5% (66 of 67) | **97.8** <sub>95.9 to 99.4</sub> |

Scores are out of 100, and the small numbers beside each score are its range, which is how far the score could move by chance.
From memory, Claude comes first, GPT second and Gemini third on every score, and none of the gaps can be put down to chance.
With search the gaps almost vanish, and in the second test the three ranges overlap, so search does not separate the models at all.

[^sample]: This run was added after the plan was written, so treat it as a rough check. Claude's lower figure comes from a single kind of question, which [finding 7](#7-web-search-closes-most-of-the-gap) explains.

## First test: the law as it reads today

Each question in this test has its answer printed on one public government page, for example the current text of a statute or the official citation of a court case.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/headline-dark.svg">
  <img alt="Statute score: Claude Fable 5.2 70.6, GPT 6.2 Astra 48.8, Gemini 4 Carbon 39.6. Case-law score: 37.3, 30.7, 27.6." src="charts/headline-light.svg">
</picture>

### What we found

#### 1. Models differ most in how often they say "I don't know"

When the models answer a statute question, they get it right about equally often.
Where they differ is in how often they decline to answer.

| Model | Right when it answers | Says "I don't know" |
| --- | --- | --- |
| Claude Fable 5.2 | 84% | 5% |
| GPT 6.2 Astra | 84% | 30% |
| Gemini 4 Carbon | 90% | 40% |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/answer-mix-dark.svg">
  <img alt="Statute questions. Right: 79.0, 58.2, 52.8. Wrong: 14.9, 11.4, 6.0. Said I don't know: 4.6, 29.9, 40.4." src="charts/answer-mix-light.svg">
</picture>

Every question allowed "I don't know" as an answer, so each model chose for itself when to decline.
Suppose a wrong answer cost a point and "I don't know" cost nothing.
Claude would still lead with 45.9, while GPT (24.2) and Gemini (19.8) would be too close to call.
We added that count after the test as an extra way to read the results, and it does not replace the official score ([details](docs/RESULTS.md#how-the-models-answer)).

#### 2. Laws that changed recently were the hardest questions

We took federal regulations that changed after January 1, 2025, and blanked out the one number that changed.
The best model filled in today's number only **44%** of the time.
The most common mistake for every model was the number from before the change, which means the model learned the rule correctly but has not caught up with it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/currency-dark.svg">
  <img alt="Recently changed regulations. Today's number: 44.2, 17.3, 3.0. The old number: 28.6, 30.7, 19.5." src="charts/currency-light.svg">
</picture>

#### 3. Models have trouble spotting a quote attached to the wrong law

We paired quotes with legal citations and made some of the pairs wrong, usually by quoting the section next door.
An AI model drafting a legal document makes exactly this kind of mistake.
Judging one quote at a time, Claude was right **88%** of the time, GPT **80%** and Gemini **52%**.

#### 4. Models rarely invent a court case

When we asked whether a case citation was real, the models mostly answered "I don't know".
Across the whole test, only **one** answer called a made-up case real.

#### 5. Models can give a case's citation but rarely work back from one

| Direction | Right |
| --- | --- |
| Name, court and year → citation | 70 to 75% |
| Citation → court and year | 10 to 29% |

#### 6. No sign the models had seen our questions before

We kept 405 questions secret.
A model trained on our public questions should score higher on those than on the secret ones, but each model actually did a little better on the secret questions.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/contamination-dark.svg">
  <img alt="Statute score on public and secret questions: Claude 69.0 and 74.6, GPT 47.6 and 51.8, Gemini 38.4 and 42.4." src="charts/contamination-light.svg">
</picture>

#### 7. Web search closes most of the gap

After the main test we asked 67 of the questions again, once each, with each company's own web search turned on.
This run was not in the plan and the sample is small, so it shows roughly how much search helps and does not rank the models.
The second test measured search properly, with a planned run of 300 questions.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/search-dark.svg">
  <img alt="Percent right on the same 67 questions, without and with web search. Claude 63.7 and 89.6, GPT 44.8 and 100, Gemini 37.3 and 98.5." src="charts/search-light.svg">
</picture>

Every answer in this test is printed on a public government page, so with search most questions turn into a lookup.
Most of Claude's lower figure comes from the "Quote the law" questions.
Claude's search tool limits how much of a web page it may quote word for word, so it declined 4 of the 8.
Google's answers did not say which searches were made.
[docs/RESULTS.md](docs/RESULTS.md#with-web-search-turned-on) has the full numbers for each kind of question.

### What we asked

There were nine kinds of question, covering every US state and territory as well as federal law, with at least 8 questions for each place.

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

The first six kinds (A1 to A5 and C) make up the **statute score**, with each kind counted equally.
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
We tried the method out on a smaller trial on November 19, before the main test.
That trial is not published here, and the planning documents call it "round 1".

### How we checked our grading

Fixed rules grade every answer the same way, but a rule can still be wrong.
After the test we picked 150 grades at random and checked each one against the official government source.
Our grade matched in **133 of 150** (88.7%).
We traced the other 17 to three causes:

| Mismatches | Cause | What we did |
| --- | --- | --- |
| 12 | A bug in the grading code for "Give the citation" | Fixed, and the scores above use the fixed code |
| 4 | Our question generator picked the wrong letter in a "Find the part" question | Fixed in the corrected scoring |
| 1 | A question built from a court-case note printed beside a statute | Removed in the corrected scoring |

Then we fixed or removed every badly built question we could find, 16 in all, and scored the test again.
Each model's statute score rose by about one point (to 72.1, 49.7 and 40.5), and the order stayed the same.
> [!IMPORTANT]
> The original scores remain the official result, because those are the rules we locked in.

[docs/CHANGES.md](docs/CHANGES.md) lists every change made after the test.

### Limits of this test

- This test measures what a model remembers, not how well it does research. The search sample and the second test both show that search closes most of the gap.
- We used default settings. If a model were allowed to think longer, its score could change, and more for some models than others.
- All answers come from one day, November 30, 2026. Results on recent changes depend on when each model was trained.
- "I don't know" counts as not right, so a careful model scores the same as one that guesses wrong. That is why we also show how often each model is right when it does answer, and the right-minus-wrong count.

## Second test: questions that are hard to look up

In the first test every answer sat on one public page, so search turned each question into a lookup.
For the second test we wrote 750 questions that the current page of the law cannot answer.
They ask what a law said years ago, which act or rule changed a section, which later case overruled a decision, and for facts printed only in state registers and agency PDFs.
It was locked and graded the same way as the first test.
We asked all 750 from memory, three times each, and 300 of them once with web search.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/hard-headline-dark.svg">
  <img alt="From memory: Claude Fable 5.2 67.4, GPT 6.2 Astra 50.2, Gemini 4 Carbon 40.9. With web search: 99.3, 98.4, 97.8." src="charts/hard-headline-light.svg">
</picture>

Search still solved it, and of 900 answers with search the three models got only **7** wrong.
The answers sit in old editions of the code, amendment notes, scanned registers and agency PDFs, and the models found those documents and read the answers off them.

From memory, every model failed on *state register facts* (**0.8 to 16.9**) and *agency decisions* (**11.2 to 33.3**).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/hard-kinds-dark.svg">
  <img alt="From memory, by kind. What the law said before: 85.3, 71.0, 63.7. Which federal law changed it: 88.9, 78.7, 65.3. Which federal rule changed it: 79.0, 42.7, 32.0. Which state law changed it: 74.2, 34.2, 16.4. State register facts: 16.9, 11.7, 0.8. Which case overruled it: 94.2, 96.2, 96.7. Agency decisions: 33.3, 17.1, 11.2." src="charts/hard-kinds-light.svg">
</picture>

As in the first test, how often a model says "I don't know" made the biggest difference.
Gemini declined **59%** of the time, but when it did answer it was right **98.8%** of the time, and it gave only **11** wrong answers out of 2,250.
Thirteen questions are about laws or decisions from 2025 on.
From memory Claude and GPT each got 6 of 39 answers right and Gemini none, while with search Claude and GPT got all 7 of the sampled ones and Gemini 5.
The cost of searching varied far more than the results did, and Claude's search run cost about **six times** as much as GPT's for a score within one point.

After the test we checked the answer keys against their sources.
We found one wrong key and one secret question with two right answers, and our rules had missed two right answers from GPT.
Fixing all of them moves no score by more than 1.2 points and does not change the order.

> [!IMPORTANT]
> The scores above remain the official result, because those are the rules we locked in.

The [full report on the second test](hard-to-look-up/README.md) has every finding, the grading check, the questions and the files.

## Terms used on this page

| Term | What it means |
| --- | --- |
| **Closed book** | The model has no internet, search or tools. We want to measure what the model itself knows, because with search you are partly testing the search engine. The search runs are reported separately. |
| **Primary law** | The law itself: statutes, regulations, court rules, constitutions and court decisions. Commentary about the law does not count. |
| **Statute score** | Used in the first test. It is the average of the six statute kinds with each kind counted equally, so "Find the law" (439 questions) does not drown out "Check the quotes" (40). |
| **"I don't know"** | We count it as not right, because a test has to decide one way and an answer that is not given does not help anyone. To be fair to careful models, we also report how often each one is right when it answers. |
| **Range** | We asked a sample of all the questions we could have asked, so a score could move a little by chance. We are 95% confident the true score lies inside the range. The gaps between models are much larger, and a standard statistical test confirms each one. |
| **The old number** | A regulation's number from before it changed. Giving it means the model learned the law correctly but has not caught up, which is a different mistake from a wrong guess. |
| **Secret questions** | We never publish 405 of the first test's 1,402 questions or 225 of the second test's 750, so anyone can check whether a model was trained on the public ones. We will run them for any AI company that asks. |
| **Locked in advance** | Before any model saw a question, we wrote down the questions, the grading rules and the scoring method, and took a fingerprint (a hash) of each file. Anyone can check that the main grading file, `score.py`, still matches. [docs/CHANGES.md](docs/CHANGES.md) lists the code files that changed after the first test, and [the second test's report](hard-to-look-up/README.md) lists those for the second. The fingerprints also cover the secret questions, and an independent reviewer can check them on request. |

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
| `results/validation/` | The 150-grade check, with the evidence for each grade |
| `results/search_sample/` | Totals for the sample run with web search turned on |
| `results/headline.json` | The numbers behind the charts |
| `run/` | Test settings, software versions and costs |
| `scripts/benchmarks/frontier_lab/` | The code that built the questions, ran the test, graded it and drew the charts |
| `tests/` | Tests for the grading code |
| `charts/` | Charts for both tests in light and dark versions (the second test's names start with `hard-`), and `share.png` for link previews |
| `hard-to-look-up/` | Everything for the second test: its report, public questions, answers, grades, plan and costs |

Apart from the last row, these files belong to the first test.
Its score summaries cover all 1,402 questions.
Files that list single questions or answers cover only the 997 public questions, which keeps the secret ones secret.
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

The code that built the questions uses our own legal database, so you can read it but not run it.

[The second test's report](hard-to-look-up/README.md) shows how to run its tests, scorer and charts.

</details>

## License

The code is under the [MIT License](LICENSE).
The questions, answers, grades and charts are under [Creative Commons Attribution 4.0](LICENSE-DATA) (CC BY 4.0), so you can use them for anything as long as you credit Vaquill.
The text of the law quoted in the questions is public law.
The model answers were written by the companies' models and are shared for research.
