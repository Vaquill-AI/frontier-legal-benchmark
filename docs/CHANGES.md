# What changed after the plan

The [plan](PLAN.md) was locked before any model was asked a question.
This page lists every change made after that, when it was made and why.
The exact text as written at the time is in [original/PREREGISTRATION_ADDENDUM.md](original/PREREGISTRATION_ADDENDUM.md).

## Before any model answered

These changes were made after the plan was written but before the test began, and none of them touched a question.

**1. A small sample run was added.**
The plan called for each model to answer three sample questions first.
Claude used 4,887 tokens on one court-case question, against an average of 603 in the trial, so we ran every model on a slightly bigger sample of questions to estimate the full cost.
That sample cost $2.05, and it showed that answers use about 163 tokens on average for GPT, 2,127 for Claude and 881 for Gemini.
The new cost estimate for the full test was about $217.

**2. The spending limits were moved between companies.**
The limits were $100 for OpenAI, $140 for Anthropic and $60 for Google.
After the sample run they became $50, $200 and $50, while the total budget stayed at $300.

**3. The last 10 "fake or repealed" citations were checked.**
The plan says these 10 checks were still running when it was locked.
They finished before the test, and of the 10, 5 were confirmed, none were wrong and 5 could not be checked.

## After every answer was in

These changes were made after all answers had been collected, and none of them changed a question, re-asked a model or deleted an answer.

**4. Grading "Find the law" when one name covers several spellings.**
Our lookup service treats different spellings of the same citation as one result, but the grading code expected one result for each spelling and stopped.
We looked up each spelling on its own instead, and the grading code itself did not change.

**5. A separate table for the court-case questions.**
The grading code now reports the three court-case kinds in their own table, with their own ranges and comparisons.
The statute score, its ranges and its comparisons are unchanged, and a test checks that.

**6. A bug in grading "Give the citation" was fixed.**
The plan says an answer is right if it matches any official citation of the case, but the code fell short of that in two ways:
- It misread citations whose law-book name has a space in it, such as "37 Cal. 3d 85", taking "3" as the page.
- It compared the answer only with the citations shown with the question, and not with every official citation of the case.

The check of 150 grades found both problems, and both are fixed and covered by tests.
The official result uses the fixed code, and the first scoring is kept in `results/scored-initial/`.

**7. One "never a law" citation was removed.**
The check found that Ohio Admin. Code 3301-11-06 had been a real rule that was later withdrawn, so "this never existed" was the wrong correct answer.
The plan says such a question is removed when scoring, and it was.
It had marked Claude wrong on 3 answers and GPT on 2, when they had answered correctly.

**8. A corrected scoring, published beside the official result.**
The check found questions that were built badly, and searching all questions for the same problems found more.
The corrected scoring, in `results/scored-corrected/`, fixes 3 questions and removes 13:

- Four questions built from court-case notes that Connecticut prints beside its statutes (three "Find the law" and one "Check the quotes").
- Two "Check the quotes" questions built from editorial notes printed after a section.
- Seven "Find the part" questions on sections that are divided into numbered parts, so they have no main lettered part at all.
- Three "Find the part" questions where the question generator picked the wrong letter, which were fixed and not removed.

The official result is unchanged, and the corrected scoring is shown next to it.

**9. Rules for future tests.**
The code that builds questions now rejects court-case notes and the editorial notes that some states print after a section.
It also no longer mistakes a smaller numbered item, such as "(i)", for a main lettered part.
These rules apply to future tests only, so the questions in this test were not rebuilt.

**10. An extra view: right minus wrong.**
The official score counts "I don't know" the same as a wrong answer, so we added a second count that takes a point off for each wrong answer and nothing for "I don't know".
It was not in the plan, so it is shown as an extra view and never in place of the official score.
The code is `scripts/benchmarks/frontier_lab/right_minus_wrong.py`.

**11. A small sample with web search turned on.**
After the test, we asked 67 of the questions once more, with each company's own web search turned on.
It was not in the plan, so it is reported separately and does not change the official result.
The "Is the case real?" prompt dropped its "without searching" sentence for this run, and nothing else in the prompts changed.
The results are in [RESULTS.md](RESULTS.md#with-web-search-turned-on), and the code is `scripts/benchmarks/frontier_lab/runner/search_sample.py`, which is a new file.

## Code that differs from the locked fingerprints

The plan recorded a fingerprint of each code file.
These files still match: `score.py`, `task.py`, `run_items.py`, `caselaw_items.py`, `paths.py` and `requirements.txt`.

These files changed, for the reasons above:

| File | Why |
| --- | --- |
| `run.py` | New spending limits (change 2) |
| `score_caselaw.py` | "Give the citation" fix (change 6) |
| `score_run.py` | Court-case table and reading the late check results (changes 5 and 7) |
| `make_items.py`, `law_text.py` | Rules for future tests (change 9) |
| The two test files | Tests for the changes above |

The fingerprints of the question files cover all 1,402 questions, including the 405 secret ones, so only someone who holds the secret questions can check them.
We will let an independent reviewer do so on request.
