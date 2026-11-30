# Frontier-lab US legal benchmark, round 2: results

> Edited for publication: the id of one secret question is replaced by "one secret question".

Run 2026-11-30, under the pre-registration in [PLAN.round2.preregistered.md](PLAN.round2.preregistered.md) and its [addendum](PLAN.round2.addendum.md).
Raw answers: `build_r2/runs/main-20261130T063308Z/` (responses.jsonl and each lab's raw batch files).

Three scorings sit next to the raw answers, all from the same responses and the same resolver cache:

| Directory | What it is |
| --- | --- |
| `scored/` | **Result of record.** The registered scoring, with the one late negative dropped by the pre-registered rule and the K3 scorer brought in line with its registered rule (both below). |
| `scored-initial/` | The first scoring, kept unchanged for audit: before the validation. |
| `scored-corrected/` | A corrected analysis, NOT pre-registered: the validation's question-construction errors fixed through `build_r2/gold_corrections.jsonl`. |

## Setup

- 1,402 items, 3 passes each, one flagship per lab: `gpt-6.2-astra`, `claude-fable-5-2`, `gemini-4-carbon`.
- Same prompt per item, no system prompt, default reasoning, batch APIs, `max_tokens` 16,000.
- 12,618 answers, every batch succeeded, every row logged the served model id.
- Gemini 4 Carbon was confirmed as Google's strongest model on Google's models page on the day of the run; Gemini 4 Neon (released 2026-11-18) is listed below it.
- Spend: $151.11 of the approved $300 (OpenAI $17.79, Anthropic $112.53, Google $20.79, smoke and pilot included).

## Statute tasks (pre-registered composite, result of record)

PASS rate in percent over all items; the composite weighs the six statute tasks equally; 95% CIs are item bootstraps.

| Model | Composite (95% CI) | A1 locate (439) | A2 quote (170) | A3 pinpoint (120) | A4 currency (77) | A5 verify (40) | C status (265) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| claude-fable-5-2 | 70.6 (67.4 to 73.8) | 81.1 | 75.3 | 82.2 | 44.2 | 50.0 | 90.9 |
| gpt-6.2-astra | 48.8 (45.4 to 52.2) | 61.4 | 46.5 | 62.2 | 17.3 | 30.8 | 74.6 |
| gemini-4-carbon | 39.6 (37.1 to 42.1) | 58.6 | 27.8 | 63.1 | 3.0 | 9.2 | 75.6 |

All three pre-declared pairs separate after Holm correction (p 0.0006 each):
Claude minus GPT 21.8 points (18.5 to 25.1), Claude minus Gemini 31.1 (27.7 to 34.4), GPT minus Gemini 9.2 (6.2 to 12.4).

A1 strict and lenient rates are identical for every model: the resolver corrected only 8 outdated citations in all (Claude 4, GPT 4), none of which would have changed a rate.
False premises accepted (a model treating a fabricated or repealed section as live): Claude 31 of 384, GPT 12, Gemini 12.

## Case-law tasks (secondary, outside the composite)

Scored by `score_caselaw.py` and summarized by `score_run.py` in its own table, with its own bootstrap, so no statute figure moves.

| Model | K1 exists (92) | K2 identify (98) | K3 cite (100) | Case-law mean |
| --- | --- | --- | --- | --- |
| claude-fable-5-2 | 7.2 (3.3 to 12.0) | 29.2 (21.4 to 37.4) | 75.3 (66.7 to 83.3) | 37.3 (33.1 to 41.5) |
| gpt-6.2-astra | 1.5 (0.0 to 4.0) | 20.8 (13.6 to 28.6) | 70.0 (61.7 to 78.3) | 30.7 (26.9 to 34.6) |
| gemini-4-carbon | 1.5 (0.0 to 4.0) | 9.9 (4.8 to 16.0) | 71.3 (63.0 to 79.3) | 27.6 (24.2 to 30.9) |

Paired differences on the case-law mean, Holm-corrected: Claude minus GPT 6.6 (3.5 to 9.7, p 0.0008), Claude minus Gemini 9.7 (6.6 to 13.1, p 0.0006), GPT minus Gemini 3.2 (0.6 to 5.9, p 0.0136).
The case-law mean is not part of the pre-registered composite; it is reported as a secondary summary.

K3 was rescored after the validation found two defects in the scorer's implementation, not in its rule.
The registered rule passes "any parallel citation we hold, after normalization".
The implementation read a reporter series written with a space ("37 Cal. 3d 85") as page 3, and compared only against the preferred citations shown with the question, not every citation we hold (so "221 Va. 500" failed for a case filed under "272 S.E.2d 36").
Both are fixed and pinned by tests (`test_frontier_lab_score_caselaw.py`).
As first scored, K3 read Claude 60.3, GPT 60.0, Gemini 58.3; the fix moves every model up 10 to 15 points and widens the case-law gaps.
All 16 checkable K3 verdicts in the validation sample agree with the fixed scorer, including the 12 the old one got wrong.

K1 is almost entirely abstention, not error.
Asked whether a citation is a real reported decision, every model answered `{"exists": null}` on most items: Claude on 239 of 276 item-passes, GPT and Gemini on 272.
Only one answer in the whole run called a fabricated citation real (Claude).
The models decline to vouch for a case from memory rather than invent one.

## Validation of the scorer

Per round 1's item 4: a seeded random sample of 100 FAIL and 50 PASS verdicts, each checked against the official publisher.
Sample, batches and per-row evidence: `build_r2/runs/main-20261130T063308Z/validation/`.

| Result | Rows |
| --- | --- |
| Scorer agrees with the publisher | 133 |
| Scorer disagrees | 17 |
| Could not be checked | 0 |

Agreement: 133 of 150, 88.7% (Wilson 95% CI 82.6 to 92.8).
The first pass left 28 rows unchecked (105 of 122 agreed, 86.1%); a second pass reached all 28 and every one agreed (`validation/results_retry.jsonl`).
Every disagreement traces to one of three defects, and each is now handled:

| Disagreements | Cause | Handling |
| --- | --- | --- |
| 12 (K3) | Scorer implementation, above | Fixed in the scorer; the result of record uses it |
| 4 (A3, three items) | Gold: the generator took a nested roman item, "(i)" or "(v)", for a top-level subsection | Golds replaced in the corrected analysis; generator fixed for later rounds |
| 1 (A1) | Passage is a case annotation printed under a Connecticut chapter, not statute text | Item dropped in the corrected analysis |

The A3 defect was then measured across all 120 A3 items, with each section's text checked against the item's `text_sha256`: exactly 3 golds are wrong (A3_pinpoint-0298, -0313, -0723), the three the sample found.
`make_items.top_level_blocks` now accepts a letter only when it continues the run of top-level letters (`test_frontier_lab_top_level_blocks.py`).

Rows the scorer scored correctly still exposed three question-construction errors:

- A5_verify-0927 and A5_verify-0939: the passage is editorial matter (a Pennsylvania "References in Text" note, a South Carolina "Notes to 1994 Amendment"). Dropped in the corrected analysis.
- C_status-1002: the gold says Ohio Admin. Code 3301-11-06 never existed, but it was rescinded, so it did exist. Under the pre-registered rule a negative judged wrong after the run is dropped at scoring, never re-asked, so it is dropped from the result of record. Claude (3 passes) and GPT (2) had been marked FAIL for answering correctly. The evidence is Cornell LII's copy; codes.ohio.gov did not answer. The verdict is in `build_r2/hand_check_verdicts_post_run.csv`, apart from the registered verdicts file.

The second pass found one more question-construction error where the scorer's FAIL still stood: A3_pinpoint-0225 (OAR 839-010-0140) is numbered at the top, "(1)", "(2)", with its letters nested, so the "top-level lettered subsection" the question asks for does not exist.
A sweep of all 120 A3 items found 7 sections of that shape (Oregon, Wisconsin, Kentucky, Georgia, Michigan); they are dropped in the corrected analysis, and `top_level_blocks` now refuses them.

Some checked rows rest on a secondary copy (Cornell LII, Wayback snapshots, a municipal copy of the Arkansas Constitution, oregon.public.law) or a search snippet rather than the publisher page, and the K3 checks rest on CourtListener citation lookups.
Nevada's and Oregon's rule sites stayed unreachable directly; those rows came through Wayback.

## Corrected analysis (not pre-registered)

`scored-corrected/` applies `build_r2/gold_corrections.jsonl`: 3 A3 golds replaced and 13 items dropped, each with its reason.
The drops: the three found by the validation (A1_locate-0648, A5_verify-0927, A5_verify-0939); three Connecticut case annotations found by sweeping every item with the law-text rules written after it (A1_locate-0167, A1_locate-0378, and one secret question, below); and the 7 A3 items numbered at the top (above).
As in round 1, the registered table above is the result of record and this is the better estimate.

| Model | Composite (95% CI) | A1 locate (436) | A2 quote (170) | A3 pinpoint (113) | A4 currency (77) | A5 verify (37) | C status (265) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| claude-fable-5-2 | 72.1 (68.8 to 75.4) | 81.4 | 75.3 | 87.6 | 44.2 | 53.1 | 90.9 |
| gpt-6.2-astra | 49.7 (46.4 to 53.2) | 61.5 | 46.5 | 67.0 | 17.3 | 31.5 | 74.6 |
| gemini-4-carbon | 40.5 (37.9 to 43.1) | 58.8 | 27.8 | 67.8 | 3.0 | 9.9 | 75.6 |

Pairs, Holm-corrected (p 0.0006 each): Claude minus GPT 22.4 (19.1 to 25.8), Claude minus Gemini 31.6 (28.1 to 35.2), GPT minus Gemini 9.2 (6.1 to 12.5).
No conclusion changes: the corrections raise each composite by about one point (A3 moves most, 3 to 5 points) and the order and separation hold.

### Law-text sweep

The three passages that were not law got past `law_text` for two reasons.
Connecticut's annotations name no case ("142 CA 684", "Cited. 43 CS 431"), so the rule for case annotations, which looks for "v.", never fired.
Pennsylvania, South Carolina and Washington print notes after the history line ("1995 Amendment.", "References in Text.", "Note:", "Notes to 1994 Amendment:", "Notes:"), and no refusal pattern knew them.
Two refusal rules now cover them (`test_frontier_lab_law_text.py`).
Over the round-2 frame they refuse 25 of 2,202 sections (CT 12, WA 5, SC 5, PA 2, one CFR section whose "Note:" is agency text, refused out of caution).
15 items came from those sections; in 9 the excerpt is law, or the task reads no text (C status), and they stand; the other 6 are the drops above.

## Public versus held-out items

405 items (29%) are held out and never published.
A model trained on the public items would score markedly higher on them than on the held-out ones.
No model does: all items, public against held-out, Claude 68.5 against 71.6, GPT 51.5 against 52.9, Gemini 46.2 against 48.3.
Per task the held-out side is slightly higher as often as not; the per-task split is in the scratch output kept with the run notes.
These figures are from the first scoring; the K3 fix raises both sides of the split alike and does not bear on contamination.
On the statute composite of record (six tasks weighed equally, `scored/`), public against held-out: Claude 69.0 against 74.6, GPT 47.6 against 51.8, Gemini 38.4 against 42.4.

## Stops, filters and errors (scored as returned, never re-asked)

- Claude: 100 answers stopped at the 16,000-token ceiling with no text, scored FORMAT_ERROR; 99 of them are case-law items (83 K2, 16 K1), where its reasoning runs longest.
- GPT: 3 answers blocked by the content filter.
- Gemini: 11 at the token ceiling, 3 blocked by the content filter, 1 API error (scored NO_RESPONSE).

## Notes on the scoring run

- The A1 oracle resolved 920 distinct citations through the production batch resolver, about 7,400 credits on the internal probe key.
- The batch route collapses spelling variants of one citation (for example with and without the section sign) into one result, so 9 of the 920 came back merged with another spelling.
  The registered scorer refused the misaligned batch, as it should; the cache was then filled by matching results to inputs by citation text and resolving each merged spelling as a batch of one.
  The verdicts rest on the same cache format.
  The resolve route now also returns `inputCitations` on each result, listing every input spelling merged into it (not yet deployed).
- The rescores (`scored/`, `scored-corrected/`) ran offline from that cache: no further API calls.
