# How well do AI models know US law?

We tested the top AI model from three companies, OpenAI, Anthropic and Google, on 1,402 questions about United States law.
The models could not search the internet or use any tools.
They had to answer from what they already know, like an exam without notes.

Every answer was graded by fixed rules against the official text of the law.
No AI model graded any answer.
We wrote down all the rules, and locked the questions, before any model saw them.

Answers were collected on November 30, 2026.
Before this, we ran a smaller trial on November 19 to test the method. It is not published here, and the planning documents call it "round 1".

**Who made this.** This test was made by [Vaquill](https://vaquill.ai), a legal data lab for AI.
We sell US statutes, regulations and court decisions to AI developers, so we have an interest in how well AI models know the law.
That is why we locked every rule before the test and publish every answer and grade, so anyone can check our work.

## The short version

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/headline-dark.svg">
  <img alt="Statute score: Claude Fable 5.2 70.6, GPT 6.2 Astra 48.8, Gemini 4 Carbon 39.6. Case-law score: 37.3, 30.7, 27.6." src="charts/headline-light.svg">
</picture>

| Model | Statute score | Case-law score |
| --- | --- | --- |
| Claude Fable 5.2 (Anthropic) | **70.6** (range 67.4 to 73.8) | **37.3** (range 33.1 to 41.5) |
| GPT 6.2 Astra (OpenAI) | 48.8 (range 45.4 to 52.2) | 30.7 (range 26.9 to 34.6) |
| Gemini 4 Carbon (Google) | 39.6 (range 37.1 to 42.1) | 27.6 (range 24.2 to 30.9) |

Scores are out of 100.
The **statute score** covers written law: statutes, regulations, court rules and constitutions.
The **case-law score** covers court decisions.
The **range** shows how much a score could move by chance (see [Words we use](#words-we-use-and-why)).

Claude is first, GPT second and Gemini third on both scores.
Every gap between two models is too large to be chance.

## What we found

**1. The biggest difference is how often a model says "I don't know".**
When the models do answer a statute question, they are right about equally often: Claude 84% of the time, GPT 84%, Gemini 90%.
What separates them is how often they decline to answer.
Claude declines 5% of the time, GPT 30% and Gemini 40%.
Every question allowed "I don't know", and these declines are the models' own choice.
If a wrong answer costs a point and "I don't know" costs nothing, Claude still leads (45.9), but GPT (24.2) and Gemini (19.8) are too close to separate.
That second count is an extra view we added after the test, so it does not replace the official score (see [docs/RESULTS.md](docs/RESULTS.md#how-the-models-answer)).

**2. Recent changes in the law are the hardest thing we tested.**
We took federal regulations that changed after January 1, 2025, and blanked out the one number that changed.
The best model filled in today's number 44% of the time.
The most common mistake, for every model, was giving the old number from before the change.

**3. Models struggle to spot a quote attached to the wrong law.**
We paired quotes with legal citations; some pairs were wrong, usually quoting the section next door.
Asked whether each quote really comes from the cited law, Claude was right 88% of the time, GPT 80% and Gemini 52%.

**4. Models rarely invent a court case.**
Asked whether a case citation is real, the models mostly said "I don't know".
In the whole test, only one answer called a made-up case real.

**5. Going from a case to its citation is easy. The reverse is hard.**
Given a case's name, court and year, the models wrote the correct citation 70 to 75% of the time.
Given only the citation, they named the right court and year just 10 to 29% of the time.

**6. We found no sign the models had seen our questions before.**
We kept 405 questions secret.
If a model had been trained on our public questions, it would score higher on them than on the secret ones.
Every model did slightly better on the secret questions instead.

**7. With web search turned on, the gaps nearly disappear.**
After the main test, we asked a smaller sample of 67 questions again, once, with each company's own web search turned on.
This was not part of the plan, and the sample is small.

| Model | Right with search | Right without search, same questions |
| --- | --- | --- |
| GPT 6.2 Astra | 100% (67 of 67) | 44.8% |
| Gemini 4 Carbon | 98.5% (66 of 67) | 37.3% |
| Claude Fable 5.2 | 89.6% (60 of 67) | 63.7% |

Claude's lower figure comes mostly from the "Quote the law" questions: with search on, its search tool limits how much of a web page it may quote word for word, so it declined 4 of the 8.
Every question in this test has one answer printed on a public government page, so with search most of them become a lookup.
The closed-book test measures what a model knows by itself, and this sample shows how much search can make up for (see [docs/RESULTS.md](docs/RESULTS.md#with-web-search-turned-on)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/tasks-dark.svg">
  <img alt="Score on each kind of question, by model" src="charts/tasks-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/answer-mix-dark.svg">
  <img alt="Statute questions. Right: 79.0, 58.2, 52.8. Wrong: 14.9, 11.4, 6.0. Said I don't know: 4.6, 29.9, 40.4." src="charts/answer-mix-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/currency-dark.svg">
  <img alt="Recently changed regulations. Today's number: 44.2, 17.3, 3.0. The old number: 28.6, 30.7, 19.5." src="charts/currency-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/contamination-dark.svg">
  <img alt="Statute score on public and secret questions: Claude 69.0 and 74.6, GPT 47.6 and 51.8, Gemini 38.4 and 42.4." src="charts/contamination-light.svg">
</picture>

## What we asked

There are nine kinds of question.
Questions come from every US state and territory and from federal law, with at least 8 for each place.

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

The first six kinds (A1 to A5 and C) make up the statute score.
The last three (K1 to K3) make up the case-law score.

## How we ran it

- We tested the strongest model each company offered to the public that day: `gpt-6.2-astra`, `claude-fable-5-2` and `gemini-4-carbon`.
- Each question was sent on its own, with no extra instructions and the companies' default settings.
- We asked every question three times, because a model can answer differently each time. That gave 12,618 answers.
- Every question allowed the answer "I don't know".
- The test cost $151.11 in fees to the three companies.

## How we checked our grading

Grading by fixed rules is consistent, but a rule can still be wrong.
So after the test, we picked 150 grades at random and checked each one against the official government source.

Our grade matched the official source 133 times out of 150 (88.7%).
We traced each of the other 17 to its cause:

- 12 came from a bug in the grading code for one case-law task. We fixed it, and the scores above use the fixed code.
- 4 came from our question generator picking the wrong letter in a "Find the part" question.
- 1 came from a question built from a court-case note printed beside a statute, instead of from the statute itself.

We then removed or fixed every badly built question we could find (16 in all) and scored the test again.
Each model's statute score went up about one point (72.1, 49.7 and 40.5), and the order did not change.
We report the original scores as the official result, because those are the rules we locked in before the test.
Every change we made after the test is listed in [docs/CHANGES.md](docs/CHANGES.md).

## Words we use, and why

**Closed book.** The models had no internet, search or tools.
We chose this because we want to measure what the model itself knows.
With search turned on, you are partly testing the search engine.
We did run a small sample with search turned on, reported separately in finding 7.

**Primary law.** The law itself: statutes passed by legislatures, regulations written by agencies, court rules, constitutions and court decisions.
It does not include commentary about the law.

**Statute score.** The average of the six statute question kinds, each counted equally.
We count them equally because otherwise "Find the law", with 439 questions, would drown out "Check the quotes", with 40.

**Saying "I don't know" (declining).** We count this as not right.
A test has to decide, and an answer that is not given does not help anyone.
To be fair to careful models, we also report how often each model is right when it does answer (finding 1).

**Range.** We asked a sample of all possible questions, so each score could move a little by chance.
The range shows how far: we are 95% confident the true score is inside it.
The gaps between models are much larger than these ranges, and a standard statistical test confirms each gap.

**The old number.** When a model gives the number a regulation used before it changed, it learned the law correctly but out of date.
We count this separately because it is a different kind of mistake from a wrong guess.

**Secret questions.** 405 of the 1,402 questions are never published.
They let anyone check whether a model was trained on our public questions.
We will run them for any AI company on request.

**Locked in advance.** Before any model saw a question, we wrote down the questions, the grading rules and the scoring method, and took a digital fingerprint (a hash) of each file.
This stops anyone, including us, from changing the rules after seeing the results.
Anyone can check that the main grading file, `score.py`, still matches its fingerprint.
A few other code files did change after the test, and [docs/CHANGES.md](docs/CHANGES.md) lists each one with the reason.
The fingerprint of the question files covers the secret questions too, so an independent reviewer can check it on request.

## What is in this repository

| Where | What |
| --- | --- |
| `docs/REPORT.md` | The full report |
| `docs/RESULTS.md` | Every number, with how it was worked out |
| `docs/PLAN.md` | The plan, written before the test |
| `docs/CHANGES.md` | Every change made after that, and why |
| `docs/original/` | The plan, changes and results exactly as written at the time, with the file fingerprints |
| `data/items.public.jsonl` | The 997 public questions, with their answers and links to the official source |
| `data/responses.public.jsonl` | Every model answer to those questions, exactly as returned |
| `data/gold_corrections.public.jsonl` | The question fixes used in the corrected scoring |
| `data/source_check/` | Checks of the fake and repealed laws, made before the test |
| `results/scored/` | The official result. `scored-initial/` is the first scoring, before the bug fix. `scored-corrected/` is the corrected scoring |
| `results/validation/` | The 150-grade check described above, with the evidence for each |
| `results/search_sample/` | Totals for the sample run with web search turned on (finding 7) |
| `results/headline.json` | The numbers behind the charts |
| `run/` | Test settings, software versions and costs |
| `scripts/benchmarks/frontier_lab/` | The code that built the questions, ran the test and graded it |
| `tests/` | Tests for the grading code |
| `charts/` | The charts above, in light and dark versions |

Score summaries cover all 1,402 questions.
Files that list single questions or answers cover only the 997 public questions, so the secret ones stay secret.

## Running the grading code

The grading code needs Python and four small packages:

```bash
python -m pip install -r requirements-scorer.txt pytest
PYTHONPATH=. python -m pytest tests/test_frontier_lab_score_run.py tests/test_frontier_lab_score_caselaw.py tests/test_frontier_lab_law_text.py
```

The code that built the questions uses our own legal database, so it is here to read, not to run.

## Limits of this test

- **No tools.** This measures what a model remembers, not how well it does research. A small sample with web search turned on (finding 7) shows search closes most of the gaps.
- **Default settings.** Letting a model think longer could change its score, more for some models than others.
- **One day.** All answers come from November 30, 2026. Results on recent changes depend on when each model was trained.
- **"I don't know" counts as not right.** A careful model scores like one that guesses wrong. That is why we also show how often each model is right when it answers, and the right-minus-wrong count.

## License

The code is under the [MIT License](LICENSE).
The questions, answers, grades and charts are under [Creative Commons Attribution 4.0](LICENSE-DATA) (CC BY 4.0): you can use them for anything, as long as you credit Vaquill.
The text of the law quoted in the questions is public law.
The model answers were written by the companies' models and are shared for research.
