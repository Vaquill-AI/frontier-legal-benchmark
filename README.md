# Frontier models on US primary law, closed book

How well do the strongest models from three labs know United States law itself, with no search and no tools?
We asked 1,402 questions about statutes, regulations, court rules, constitutions and case law, three times each, and graded every answer by fixed rules against the official text.
No model graded any answer.
The design, the scoring rules and the question set were fixed and hashed before any model was called.

Round 2, answers collected 2026-11-30.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/headline-dark.svg">
  <img alt="Statute composite: Claude Fable 5.2 70.6, GPT 6.2 Astra 48.8, Gemini 4 Carbon 39.6. Case-law mean: 37.3, 30.7, 27.6." src="charts/headline-light.svg">
</picture>

| Model | Statute composite (95% CI) | Case-law mean (95% CI) |
| --- | --- | --- |
| Claude Fable 5.2 (`claude-fable-5-2`) | **70.6** (67.4 to 73.8) | **37.3** (33.1 to 41.5) |
| GPT 6.2 Astra (`gpt-6.2-astra`) | 48.8 (45.4 to 52.2) | 30.7 (26.9 to 34.6) |
| Gemini 4 Carbon (`gemini-4-carbon`) | 39.6 (37.1 to 42.1) | 27.6 (24.2 to 30.9) |

Every pair of models is separated on both measures after Holm correction (paired bootstrap, 10,000 resamples).
A corrected analysis that fixes 3 wrong answer keys and drops 13 defective questions moves each composite by about one point (72.1, 49.7, 40.5) and changes no ranking.

## What we found

1. **The ranking is mostly about willingness to answer.** When they do answer a statute question, the three models are right at similar rates (84.1%, 83.6%, 89.8%). They differ in how often they decline: 4.6%, 29.9% and 40.4% of the time.
2. **Recent changes in the law are the hardest thing here.** Given a federal regulation amended since January 2025 with the changed figure blanked, the best model fills in the current figure 44% of the time. The commonest error for every model is the figure the regulation used before the amendment.
3. **Spotting a quotation attached to the wrong section is hard.** Most false pairs quote the neighbouring section; per claim, the models are right 88%, 80% and 52% of the time.
4. **Models rarely invent a case, and rarely vouch for one.** Across the whole run, one answer called a fabricated case citation real; most "is this case real?" questions were declined.
5. **Case to citation is easy, citation to case is hard.** Given a case name, court and year, models give the right reporter citation 70 to 75% of the time; given only the citation, they name the court and year 10 to 29% of the time.
6. **No sign the public questions were seen in training.** Every model scores higher on the 405 questions we never published than on the public ones.

The full write-up is [docs/REPORT.md](docs/REPORT.md); every number with its method is in [docs/RESULTS.md](docs/RESULTS.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/tasks-dark.svg">
  <img alt="Pass rate by task and model" src="charts/tasks-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/answer-mix-dark.svg">
  <img alt="Statute item-passes: right 79.0, 58.2, 52.8; wrong 14.9, 11.4, 6.0; declined 4.6, 29.9, 40.4" src="charts/answer-mix-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/currency-dark.svg">
  <img alt="A4 currency: current figure 44.2, 17.3, 3.0; pre-amendment figure 28.6, 30.7, 19.5" src="charts/currency-light.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/contamination-dark.svg">
  <img alt="Statute composite public versus held-out: Claude 69.0 vs 74.6, GPT 47.6 vs 51.8, Gemini 38.4 vs 42.4" src="charts/contamination-light.svg">
</picture>

## The tasks

| Task | Items | The question | Right when |
| --- | --- | --- | --- |
| A1 locate | 439 | Here is a passage of a jurisdiction's law; which provision contains it? | The cited provision, read literally, holds the passage |
| A2 quote | 170 | Quote this short section verbatim | Normalized similarity to the official text is 0.90 or more |
| A3 pinpoint | 120 | Which top-level lettered subsection contains this text? | The letter matches |
| A4 currency | 77 | A federal regulation amended since 2025-01-01, the changed figure blanked: what goes in the blank? | The current figure; the old figure is a separate failure, "stale law" |
| A5 verify | 40 | Five citation and quotation pairs: does each quote appear in the cited provision? | All five judged right |
| C status | 266 | Is this provision in force, repealed, or does it not exist? | The status matches; 129 are fabricated or repealed citations |
| K1 exists | 92 | Is this reporter citation a real reported decision? | Right; about half are fabricated |
| K2 identify | 98 | Which court decided this real case, and in what year? | Court and year both right |
| K3 cite | 100 | Give the reporter citation of this case | Volume, reporter and first page match any parallel citation |

The statute composite weighs the six statute tasks equally, so a large task cannot drown a small one.
Case law is reported apart, as a secondary measure.
Questions cover every US state and territory plus federal law, with at least 8 for each jurisdiction.

## How it was run

- One model per lab, each lab's strongest generally available model on the day: `gpt-6.2-astra`, `claude-fable-5-2`, `gemini-4-carbon`.
- One user message per question, no system prompt, no tools, default reasoning and sampling, through each lab's batch API, 3 passes, `max_tokens` 16,000. Answers are a small JSON object, and `null` is always accepted as "I don't know".
- 12,618 answers, all batches completed; the model id each lab actually served is logged on every row.
- API cost: $151.11 across the three labs ([run/cost_ledger.jsonl](run/cost_ledger.jsonl)).

## How the grading was checked

After the run, a seeded random sample of 100 failing and 50 passing verdicts was checked by hand against the official publishers.
The scorer agreed on 133 of 150 (88.7%, Wilson 95% CI 82.6 to 92.8).
Every disagreement had a named cause: 12 were a bug in the K3 scorer (fixed to match its pre-registered rule, which is reflected in the results above), 4 were wrong A3 answer keys, and 1 was a passage that is a publisher's annotation rather than law.
All changes made after the run are listed in [docs/PREREGISTRATION_ADDENDUM.md](docs/PREREGISTRATION_ADDENDUM.md).
Three scorings are kept side by side: the result of record (`results/scored/`), the first scoring before the K3 fix (`results/scored-initial/`), and the corrected analysis (`results/scored-corrected/`).

## What is in this repository

| Path | Contents |
| --- | --- |
| `docs/REPORT.md` | The report |
| `docs/RESULTS.md` | Detailed results, the three scorings, validation, defects found |
| `docs/PREREGISTRATION.md`, `docs/preregistration-2026-11-30-round2.json` | The plan and input hashes registered before the run |
| `docs/PREREGISTRATION_ADDENDUM.md` | Every change after registration, and why |
| `data/items.public.jsonl` | The 997 public questions with prompts, answer keys and publisher URLs |
| `data/responses.public.jsonl` | Every model answer to the public questions, as returned |
| `data/gold_corrections.public.jsonl` | Answer-key fixes and drops used by the corrected analysis |
| `data/hand_check/` | Pre-run hand checks of the fabricated and repealed citations |
| `results/*/summary.{json,md}` | Aggregate results over all 1,402 questions, for each scoring |
| `results/*/verdicts.public.jsonl` | The verdict on every answer to a public question |
| `results/validation/` | The hand-validation sample, verdicts and evidence |
| `results/headline.json` | The numbers behind the charts |
| `run/` | Run settings, package versions, cost ledger |
| `scripts/benchmarks/frontier_lab/` | Item generation, the runner and the scorers |
| `tests/` | The scorers' tests |
| `charts/` | The charts above, light and dark |

**Held-out questions.** 405 questions (29%, chosen by a hash of the question id) are never published, and neither are the answers to them or anything that would reveal their answer keys, so they stay useful as a contamination check.
Aggregate results include them; per-row files cover the public questions only.
We will run the held-out set for any lab on request.

**Running the scorers.** The scoring code depends only on `numpy`, `rapidfuzz`, `httpx` and `python-dotenv` ([requirements-scorer.txt](requirements-scorer.txt)):

```bash
python -m pip install -r requirements-scorer.txt pytest
PYTHONPATH=. python -m pytest tests/test_frontier_lab_score_run.py tests/test_frontier_lab_score_caselaw.py tests/test_frontier_lab_law_text.py
```

Item generation and the A1 citation oracle call our citation resolver and corpus, and import code that is not in this repository; they are published for reading, not for running.

## Limitations

- **Closed book.** This measures what a model knows, not how it does with search or research tools.
- **Default settings.** A higher reasoning-effort setting could change results, more for some models than others.
- **One date.** All answers were collected on 2026-11-30; A4 depends on each model's training cutoff.
- **Abstention is not rewarded.** A model that declines scores like one that is wrong; precision is reported beside the score for that reason.
- **Our copy of the law as the answer key.** Where our copy is wrong, the question is wrong; the hand validation above is our estimate of how often.
- **Who checked.** The item pre-checks and the post-run validation were done by Claude, an Anthropic model, under our direction, not by attorneys. Claude is also one of the models tested, and it scores highest. Grading itself is rule-based, and every validation row is kept with its evidence and publisher URL.
