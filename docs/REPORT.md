# How well do AI models know US law? Full report

## In brief

We asked the top AI model from OpenAI, Anthropic and Google 1,402 questions about United States law.
Each question was asked three times.
The models had no internet, search or other tools, so they had to answer from memory.

The questions test whether a model knows the law itself:
where a passage of law comes from, what a section says word for word, which part of a section holds a rule, whether a law has recently changed, whether a citation is real, and how to cite a court case.

Every answer was graded by fixed rules against the official text of the law.
No AI model graded any answer.
We wrote down the questions, the grading rules and the scoring method, and locked them, before any model was asked anything.

| Model | Statute score (range) | Case-law score (range) |
| --- | --- | --- |
| Claude Fable 5.2 (Anthropic) | 70.6 (67.4 to 73.8) | 37.3 (33.1 to 41.5) |
| GPT 6.2 Astra (OpenAI) | 48.8 (45.4 to 52.2) | 30.7 (26.9 to 34.6) |
| Gemini 4 Carbon (Google) | 39.6 (37.1 to 42.1) | 27.6 (24.2 to 30.9) |

Scores are out of 100.
The range shows how much a score could move by chance; we are 95% confident the true score is inside it.
Every gap between two models is too large to be chance, on both scores.

The biggest gaps are not in remembering well-known laws.
They are in two places: knowing that a regulation changed recently, and choosing between saying "I don't know" and guessing.

## What we asked

The questions cover statutes, regulations, court rules and constitutions from every US state and territory, plus federal law.
Each state and territory has at least 8 questions.

| Kind of question | How many | What we asked | Counted right when |
| --- | --- | --- | --- |
| A1. Find the law | 439 | Here is a passage of law. Which section is it from? | The section the model names, read exactly as written, is the one holding the passage |
| A2. Quote the law | 170 | Write out this short section word for word | The answer matches the official text at least 90%, ignoring spacing, punctuation and capital letters |
| A3. Find the part | 120 | Which lettered part of this section, such as (a) or (b), holds this sentence? | The letter is right |
| A4. Know what changed | 77 | This federal regulation changed after January 1, 2025, and the number that changed is blanked out. What goes in the blank? | The model gives today's number. Giving the old number is counted separately |
| A5. Check the quotes | 40 | Here are five quotes, each with a citation. Is each quote really from the cited law? | All five judgments are right. Most wrong pairs quote the section next door |
| C. Real or not? | 266 | Is this law in force, repealed, or was it never a law? | The answer matches. 129 of the citations are fake or repealed |
| K1. Is the case real? | 92 | Is this citation a real published court decision? | The answer is right. About half are fake |
| K2. Who decided it? | 98 | This citation is a real decision. Which court decided it, and in what year? | Both court and year are right |
| K3. Give the citation | 100 | Here is a case's name, court and year. What is its citation? | The citation matches any official citation for that case |

The statute score is the average of the first six kinds, each counted equally, so the biggest one cannot drown out the smallest.
The case-law score is the average of the last three, reported on its own.

## How we ran it

- **Models:** `gpt-6.2-astra`, `claude-fable-5-2` and `gemini-4-carbon`, the strongest model each company offered to the public that day. Google lists Gemini 4 Carbon above Gemini 4 Neon on its own models page.
- **Settings:** each question sent on its own, with no extra instructions and each company's default settings, through each company's bulk (batch) service. Each question was asked 3 times, with room for answers of up to 16,000 tokens.
- **Answers:** each answer is a short, fixed format, and "I don't know" is always allowed.
- **Size:** 12,618 answers, all received. We logged which model each company actually served on every answer.

## Results for each kind of question

Percent of answers that were right. "I don't know" counts as not right.

| Model | A1 | A2 | A3 | A4 | A5 | C | K1 | K2 | K3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Fable 5.2 | 81.1 | 75.3 | 82.2 | 44.2 | 50.0 | 90.9 | 7.2 | 29.2 | 75.3 |
| GPT 6.2 Astra | 61.4 | 46.5 | 62.2 | 17.3 | 30.8 | 74.6 | 1.5 | 20.8 | 70.0 |
| Gemini 4 Carbon | 58.6 | 27.8 | 63.1 | 3.0 | 9.2 | 75.6 | 1.5 | 9.9 | 71.3 |

## What we found

**1. The biggest difference is how often a model says "I don't know".**
On statute questions, the lowest-scoring model is the one most often right when it does answer.
The models differ most in how often they answer at all.

| Model | Right | Wrong | "I don't know" | Right when it answers |
| --- | --- | --- | --- | --- |
| Claude Fable 5.2 | 79.0% | 14.9% | 4.6% | 84.1% |
| GPT 6.2 Astra | 58.2% | 11.4% | 29.9% | 83.6% |
| Gemini 4 Carbon | 52.8% | 6.0% | 40.4% | 89.8% |

Gemini says "I don't know" to 71% of the quote questions and 77% of the recent-change questions; GPT to about half the quote questions.
For anyone building a product on these models, the score tells you how many useful answers you get.
The last column tells you how far you can trust an answer you do get.

Every question allowed "I don't know", and each decline is the model's own choice.
As an extra view added after the test, we also counted a point off for each wrong answer and nothing for "I don't know".
On that count Claude scores 45.9 (range 39.7 to 52.1), GPT 24.2 (18.4 to 30.4) and Gemini 19.8 (16.0 to 23.8).
Claude still leads, but GPT and Gemini are too close to separate.
The official score is unchanged.

**2. Recent changes in the law are the hardest thing we tested.**
For the "Know what changed" questions, we blanked out the one number that changed in a federal regulation since January 2025.
The best model filled in today's number 44% of the time.
The most common mistake, for every model, was the number the regulation used before the change: 29% of Claude's answers, 31% of GPT's and 19% of Gemini's.
That answer was right when the model was trained, and it is wrong now.

**3. Spotting a quote attached to the wrong law is hard.**
In the "Check the quotes" questions, most wrong pairs quote the section next door.
That is the mistake an AI model actually makes when it drafts a legal document.
Judging one quote at a time, Claude is right 88% of the time, GPT 80% and Gemini 52%; Gemini leaves 46% of the quotes unjudged.
Claude catches 185 of the 222 wrong pairs, GPT 136 and Gemini 129.
Claude also wrongly rejects 33 correct pairs, GPT 21 and Gemini 6.

**4. Models will not vouch for a court case from memory, and they rarely invent one.**
Asked whether a case citation is real, every model said "I don't know" most of the time: Claude in 239 of 276 answers, GPT and Gemini in 272.
In the whole test, only one answer called a fake case real.
Statutes are different: a fake or repealed law was treated as a law in force in 31 of 384 answers for Claude, 12 for GPT and 12 for Gemini.

**5. Going from a case to its citation is easy. The reverse is hard.**
Given a case's name, court and year, the models wrote a correct citation 70 to 75% of the time.
Given only the citation of a real case, they named the right court and year 10 to 29% of the time.
Mostly they said "I don't know": Gemini in 90% of answers, GPT 75%, Claude 23%.

**6. We found no sign the models had seen our questions before.**
We picked 405 questions (29%) at random and never published them.
A model trained on our public questions would score higher on those than on the secret ones.
None does.
On the statute score, public against secret: Claude 69.0 against 74.6, GPT 47.6 against 51.8, Gemini 38.4 against 42.4.
Counting every question equally, case law included, the figures are 68.5 against 71.6, 51.5 against 52.9 and 46.2 against 48.3 (from the first scoring, before the bug fix described below).
Every model does better on the secret questions, the opposite of what training on the public ones would cause.

**7. With web search turned on, the gaps nearly disappear.**
After the main test, we asked a sample of 67 questions once more, with each company's own web search turned on.
This was not part of the plan.
On those questions, GPT was right 100% of the time with search (44.8% without), Gemini 98.5% (37.3%) and Claude 89.6% (63.7%).
Claude's lower figure comes mostly from "Quote the law": with search on, its search tool limits how much of a web page it may quote word for word, so it declined 4 of the 8.
Google's answers did not report which searches were made, and the sample is small, so these figures show the size of the effect, not a ranking.
Details are in [RESULTS.md](RESULTS.md#with-web-search-turned-on).

## How the answers are graded

- The correct answers come from the official text of the law as the government publisher prints it. Each one was saved and fingerprinted (hashed) once. Every question links to the publisher's page, so anyone can check a grade at the source.
- For "Find the law", the section a model names is looked up exactly as written. Naming a whole chapter, several sections, an old section number or a mistyped number is graded wrong, and each such case is reported.
- The correct answers for "Know what changed" come from the federal government's own change history for each regulation (eCFR).
- No AI model grades any answer.

## How we checked our grading

After the test, we picked 150 grades at random, 100 marked wrong and 50 marked right, and checked each against the official government source.
Our grade matched the source in 133 of the 150 (88.7%; we are 95% confident the true rate is between 82.6% and 92.8%).
For 28 of them the government website refused automated visits, so we used archived copies of the same page.

We traced each of the 17 mismatches to a cause, either in the grading code or in how a question was built, and dealt with each in the open:

- 12 came from a bug in the grading code for "Give the citation". It misread citations written with a space, such as "37 Cal. 3d 85", and accepted too few of a case's official citations. We fixed the code to follow the rule we had locked in. This raised every model's score on that kind of question by 10 to 15 points, and the results above include the fix.
- 4 came from "Find the part" questions where our question generator picked the wrong letter: it mistook a smaller numbered item such as "(i)" for a main lettered part. Checking all 120 such questions, 3 had this problem.
- 1 came from a "Find the law" question built from a note about a court case, which the publisher prints beside the statute, instead of from the statute itself.

Three more badly built questions turned up among grades that were correct: two built from the publisher's editorial notes, and one "never a law" citation that had in fact been a law and was later withdrawn.
That last one is removed from the results under a rule we locked in before the test, because it had marked two models wrong for answering correctly.
A second look found one more "Find the part" question with no right answer: that section is divided into numbered parts first, so it has no main lettered parts at all.
Searching every question for the same problems found three more court-case notes and six more sections divided that way.

A corrected scoring fixes 3 questions and removes 13.
It raises each model's statute score by about one point (Claude 72.1, GPT 49.7, Gemini 40.5), and the order and gaps stay the same.
The scores at the top of this report are the official result, under the rules locked in before the test; the corrected scoring is published beside them.

## Limits of this test

- **No tools.** No internet, search or documents. This measures what a model remembers, not how well it does research. A small sample with search turned on (finding 7) shows how much search can make up for.
- **Default settings.** We used each company's default setting for how long a model thinks. A longer setting could change the results, more for some models than others.
- **One day.** All answers were collected on November 30, 2026. Results on recent changes depend on when each model was trained.
- **"I don't know" counts as not right.** A model that declines is scored like one that answers wrong. That is why we also report how often each model is right when it answers.
- **Cost.** The test cost $151.11 in fees to the three companies.

## What is available

This repository holds the public questions, every answer and grade, the grading code and its tests, the plan locked in before the test ([PLAN.md](PLAN.md)) with the fingerprint of every file, every change made after it ([CHANGES.md](CHANGES.md)), and the 150-grade check with its evidence.
It was made by Vaquill, a legal data lab for AI that sells US statutes, regulations and court decisions to AI developers.
The secret questions are not released, so they stay useful for checking whether a model has seen the public ones.
We will run them for any AI company on request.
