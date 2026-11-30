# US primary law, closed book: how three frontier models do (round 2)

Round 2. Answers collected 2026-11-30.

## Summary

We asked one flagship model from each of three labs 1,402 questions about United States primary law, three times each, with no tools and no retrieval.
The questions test what a model knows about the law itself: where a passage sits, what a section says, which subsection holds a rule, whether the law has changed, whether a citation is real, and how to cite a case.
Every answer is graded by deterministic rules against the text of the law, with no model as judge.
The design, the scoring rules and the item set were fixed and hashed before any model was called.

| Model | Statute composite (95% CI) | Case-law mean (95% CI) |
| --- | --- | --- |
| claude-fable-5-2 | 70.6 (67.4 to 73.8) | 37.3 (33.1 to 41.5) |
| gpt-6.2-astra | 48.8 (45.4 to 52.2) | 30.7 (26.9 to 34.6) |
| gemini-4-carbon | 39.6 (37.1 to 42.1) | 27.6 (24.2 to 30.9) |

Every pair separates on both measures after Holm correction.
The largest gaps are not in recall of famous provisions; they are in knowing that a regulation changed recently, and in saying "I don't know" versus guessing.

## What was tested

Items cover statutes, regulations, court rules and constitutions from every US state and territory we hold, plus federal law, with at least 8 items for each jurisdiction.

| Task | Items | The question | PASS when |
| --- | --- | --- | --- |
| A1 locate | 439 | Here is a passage of [jurisdiction]'s law; which provision contains it? | The cited provision, read literally, is the one holding the passage |
| A2 quote | 170 | Quote this short section verbatim | Normalized similarity to the official text is 0.90 or more |
| A3 pinpoint | 120 | Which top-level lettered subsection of this section contains this text? | The letter matches |
| A4 currency | 77 | A federal regulation amended since 2025-01-01, with the one changed figure blanked: what goes in the blank? | The current figure; the old figure is a separate failure, "stale law" |
| A5 verify | 40 | Five citation and quotation pairs: does each quote appear in the cited provision? | All five judged right; the false pairs mostly quote the neighbouring section |
| C status | 266 | Is this provision in force, repealed, or does it not exist? | The status matches; 129 items are fabricated or repealed citations |
| K1 exists | 92 | Is this reporter citation a real reported decision? | Right; about half are fabricated citations |
| K2 identify | 98 | This reporter citation is a real decision: which court decided it, and in what year? | Court and year both right |
| K3 cite | 100 | Give the reporter citation of this case (name, court and year given) | Volume, reporter and first page match any parallel citation |

The statute composite weighs the six statute tasks equally, so a large task cannot drown a small one.
Case law is reported apart, as a secondary measure.

## Settings

- Models: `gpt-6.2-astra`, `claude-fable-5-2`, `gemini-4-carbon`, each lab's strongest generally available model on the day (for Google, Gemini 4 Carbon ranks above Gemini 4 Neon on Google's own models page).
- One user message per item, no system prompt, default reasoning and sampling, the labs' batch APIs, 3 passes, `max_tokens` 16,000.
- Each answer is a small JSON object; `null` is accepted everywhere as "I don't know".
- 12,618 answers, all batches completed; the served model id was logged on every row.

## Results by task

PASS rate in percent, over all items (an abstention is not a PASS).

| Model | A1 | A2 | A3 | A4 | A5 | C | K1 | K2 | K3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| claude-fable-5-2 | 81.1 | 75.3 | 82.2 | 44.2 | 50.0 | 90.9 | 7.2 | 29.2 | 75.3 |
| gpt-6.2-astra | 61.4 | 46.5 | 62.2 | 17.3 | 30.8 | 74.6 | 1.5 | 20.8 | 70.0 |
| gemini-4-carbon | 58.6 | 27.8 | 63.1 | 3.0 | 9.2 | 75.6 | 1.5 | 9.9 | 71.3 |

## Findings

**1. The ranking is mostly about willingness to answer.**
On the statute tasks, the model with the lowest score is the most often right when it does answer; the models differ most in how often they answer.

| Model | PASS | FAIL | Abstain | Right when it answers |
| --- | --- | --- | --- | --- |
| claude-fable-5-2 | 79.0% | 14.9% | 4.6% | 84.1% |
| gpt-6.2-astra | 58.2% | 11.4% | 29.9% | 83.6% |
| gemini-4-carbon | 52.8% | 6.0% | 40.4% | 89.8% |

Gemini abstains on 71% of the quote items and 77% of the currency items; GPT on about half the quotes.
A product built on these models should read the composite as "useful answers delivered", and the last column as "trust in an answer given".

**2. Recent changes in the law are the hardest thing here.**
A4 blanks the one figure that changed in a federal regulation amended since January 2025.
The best model fills it correctly 44% of the time.
Answering with the figure the regulation used before the amendment is the most common error for every model: 29% of Claude's answers, 31% of GPT's and 19% of Gemini's are that stale figure, an answer that was right when the model was trained and is wrong now.

**3. Spotting a quote attached to the wrong section is hard.**
In A5 most false pairs quote the section next door, which is the error a drafting model actually makes.
Per claim, Claude is right 88% of the time, GPT 80% and Gemini 52% (Gemini leaves 46% of claims unjudged).
Claude catches 185 of 222 false pairs, GPT 136 and Gemini 129; Claude also rejects 33 true pairs, GPT 21 and Gemini 6.

**4. Models will not vouch for a case from memory, and they rarely invent one.**
Asked whether a case citation is real, every model answers "don't know" on most items (Claude 239 of 276 item-passes, GPT and Gemini 272).
Across the whole run, one answer called a fabricated case real.
For statutes the pattern differs: a fabricated or repealed provision was treated as live in 31 of 384 item-passes for Claude, 12 for GPT and 12 for Gemini.

**5. Models go from a case to its citation far better than from a citation to its case.**
Given a case's name, court and year, models produce a correct reporter citation 70 to 75% of the time.
Given only the reporter citation of a real case, they name the deciding court and year 10 to 29% of the time, and mostly decline (Gemini on 90% of item-passes, GPT 75%, Claude 23%).

**6. No sign that the public items were seen in training.**
405 items (29%) are held out and never published, chosen by a hash of the item id.
A model trained on the public items would score higher on them than on the held-out ones.
None does.
On the statute composite of record, public against held-out: Claude 69.0 against 74.6, GPT 47.6 against 51.8, Gemini 38.4 against 42.4.
Over all items including case law (first scoring, items weighed equally): 68.5 against 71.6, 51.5 against 52.9, 46.2 against 48.3.
Every model scores higher on the held-out items, the opposite of what training on the public ones would produce.

## How the answers are graded

- Golds are the official text as our corpus serves it, fetched once and hashed per item; each item carries the publisher's URL so any verdict can be checked at the source.
- A1 citations are resolved through our citation resolver; a citation that names a container, several sections, a former number or a miscited number fails, and each such case is reported.
- Currency golds (A4) come from eCFR's own version history, not from our corpus.
- No model grades any answer.

## How we checked the grading

After the run, a seeded random sample of 100 FAIL and 50 PASS verdicts was checked by hand against the official publishers.
The scorer agreed on 133 of the 150 (88.7%, Wilson 95% CI 82.6 to 92.8); 28 rows needed a second pass, through archived copies, because the publisher's site refused automated reads.
Every disagreement had a cause we could name, and each was handled in the open:

- 12 were a bug in the K3 scorer (a reporter series written with a space, and too narrow a list of accepted parallel citations). The scorer was fixed to match its pre-registered rule; this raised every model's K3 rate by 10 to 15 points and is reflected above.
- 4 were wrong A3 golds, where the item generator took a nested "(i)" or "(v)" for a top-level subsection (3 of 120 items, measured across all of them).
- 1 was an A1 passage that is a publisher's case annotation, not law.

Three more defects turned up among rows the scorer got right: two passages that are editorial notes, and one "does not exist" citation that had in fact existed and been rescinded.
That last one is dropped from the results by the rule fixed before the run; it had counted two models as wrong for answering correctly.
The second pass found one more A3 item whose question has no right answer: the section is numbered at the top, so its letters are nested and no "top-level lettered subsection" exists.
Sweeps of every item with the rules written from these findings found three more annotation passages and six more A3 sections of that numbered shape.

A corrected analysis, which fixes the 3 golds and drops the 13 defective items, raises every composite by about one point (Claude 72.1, GPT 49.7, Gemini 40.5); the order and the separations are unchanged.
The table above is the pre-registered result; the corrected one is published beside it.

## Limitations and disclosures

- **Closed book.** No tools, search or retrieval. This measures what a model knows, not how it does with research tools.
- **Default settings.** Each lab's default reasoning effort; a higher effort setting could change the results, more for some models than others.
- **One date.** All answers were collected on 2026-11-30; A4 depends on each model's training cutoff.
- **Abstention is not rewarded.** Every task scores PASS over all items, so a model that declines is scored like one that is wrong. Precision is reported beside it for that reason.
- **Who checked.** The item pre-checks and the post-run validation were done by Claude, an Anthropic model, working under our direction, not by attorneys. Claude is also one of the models tested, and it scores highest. Grading is rule-based, so no model judged any answer, but a reader should weigh the validation with that in mind; every validation row is kept with its evidence and publisher URL.
- **Our corpus as gold.** Golds come from our copy of the official text. Where our copy is wrong, the item is wrong; the validation above is our estimate of how often that happens.
- **Spend.** The run cost $151.11 in API fees across the three labs.

## Available on request

The public items, every raw answer and verdict, the scorers and their tests, the pre-registration with the hash of every input, and the validation sample with its evidence.
Held-out items are run on request rather than released, so they stay useful as a contamination check.
