# The plan, written before the test

We wrote this plan on November 30, 2026, before any AI model was asked a single question.
It says what we would ask, how we would grade the answers and how we would score the models.
Writing it down first means nobody, including us, could change the rules after seeing the results.

This is a plain-language version.
The exact text we locked that morning is in [original/PREREGISTRATION.md](original/PREREGISTRATION.md).
The file fingerprints we recorded at the same time are in [original/preregistration-2026-11-30-round2.json](original/preregistration-2026-11-30-round2.json).
Everything we changed after the plan was written is listed in [CHANGES.md](CHANGES.md).

## The earlier trial

On November 19 we ran a smaller version of this test: 290 questions, statutes only.
The planning documents call that "round 1" and this test "round 2".
The rules below were first written for the trial and carried over unchanged, except where this plan says otherwise.

| | Trial (round 1) | This test (round 2) |
| --- | --- | --- |
| Questions | 290 | 1,402 |
| Questions on written law (statutes, regulations, court rules, constitutions) | 290 | 1,112 |
| Questions on court cases | 0 | 290 |
| States and territories with at least 8 questions | no minimum | all of them |
| Secret questions | 0 | 405 |

## The questions

There are nine kinds of question.
The table in the [README](../README.md#what-we-asked) describes each one.

| Kind | How many |
| --- | --- |
| A1. Find the law | 439 |
| A2. Quote the law | 170 |
| A3. Find the part | 120 |
| A4. Know what changed | 77 |
| A5. Check the quotes | 40 |
| C. Real or not? | 266 |
| K1. Is the case real? | 92 |
| K2. Who decided it? | 98 |
| K3. Give the citation | 100 |

The questions were picked by a computer program using a fixed random starting number (20261130), so the same program always picks the same questions.

**Secret questions.** 405 questions, about 29%, are never published.
Which questions are secret was decided by a fingerprint (a hash) of each question's ID, not by us.
They are asked and graded like every other question.
They let anyone check later whether a model was trained on the public questions: such a model would score much higher on the public questions than on the secret ones.

## The models and settings

- **Models:** OpenAI's `gpt-6.2-astra`, Anthropic's `claude-fable-5-2` and Google's `gemini-4-carbon`, the same three as in the trial.
- **Same question for every model.** No extra instructions, and each company's default settings.
- **Bulk service.** Questions are sent through each company's batch service, which handles many questions at once.
- **Three times each.** Every question is asked 3 times, with room for answers of up to 16,000 tokens.
- **Claude's reasoning.** For Claude we ask for a summary of its reasoning, for our records only. It plays no part in grading.
- **Records.** We record which model each company actually served on every answer.

## The budget

The budget for this test is $300 in fees to the three companies.
Each company has its own spending limit inside it.
Using the trial's figures, we expected to spend about $98.

Before the full test, each model answers three sample questions, to check that everything works with the new court-case questions.

## How answers are graded

Every answer is graded by fixed rules written into the grading code.
No AI model grades any answer.

**Statute questions** use the same grading code as the trial:

- **A1. Find the law.** The section the model names is looked up exactly as written.
It is right only if that section holds the passage.
Naming a whole chapter, several sections, an old section number or a mistyped number counts as wrong.
Small typing differences, such as a missing section sign (§), are fine.
- **A2. Quote the law.** Right if the answer matches the official text at least 90%, ignoring spacing, punctuation and capital letters.
- **A3. Find the part.** Right if the letter is right.
- **A4. Know what changed.** Right if the model gives today's number.
Giving the old number, from before the change, is wrong and counted as its own kind of mistake.
- **A5. Check the quotes.** Right only if all five judgments are right.
- **C. Real or not?** Right if the answer (in force, repealed, or never a law) matches.

**Court-case questions** use new grading code:

- **K1. Is the case real?** Right if the yes or no answer is right.
For a fake citation, any "yes, it is real" is wrong.
- **K2. Who decided it?** Right if the year is right and every key word of the court's name appears in the answer.
Common short forms count, such as "Cir." for Circuit and "App." for Appeals.
For a case decided within 31 days of New Year, the year next to it also counts.
The date a case was argued, the date it was decided and the year printed in the law book can fall on different sides of New Year.
We added this rule before any model was asked anything, after our checks found one such case.
- **K3. Give the citation.** Right if the volume, law-book series and first page match any official citation of that case.

For every kind of question:

- **"I don't know" is allowed.** It is recorded as declining, and it counts as not right.
- **Unreadable answers count as not right.** These are answers in the wrong format.
- **Score.** Each kind of question is scored as the share of answers that were right.

## How models are scored and compared

- **Statute score.** The average of the six statute kinds (A1 to A5 and C), each counted equally.
- **Case-law score.** The average of K1 to K3, reported on its own.
- **Ranges.** Each score comes with a range showing how much it could move by chance.
We work it out by re-drawing the questions at random 10,000 times (a "bootstrap").
- **Comparisons.** Each pair of models is compared with a standard statistical test.
The result is adjusted for making several comparisons at once, using a method called Holm correction, so that a gap is not called real by luck.

## Checks made before the test

Before the plan was locked, we checked our questions against the official government sources.

- **Quotes (A2).** All 170 correct answers were read against the official text.
32 included text that is not part of the section, such as a heading, a history line or a page footer.
We fixed the code that cuts out the section text, and all 32 are now right or were replaced by new questions.
The 10 replacements were checked too.
No answer the check had found right was changed.
- **Fake and repealed laws (C).** 130 citations were checked: 80 were confirmed, 8 were not, and 42 could not be checked because the government website refused us or showed no text.
The 8 were replaced before the test, for example a "fake" citation that had once been a real law.
The test holds 129 fake or repealed citations: 77 confirmed, 42 that could not be checked, and 10 replacements whose check was still running when the plan was locked.
- **Court cases.** 60 questions were checked: 58 were right, 1 raised the New Year question above, and 1 could not be checked.
We also searched every fake case citation in the full text of every court decision we hold.
2 of the 45 turned out to be cited by a real court, and were removed.
- **Find the law (A1) and Find the part (A3).** These were not checked one by one before the test.
The random check of grades after the test covers them.

## Rules that bind the test

- **No changes after answers arrive.** No question is added, removed or changed once any model's answer has been seen, with one exception.
- **The one exception.** If a "fake" or "repealed" citation turns out after the test to have been a real law, its question is removed when scoring, never asked again, and listed in the results.
- **No re-asking.** Every batch is recorded before and after it is sent. If a run breaks, its answers are collected from the company, never asked again.
- **Nothing deleted.** Every answer is kept exactly as returned.
- **A check after the test.** We pick 100 answers graded wrong and 50 graded right at random, and check each grade against the official source.
