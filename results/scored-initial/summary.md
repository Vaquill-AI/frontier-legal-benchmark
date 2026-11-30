# Results

PASS rate in percent; the composite weighs the six tasks equally.

| Model | Composite (95% CI) | A1_locate (n=439) | A2_quote (n=170) | A3_pinpoint (n=120) | A4_currency (n=77) | A5_verify (n=40) | C_status (n=266) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| anthropic/claude-fable-5-2 | 70.6 (67.3 to 73.7) | 81.1 | 75.3 | 82.2 | 44.2 | 50.0 | 90.6 |
| openai/gpt-6.2-astra | 48.8 (45.3 to 52.2) | 61.4 | 46.5 | 62.2 | 17.3 | 30.8 | 74.3 |
| google/gemini-4-carbon | 39.5 (37.0 to 42.1) | 58.6 | 27.8 | 63.1 | 3.0 | 9.2 | 75.3 |

## Outcomes over all item-passes

| Model | PASS | FAIL | ABSTAIN | UNRESOLVED | UNRESOLVED_NOT_HELD | FORMAT_ERROR | NO_RESPONSE | MISSING | False premise accepted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| anthropic/claude-fable-5-2 | 2920 | 612 | 527 | 12 | 27 | 108 | 0 | 0 | 34 of 387 |
| openai/gpt-6.2-astra | 2184 | 450 | 1552 | 11 | 6 | 3 | 0 | 0 | 14 of 387 |
| google/gemini-4-carbon | 1968 | 240 | 1973 | 4 | 6 | 14 | 1 | 0 | 12 of 387 |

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

## Stop reasons and served model IDs

- anthropic/claude-fable-5-2: {'stop': 4106, 'max_tokens': 100}; served as claude-fable-5-2
- openai/gpt-6.2-astra: {'stop': 4203, 'content_filter': 3}; served as gpt-6.2-astra
- google/gemini-4-carbon: {'stop': 4191, 'max_tokens': 11, 'None': 1, 'content_filter': 3}; served as gemini-4-carbon, google/gemini-4-carbon
