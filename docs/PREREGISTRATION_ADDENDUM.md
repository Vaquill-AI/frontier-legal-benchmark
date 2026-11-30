# Round 2 pre-registration: addendum

Written 2026-11-30, after registration (`preregistration-2026-11-30-round2.json`) and the smoke stage, before the main run.
Nothing here changes an item, a gold, a scorer or a model setting; the registered hashes still hold.

## 1. A pilot stage was added before the main run

The registration said no pilot was needed, because round 1 had measured tokens per sample.
The smoke stage showed that is not true for the new case-law prompts: Claude spent 4,887 output tokens on one K2_identify item, against a round-1 average of 603 per sample.
The runner's estimate then rested on the 3 smoke samples alone ($180 for Anthropic), while round 1's figures alone ($54) leave out case law.
Neither is a measurement of this item mix, so the standard 40-item pilot (each task in proportion to its share, one pass, batch API) was run to measure it before the main spend.
Pilot answers are kept like every other raw output and are not part of the main results.

Pilot result ($2.05 over the three labs): GPT 163 output tokens per sample, Claude 2,127 (2 of 40 samples stopped at the 16,000-token ceiling), Gemini 881.
Main-run estimate from the pilot and smoke ledger: OpenAI $16.36, Anthropic $181.10, Google $19.47, about $217 in all, against the registered estimate of about $98.

## 3. Lab caps re-split inside the same $300

The registered caps (OpenAI $100, Anthropic $140, Google $60) were Claude's own split of the owner's $300, made from round-1 token counts.
They were re-split to OpenAI $50, Anthropic $200, Google $50 in `runner/run.py`, still $300 in total, so the measured Claude run fits.
This is the only change to a hashed file after registration; `max_tokens` stays 16,000 and nothing else in the runner changed.

## 4. Hand check of the 10 late negatives

The 10 negatives drawn after the hand check (section 5 of the plan) went to the same check at registration time.
Their verdicts are applied by the pre-registered rule only: a row judged wrong is dropped at scoring, never re-asked, and listed in the results.
Result, before any main-run request: 5 right, 0 wrong, 5 unverifiable (akleg.gov behind Cloudflare for the 3 Alaska rows, Vermont refused the connection, Alabama's code app served no text).
The verdicts are in `build_r2/hand_check_verdicts_late_negatives.csv`, kept apart so the registered hash of `hand_check_verdicts.csv` still holds.
With no row judged wrong, no item is dropped.

## 5. After the run (2026-11-30): what changed in scoring, and why

Written after every answer was in; nothing here touched a prompt, an item or a model call.

- **Merged spellings in the A1 oracle.** The batch resolver merges spelling variants of one citation into one result, so the registered scorer refused a batch whose result count did not match.
  The cache was filled by matching results to inputs by citation text, and each merged spelling was resolved alone; `score_run.py` was not changed for this.
- **Case-law table.** `score_run.py` now reports K1 to K3 in their own table with their own bootstrap and Holm-corrected pairs.
  The statute composite, its CIs and its pairs are unchanged by construction (pinned by test).
- **K3 scorer brought in line with its registered rule** ("any parallel citation we hold, after normalization").
  The implementation read a spaced reporter series ("37 Cal. 3d 85") as the page and compared only against the citations shown with the question.
  Both found by the hand validation, both fixed and tested; the result of record uses the fixed scorer and the first numbers are kept in `scored-initial/`.
- **One late negative dropped by the registered rule.** The hand validation found C_status-1002 (Ohio Admin. Code 3301-11-06) was rescinded, so "does not exist" is wrong.
  Its verdict sits in `build_r2/hand_check_verdicts_post_run.csv`, apart from the registered `hand_check_verdicts.csv`, whose hash still holds.
  `score_run.py` now reads both late-verdict files under the same rule (it previously read only the registered one; the pre-run late file judged nothing wrong, so no earlier result changes).
- **Corrected analysis.** `build_r2/gold_corrections.jsonl` replaces 3 A3 golds and drops 13 items (four Connecticut case annotations, three A1 and one A5; two A5 editorial notes; seven A3 sections numbered at the top, whose "top-level lettered subsection" does not exist), run only with `--corrections` into `scored-corrected/`.
- **Law-text rules for later rounds.** `law_text.py` now refuses unnamed Connecticut annotations and the amendment notes Pennsylvania, South Carolina and Washington print after the history line; 25 of 2,202 round-2 frame sections would be refused.
  As in round 1 it is reported beside the result of record, never in place of it.
- **Generator fix for later rounds.** `make_items.top_level_blocks` stops a nested roman "(i)" or "(v)" from counting as a top-level subsection, and refuses a section numbered at the top.
  `build_r2/items.jsonl` is frozen and was not regenerated.
