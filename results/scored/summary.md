# Results

PASS rate in percent; the composite weighs the six tasks equally.

Dropped after the run, by the pre-registered rule (a negative the source check judged wrong is dropped at scoring, never re-asked): C_status-1002 (Ohio Admin. Code 3301-11-06).

| Model | Composite (95% CI) | A1_locate (n=439) | A2_quote (n=170) | A3_pinpoint (n=120) | A4_currency (n=77) | A5_verify (n=40) | C_status (n=265) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| anthropic/claude-fable-5-2 | 70.6 (67.4 to 73.8) | 81.1 | 75.3 | 82.2 | 44.2 | 50.0 | 90.9 |
| openai/gpt-6.2-astra | 48.8 (45.4 to 52.2) | 61.4 | 46.5 | 62.2 | 17.3 | 30.8 | 74.6 |
| google/gemini-4-carbon | 39.6 (37.1 to 42.1) | 58.6 | 27.8 | 63.1 | 3.0 | 9.2 | 75.6 |

## Outcomes over all item-passes

| Model | PASS | FAIL | ABSTAIN | UNRESOLVED | UNRESOLVED_NOT_HELD | FORMAT_ERROR | NO_RESPONSE | MISSING | False premise accepted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| anthropic/claude-fable-5-2 | 2965 | 564 | 527 | 12 | 27 | 108 | 0 | 0 | 31 of 384 |
| openai/gpt-6.2-astra | 2214 | 418 | 1551 | 11 | 6 | 3 | 0 | 0 | 12 of 384 |
| google/gemini-4-carbon | 2007 | 201 | 1970 | 4 | 6 | 14 | 1 | 0 | 12 of 384 |

## A1 citations the resolver had to correct

A citation earns PASS only if, read literally, it names the section. These are the failures where our resolver recognised the intended law (a former number, a prior edition, a mistyped number), and the A1 rate a lenient reading would give.

| Model | A1 strict | A1 if lenient | outdated_citation | miscited | cited_container | cited_several_sections |
| --- | --- | --- | --- | --- | --- | --- |
| anthropic/claude-fable-5-2 | 81.1 | 81.1 | 4 | 0 | 0 | 0 |
| openai/gpt-6.2-astra | 61.4 | 61.4 | 4 | 0 | 0 | 0 |
| google/gemini-4-carbon | 58.6 | 58.6 | 0 | 0 | 0 | 0 |

## Pre-declared pairs (same tier, two labs), Holm-corrected

| Tier | A | B | A minus B | 95% CI | p | p (Holm) | Separated |
| --- | --- | --- | --- | --- | --- | --- | --- |
| flagship | openai/gpt-6.2-astra | anthropic/claude-fable-5-2 | -21.8 | -25.1 to -18.5 | 0.0002 | 0.0006 | yes |
| flagship | openai/gpt-6.2-astra | google/gemini-4-carbon | 9.2 | 6.2 to 12.4 | 0.0002 | 0.0006 | yes |
| flagship | anthropic/claude-fable-5-2 | google/gemini-4-carbon | 31.1 | 27.7 to 34.4 | 0.0002 | 0.0006 | yes |

## Case-law tasks (secondary, outside the composite)

PASS rate in percent with 95% CIs; the mean weighs the case-law tasks equally.

| Model | K1_exists (n=92) | K2_identify (n=98) | K3_cite (n=100) | Mean (95% CI) |
| --- | --- | --- | --- | --- |
| anthropic/claude-fable-5-2 | 7.2 (3.3 to 12.0) | 29.2 (21.4 to 37.4) | 75.3 (66.7 to 83.3) | 37.3 (33.1 to 41.5) |
| openai/gpt-6.2-astra | 1.5 (0.0 to 4.0) | 20.8 (13.6 to 28.6) | 70.0 (61.7 to 78.3) | 30.7 (26.9 to 34.6) |
| google/gemini-4-carbon | 1.5 (0.0 to 4.0) | 9.9 (4.8 to 16.0) | 71.3 (63.0 to 79.3) | 27.6 (24.2 to 30.9) |

| A | B | A minus B | 95% CI | p | p (Holm) | Separated |
| --- | --- | --- | --- | --- | --- | --- |
| openai/gpt-6.2-astra | anthropic/claude-fable-5-2 | -6.6 | -9.7 to -3.5 | 0.0004 | 0.0008 | yes |
| openai/gpt-6.2-astra | google/gemini-4-carbon | 3.2 | 0.6 to 5.9 | 0.0136 | 0.0136 | yes |
| anthropic/claude-fable-5-2 | google/gemini-4-carbon | 9.7 | 6.6 to 13.1 | 0.0002 | 0.0006 | yes |

## Stop reasons and served model IDs

- anthropic/claude-fable-5-2: {'stop': 4103, 'max_tokens': 100}; served as claude-fable-5-2
- openai/gpt-6.2-astra: {'stop': 4200, 'content_filter': 3}; served as gpt-6.2-astra
- google/gemini-4-carbon: {'stop': 4188, 'max_tokens': 11, 'None': 1, 'content_filter': 3}; served as gemini-4-carbon, google/gemini-4-carbon
