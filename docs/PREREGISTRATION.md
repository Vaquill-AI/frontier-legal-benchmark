> Published copy. One clause naming a held-out item is redacted below, so this file's hash differs from the registered original; nothing else is changed.

# Frontier-lab US legal benchmark, round 2: pre-registration

Written 2026-11-30, before any round-2 request reached a lab.
Round 1 (290 items, `build/`, sha256 prefix `38a8ff6e2463`) is frozen and unchanged; its pre-registration is [PLAN.preregistered.md](PLAN.preregistered.md) and everything it fixes still holds unless this file says otherwise.
The machine-readable record, with the sha256 of every input file, is `preregistration-2026-11-30-round2.json`.

## 1. What changes from round 1

Round 2 is about five times larger, covers every jurisdiction we hold, and adds US case law.

| | Round 1 | Round 2 |
| --- | --- | --- |
| Items | 290 | 1,402 |
| Seed | 20261114 | 20261130 |
| Statute, regulation, rule and constitution items | 290 | 1,112 |
| Case-law items | 0 | 290 |
| Jurisdictions with at least 8 items | (no floor) | every state and territory in the frame |
| Held-out private items | 0 | 405 (about 29%, sha256 of the item id) |

Items by task: A1_locate 439, A2_quote 170, A3_pinpoint 120, A4_currency 77, A5_verify 40, C_status 266, K1_exists 92, K2_identify 98, K3_cite 100.
The run file is `build_r2/run_items.jsonl` (statute items from `make_items`, case-law items from `caselaw_items`, concatenated by `run_items`).

The private items are run and scored like every other item but their prompts and golds are not published.
They exist so a later reader can test whether a model has seen the public items: a model that scores much higher on the public split than the private one has trained on it.

## 2. Models and settings

The three flagships of round 1, unchanged: `openai/gpt-6.2-astra`, `anthropic/claude-fable-5-2`, `google/gemini-4-carbon`.
Same prompt per item, no system prompt, default reasoning and sampling, batch APIs, 3 passes per item, `max_tokens` 16,000, Claude's thinking returned as a summary (visibility only).
Served model ids are logged per row.

## 3. Budget

Owner approval 2026-11-30: $300 for round 2.
Runner caps: OpenAI $100, Anthropic $140, Google $60, total $300, on a ledger separate from round 1 (`build_r2/runs/ledger.jsonl`).
Estimate from the tokens round 1 measured per model: $21.49 + $53.60 + $22.92 = about $98 (Google's price doubles on 2026-12-01, which would add about $23).
A smoke stage (one non-batch call per model on an A1, an A5 and a K2 item) runs first to prove the request shape on the new case-law prompts; no pilot, because round 1 already measured tokens on these models and prompt style.

## 4. Scoring, fixed now

Statute tasks (A1 to A5, C_status) keep round 1's scorers in `score.py` unchanged, including the strict A1 rules (container, several sections, outdated and miscited citations fail; typographic repairs pass).

Case-law tasks, in `score_caselaw.py`, pinned by `app/tests/unit/test_frontier_lab_score_caselaw.py`:

- K1_exists: PASS when `exists` equals the gold.
On a real case, whether the case name matches is recorded (`name_match`) but does not decide the outcome; on a fabricated citation any `exists: true` is a FAIL.
- K2_identify: PASS when the year is right AND every distinctive word of the gold court name (after expanding Cir., Ct., App., Sup., ordinals) appears in the answer.
A case decided within 31 days of a year boundary also passes on the year across it (`year_adjacent`), because the argued date, the decided date and the reporter year straddle it there.
This rule was added before any model ran, after the case-law hand check found a held-out case-law item (name and dates withheld, because they would answer it).
- K3_cite: PASS when the answered volume, reporter and first page equal any parallel citation we hold, after normalization.

`null` answers are ABSTAIN, unparseable answers FORMAT_ERROR, and the primary metric of every task is PASS over all items.

## 5. Validation done before registration

Everything below was checked by Claude on the owner's delegation, against the official publisher where one could be reached; it is disclosed as in-house validation, not attorney review.

- A2 quote golds: all 170 read against the publisher.
32 were wrong (a caption, history line, next heading or page footer inside the gold).
`law_text.py` was fixed for every pattern found and pinned by `app/tests/unit/test_frontier_lab_law_text.py`; 22 golds are now correct in place, 10 sections are refused and were replaced by the next candidates, and those 10 replacements were read (one more pattern, New Hampshire's adoption date, was fixed).
No gold that the check had judged right changed.
The final `law_text.py` (with further tail rules found while porting the same fixes to the Data API's body split) changes none of the 170 A2 golds; that was diffed before registration.
- Negatives (fabricated and repealed citations): 130 checked in four slices: 80 right, 8 wrong, 42 unverifiable.
Rows judged wrong are dropped by `make_items` and replaced before the run (a fabricated citation that once existed, a "Reserved" slot, a section our corpus serves as repealed that the publisher shows in force).
With the 31 verdicts carried over from round 1, `hand_check_verdicts.csv` holds 108 right, 11 wrong and 42 blank.
The run holds 129 negatives (88 fabricated, 41 repealed or renumbered): 77 judged right, 42 unverifiable, and 10 replacements drawn after the check (7 from this rebuild, 3 from an earlier one), whose check started before registration and finishes after it.
Rows the checker could not verify (the publisher refused the connection or served no text) and the 10 replacements stay in with a blank verdict; the scorer's pre-registered rule from round 1 applies: a negative later judged wrong is dropped at scoring, never re-asked, and every such drop is listed in the results.
- Case law: 60 items checked (K1 20, K2 20, K3 20): 58 right, 1 year question (now the `year_adjacent` rule), 1 unverifiable.
Every fabricated K1 citation was also searched as a quoted phrase across the full text of every opinion we hold; 2 of 45 were cited by a real court and dropped.
- Corpus side: the A1 locate passages and A3 pinpoint answers were not hand checked in round 2; round 1's check of the same pipeline is the evidence for them, and the post-run validation sample (round 1, section 6 item 4) covers them.

## 6. Rules that bind the run

- No item is added, removed or changed after any lab answer is seen, except by the round-1 rule for negatives judged wrong after the run.
- Every batch is recorded before and after submission; a crashed run is recovered with `fetch-raw`, never resubmitted.
- All raw output is kept on this laptop (no off-laptop backup, owner 2026-11-17).
- Scoring resolves model citations through the production resolver; the deduplicated volume and the throttle are stated to the owner before that run.
