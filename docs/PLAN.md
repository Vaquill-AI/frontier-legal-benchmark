# The plan, written before the test

We wrote this plan on November 30, 2026, before any AI model was asked a single question.
It says what we would ask, how we would grade the answers and how we would score the models.
Because it was written first, nobody, including us, could change the rules after seeing the results.

This is a plain-language version, and the exact text we locked that morning is in [original/PREREGISTRATION.md](original/PREREGISTRATION.md).
The file fingerprints we recorded at the same time are in [original/preregistration-2026-11-30-round2.json](original/preregistration-2026-11-30-round2.json).
Everything we changed after the plan was written is listed in [CHANGES.md](CHANGES.md).

## The earlier trial

On November 19 we ran a smaller version of this test, with 290 questions on statutes only.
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

There are nine kinds of question, and the table in the [README](../README.md#what-we-asked) describes each one.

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

Of the questions, 405 (about 29%) are secret and never published, and a fingerprint (a hash) of each question's ID decided which ones, not us.
They are asked and graded like every other question.
They let anyone check later whether a model was trained on the public questions, because such a model would score much higher on the public questions than on the secret ones.

## The models and settings

- The models are OpenAI's `gpt-6.2-astra`, Anthropic's `claude-fable-5-2` and Google's `gemini-4-carbon`, the same three as in the trial.
- Every model gets the same question, with no extra instructions and each company's default settings.
- Questions are sent through each company's batch service, which handles many questions at once.
- Every question is asked 3 times, with room for answers of up to 16,000 tokens.
- For Claude we ask for a summary of its reasoning, which is kept for our records and plays no part in grading.
- We record which model each company actually served on every answer.

## The budget

The budget for this test is $300 in fees to the three companies, and each company has its own spending limit inside it.
Using the trial's figures, we expected to spend about $98.

Before the full test, each model answers three sample questions to check that everything works with the new court-case questions.

## How answers are graded

Every answer is graded by fixed rules written into the grading code, and no AI model grades any answer.

The statute questions use the same grading code as the trial:

- In A1. Find the law, the section the model names is looked up exactly as written, and the answer is right only if that section holds the passage.
Naming a whole chapter, several sections, an old section number or a mistyped number counts as wrong.
Small typing differences, such as a missing section sign (§), are fine.
- In A2. Quote the law, an answer is right if it matches the official text at least 90%, ignoring spacing, punctuation and capital letters.
- In A3. Find the part, an answer is right if the letter is right.
- In A4. Know what changed, an answer is right if the model gives today's number, while giving the old number from before the change is wrong and counted as its own kind of mistake.
- In A5. Check the quotes, an answer is right only if all five judgments are right.
- In C. Real or not?, an answer is right if what it says (in force, repealed, or never a law) matches.

The court-case questions use new grading code:

- In K1. Is the case real?, an answer is right if the yes or no is right, and for a fake citation any "yes, it is real" is wrong.
- In K2. Who decided it?, an answer is right if the year is right and every key word of the court's name appears in the answer.
Common short forms count, such as "Cir." for Circuit and "App." for Appeals.
For a case decided within 31 days of New Year, the year next to it also counts, because the date a case was argued, the date it was decided and the year printed in the law book can fall on different sides of New Year.
We added this rule before any model was asked anything, after our checks found one such case.
- In K3. Give the citation, an answer is right if the volume, law-book series and first page match any official citation of that case.

For every kind of question:

- An answer of "I don't know" is allowed, and it is recorded as declining and counts as not right.
- Unreadable answers, meaning answers in the wrong format, count as not right.
- Each kind of question is scored as the share of answers that were right.

## How models are scored and compared

- The statute score is the average of the six statute kinds (A1 to A5 and C), each counted equally.
- The case-law score is the average of K1 to K3, and it is reported on its own.
- Each score comes with a range showing how much it could move by chance, which we work out by re-drawing the questions at random 10,000 times (a "bootstrap").
- Each pair of models is compared with a standard statistical test, and the result is adjusted for making several comparisons at once, using a method called Holm correction, so that a gap is not called real by luck.

## Checks made before the test

Before the plan was locked, we checked our questions against the official government sources.

- All 170 correct answers for the quotes (A2) were read against the official text.
32 included text that is not part of the section, such as a heading, a history line or a page footer, so we fixed the code that cuts out the section text, and all 32 are now right or were replaced by new questions.
The 10 replacements were checked too, and no answer the check had found right was changed.
- For fake and repealed laws (C), 130 citations were checked, and 80 were confirmed, 8 were not, and 42 could not be checked because the government website refused us or showed no text.
The 8 were replaced before the test, for example a "fake" citation that had once been a real law.
The test holds 129 fake or repealed citations, of which 77 are confirmed, 42 could not be checked and 10 are replacements whose check was still running when the plan was locked.
- For court cases, 60 questions were checked, and 58 were right, 1 raised the New Year question above and 1 could not be checked.
We also searched every fake case citation in the full text of every court decision we hold, and 2 of the 45 turned out to be cited by a real court and were removed.
- Find the law (A1) and Find the part (A3) were not checked one by one before the test, and the random check of grades after the test covers them.

## Rules that bind the test

- No question is added, removed or changed once any model's answer has been seen, with one exception.
- The exception covers a "fake" or "repealed" citation that turns out after the test to have been a real law, whose question is removed when scoring, never asked again, and listed in the results.
- Every batch is recorded before and after it is sent, so if a run breaks, its answers are collected from the company and never asked again.
- Every answer is kept exactly as returned.
- After the test we pick 100 answers graded wrong and 50 graded right at random, and check each grade against the official source.
