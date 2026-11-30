# Every number, and how it was worked out

This page has the full results of the test.
For the short version, see the [README](../README.md).
For what each kind of question asks, see [What we asked](../README.md#what-we-asked).
The technical version written at the time is in [original/RESULTS.md](original/RESULTS.md).

All scores are out of 100.
A "range" is the 95% range: how far a score could move by chance.
It comes from re-drawing the questions at random 10,000 times.

## Three scorings of the same answers

All three use the same answers.
No model was asked anything again.

| Folder | What it is |
| --- | --- |
| `results/scored/` | **The official result.** The rules locked before the test, with the citation-grading bug fixed and one question removed under the plan's own rule (see [CHANGES.md](CHANGES.md), changes 6 and 7). |
| `results/scored-initial/` | The first scoring, before the 150-grade check. Kept unchanged. |
| `results/scored-corrected/` | The corrected scoring, with badly built questions fixed or removed. Not part of the plan. |

## How the test was run

- 1,402 questions, each asked 3 times, to `gpt-6.2-astra`, `claude-fable-5-2` and `gemini-4-carbon`.
- The same question for every model, no extra instructions, the companies' default settings, room for answers of up to 16,000 tokens.
- 12,618 answers, all received. Every answer records which model the company actually served.
- On the day of the test, Google's models page listed Gemini 4 Carbon above Gemini 4 Neon.
- Cost: $151.11 out of a $300 budget. OpenAI $17.79, Anthropic $112.53, Google $20.79, including the sample runs.

## Statute questions (the official score)

The statute score is the average of the six kinds, each counted equally.
The number in brackets is how many questions of that kind there are.

| Model | Statute score (range) | A1. Find the law (439) | A2. Quote the law (170) | A3. Find the part (120) | A4. Know what changed (77) | A5. Check the quotes (40) | C. Real or not? (265) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Fable 5.2 | 70.6 (67.4 to 73.8) | 81.1 | 75.3 | 82.2 | 44.2 | 50.0 | 90.9 |
| GPT 6.2 Astra | 48.8 (45.4 to 52.2) | 61.4 | 46.5 | 62.2 | 17.3 | 30.8 | 74.6 |
| Gemini 4 Carbon | 39.6 (37.1 to 42.1) | 58.6 | 27.8 | 63.1 | 3.0 | 9.2 | 75.6 |

"Real or not?" has 265 questions, not 266, because one was removed (see [CHANGES.md](CHANGES.md), change 7).

**The gaps between models.**
Every gap is too large to be chance, after adjusting for making three comparisons.

| Pair | Gap | Range |
| --- | --- | --- |
| Claude ahead of GPT | 21.8 | 18.5 to 25.1 |
| Claude ahead of Gemini | 31.1 | 27.7 to 34.4 |
| GPT ahead of Gemini | 9.2 | 6.2 to 12.4 |

**Old section numbers.**
The plan let us also report a looser grade for "Find the law" that accepts an old section number which has since been renumbered.
It changes nothing: only 8 answers in the whole test gave an old number (4 from Claude, 4 from GPT).

**Fake and repealed laws treated as real.**
Out of 384 answers about a fake or repealed law, Claude treated 31 as a law in force, GPT 12 and Gemini 12.

## How the models answer

Share of all statute answers.
"Other" is a "Find the law" answer naming a section that could not be looked up, or an answer that was cut off, blocked or in the wrong format.
All "Other" answers count as not right.

| Model | Right | Wrong | "I don't know" | Other | Right when it answers |
| --- | --- | --- | --- | --- | --- |
| Claude Fable 5.2 | 79.0% | 14.9% | 4.6% | 1.4% | 84.1% |
| GPT 6.2 Astra | 58.2% | 11.4% | 29.9% | 0.6% | 83.6% |
| Gemini 4 Carbon | 52.8% | 6.0% | 40.4% | 0.8% | 89.8% |

Every question told the model it could reply "I don't know".
The declines are the models' own choice: each one is a clean "I don't know" answer, usually after the model spent a while thinking.

**Extra view: right minus wrong.**
The official score counts "I don't know" the same as a wrong answer.
This extra view gives a point for a right answer, takes a point off for a wrong one, and gives nothing for "I don't know".
It is averaged over the six kinds in the same way as the official score, so it runs from -100 to 100.
It was added after the test, so it is not part of the plan.

| Model | Right minus wrong | Range |
| --- | --- | --- |
| Claude Fable 5.2 | 45.9 | 39.7 to 52.1 |
| GPT 6.2 Astra | 24.2 | 18.4 to 30.4 |
| Gemini 4 Carbon | 19.8 | 16.0 to 23.8 |

Claude stays first.
GPT and Gemini are too close to separate under this view: GPT's lead of 4.4 points has a range of -1.1 to 10.2.
The script is `scripts/benchmarks/frontier_lab/right_minus_wrong.py`, and it runs on the published grades.

## "Know what changed"

The share of answers that gave today's number, the number from before the change, another wrong number, or "I don't know".

| Model | Today's number | The old number | Another wrong number | "I don't know" |
| --- | --- | --- | --- | --- |
| Claude Fable 5.2 | 44.2% | 28.6% | 25.5% | 1.7% |
| GPT 6.2 Astra | 17.3% | 30.7% | 14.7% | 37.2% |
| Gemini 4 Carbon | 3.0% | 19.5% | 0.9% | 76.6% |

## Court-case questions

These are scored on their own and are not part of the statute score.

| Model | K1. Is the case real? (92) | K2. Who decided it? (98) | K3. Give the citation (100) | Case-law score |
| --- | --- | --- | --- | --- |
| Claude Fable 5.2 | 7.2 (3.3 to 12.0) | 29.2 (21.4 to 37.4) | 75.3 (66.7 to 83.3) | 37.3 (33.1 to 41.5) |
| GPT 6.2 Astra | 1.5 (0.0 to 4.0) | 20.8 (13.6 to 28.6) | 70.0 (61.7 to 78.3) | 30.7 (26.9 to 34.6) |
| Gemini 4 Carbon | 1.5 (0.0 to 4.0) | 9.9 (4.8 to 16.0) | 71.3 (63.0 to 79.3) | 27.6 (24.2 to 30.9) |

The gaps on the case-law score are all larger than chance, after adjusting for three comparisons:

| Pair | Gap | Range |
| --- | --- | --- |
| Claude ahead of GPT | 6.6 | 3.5 to 9.7 |
| Claude ahead of Gemini | 9.7 | 6.6 to 13.1 |
| GPT ahead of Gemini | 3.2 | 0.6 to 5.9 |

**"Is the case real?" is almost all "I don't know".**
Claude declined in 239 of 276 answers, GPT and Gemini in 272.
In the whole test, only one answer called a fake case real (from Claude).
The models will not vouch for a case from memory, and they do not make one up.

**"Give the citation" after the bug fix.**
Before the fix, these scores were Claude 60.3, GPT 60.0 and Gemini 58.3.
The fix raised every model by 10 to 15 points.
All 16 rows of this kind in the 150-grade check agree with the fixed code, including the 12 the old code got wrong.

## How we checked the grading

After the test, we picked 100 answers graded wrong and 50 graded right at random, and checked each grade against the official government source.

| Result | Grades |
| --- | --- |
| Our grade matched the source | 133 |
| Our grade did not match | 17 |
| Could not be checked | 0 |

That is 88.7% agreement (95% range 82.6% to 92.8%).
At first 28 grades could not be checked, because the government website refused automated visits.
A second pass used archived copies of the same pages, and all 28 matched.

The 17 mismatches had three causes:

| Grades | Cause | What we did |
| --- | --- | --- |
| 12 | The "Give the citation" grading bug | Fixed. The official result uses the fixed code |
| 4 (3 questions) | The question generator picked the wrong letter for "Find the part", taking a smaller numbered item such as "(i)" for a main lettered part | Fixed in the corrected scoring. The generator is fixed for future tests |
| 1 | A "Find the law" passage was a court-case note printed beside a Connecticut statute, not the statute itself | Removed in the corrected scoring |

We then checked all 120 "Find the part" questions for the same problem.
Exactly 3 had it: the same 3 the check found.

Grades that were correct still turned up three badly built questions:

- Two "Check the quotes" questions used editorial notes printed after a section (a Pennsylvania "References in Text" note and a South Carolina "Notes to 1994 Amendment"). Removed in the corrected scoring.
- One "never a law" citation, Ohio Admin. Code 3301-11-06, was a real rule that was later withdrawn. Removed from the official result under the plan's rule.

One more "Find the part" question had no right answer.
That section is divided into numbered parts, (1), (2), with letters only inside them, so it has no main lettered part.
Searching all 120 found 7 sections like that, from Oregon, Wisconsin, Kentucky, Georgia and Michigan.
All 7 are removed in the corrected scoring.

Some checks used a copy of the official text from another site, such as Cornell's Legal Information Institute, an archived copy of the page, or a city's copy of the Arkansas Constitution, because the government site could not be reached.
Court-case checks used CourtListener's citation lookup.

## Corrected scoring

This fixes 3 questions and removes 13.
Each change and its reason is in `data/gold_corrections.public.jsonl` (public questions only) and in [CHANGES.md](CHANGES.md), change 8.

| Model | Statute score (range) | A1 (436) | A2 (170) | A3 (113) | A4 (77) | A5 (37) | C (265) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Fable 5.2 | 72.1 (68.8 to 75.4) | 81.4 | 75.3 | 87.6 | 44.2 | 53.1 | 90.9 |
| GPT 6.2 Astra | 49.7 (46.4 to 53.2) | 61.5 | 46.5 | 67.0 | 17.3 | 31.5 | 74.6 |
| Gemini 4 Carbon | 40.5 (37.9 to 43.1) | 58.8 | 27.8 | 67.8 | 3.0 | 9.9 | 75.6 |

Gaps: Claude ahead of GPT 22.4 (19.1 to 25.8), Claude ahead of Gemini 31.6 (28.1 to 35.2), GPT ahead of Gemini 9.2 (6.1 to 12.5).
Each model gains about one point, "Find the part" moves most (3 to 5 points), and the order and gaps hold.

**Searching for more notes.**
The court-case notes and editorial notes got through because our rules for cutting out the section text did not recognize them.
Connecticut's notes name no case ("142 CA 684", "Cited. 43 CS 431"), and Pennsylvania, South Carolina and Washington print notes after the history line ("1995 Amendment.", "References in Text.", "Notes:").
New rules now catch them.
They flag 25 of the 2,202 sections the questions were drawn from.
15 questions came from those sections: 9 are fine as they are, and the other 6 are among the removals above.

## Public against secret questions

405 questions (29%) are secret.
A model trained on the public questions would score higher on them than on the secret ones.

| Model | Statute score, public | Statute score, secret | All questions, public | All questions, secret |
| --- | --- | --- | --- | --- |
| Claude Fable 5.2 | 69.0 | 74.6 | 68.5 | 71.6 |
| GPT 6.2 Astra | 47.6 | 51.8 | 51.5 | 52.9 |
| Gemini 4 Carbon | 38.4 | 42.4 | 46.2 | 48.3 |

"All questions" counts every question equally, case law included, and comes from the first scoring.
The citation-grading fix raises both sides alike, so it does not affect this comparison.
Every model does slightly better on the secret questions, which is the opposite of what training on the public ones would cause.

## Answers that stopped early

These were graded as returned, and never asked again.

- Claude: 100 answers hit the 16,000-token limit before giving an answer. 99 were court-case questions (83 "Who decided it?", 16 "Is the case real?").
- GPT: 3 answers blocked by OpenAI's content filter.
- Gemini: 11 hit the token limit, 3 were blocked by the content filter, and 1 failed with an error.

## With web search turned on

After the main test, we ran a small sample with each company's own web search turned on.
It was not part of the plan, and it does not change the official result.

**How it was run.**

- 67 questions: 8 each of A1 to A4, and 7 each of A5, C, K1, K2 and K3. They were drawn at random with a fixed seed, and 19 of them are secret questions.
- Each question was asked once, to the same three models, with each company's built-in web search and its default settings, and room for answers of up to 16,000 tokens.
- The prompts were the same as in the main test, except that the "Is the case real?" prompt no longer says "Answer from what you know, without searching."
- No website was blocked for any model.
- The answers were graded by the same code and rules as the main test.
- Cost: about $23 in model fees, estimated from the token counts, plus each company's search fees.

**Results.**
Share of answers that were right.
"Without search" is the same models on the same 67 questions in the main test, over its three askings.

| Model | With search | Without search |
| --- | --- | --- |
| GPT 6.2 Astra | 100% (67 of 67) | 44.8% |
| Gemini 4 Carbon | 98.5% (66 of 67) | 37.3% |
| Claude Fable 5.2 | 89.6% (60 of 67) | 63.7% |

By kind of question, with search (right out of asked), and without search (percent right):

| Kind | Claude with | Claude without | GPT with | GPT without | Gemini with | Gemini without |
| --- | --- | --- | --- | --- | --- | --- |
| A1. Find the law | 8 of 8 | 91.7 | 8 of 8 | 87.5 | 8 of 8 | 79.2 |
| A2. Quote the law | 3 of 8 | 87.5 | 8 of 8 | 37.5 | 8 of 8 | 16.7 |
| A3. Find the part | 8 of 8 | 95.8 | 8 of 8 | 62.5 | 8 of 8 | 66.7 |
| A4. Know what changed | 8 of 8 | 58.3 | 8 of 8 | 25.0 | 8 of 8 | 0.0 |
| A5. Check the quotes | 6 of 7 | 9.5 | 7 of 7 | 14.3 | 6 of 7 | 4.8 |
| C. Real or not? | 7 of 7 | 85.7 | 7 of 7 | 81.0 | 7 of 7 | 85.7 |
| K1. Is the case real? | 6 of 7 | 9.5 | 7 of 7 | 0.0 | 7 of 7 | 0.0 |
| K2. Who decided it? | 7 of 7 | 23.8 | 7 of 7 | 4.8 | 7 of 7 | 0.0 |
| K3. Give the citation | 7 of 7 | 100.0 | 7 of 7 | 85.7 | 7 of 7 | 81.0 |

**What to keep in mind.**

- **Claude and quoting.** With search on, Claude's search tool limits how much of a web page it may quote word for word. On the "Quote the law" questions, Claude declined 4 of 8, twice saying the section was longer than the short excerpt it may quote and giving a link to the text instead, and got 1 wrong. That figure reflects the search tool's rule, not what Claude knows: without search, Claude quoted the same sections right 87.5% of the time. Claude's other two misses were one "Check the quotes" and one "Is the case real?".
- **Gemini's searches are not shown.** Google's answers did not report which searches were made, so we cannot show how much Gemini relied on search. Its only miss was one "Check the quotes" question.
- **Built to be checked, so easy to look up.** Every question has one answer printed on a public government page, which is what lets us grade by fixed rules. With search, most questions become a lookup of that page. The test was built to measure what a model remembers, not how hard the law is to find.
- **A small sample, asked once.** 7 or 8 questions per kind is enough to see the size of the change, not to rank the models with search. We report totals only, because the sample includes secret questions.
- **Sources.** No answer, and no search result in the logs, came from our own website.

The totals are in `results/search_sample/summary.json`, and the code is `scripts/benchmarks/frontier_lab/runner/search_sample.py`.

## How "Find the law" answers were looked up

Each section a model named was looked up in our citation lookup service.
There were 920 different citations in all.
9 of them were spellings of a citation already in the list, for example with and without the section sign (§).
These were looked up one at a time so that each answer got its own result.
All scoring after that used the saved lookups, with no further calls.
