# Hard-to-look-up test: design draft (2026-11-30)

Status: DRAFT. Feasibility sizing in progress. Nothing locked, nothing run against any model.

## Goal

The first test showed that with web search, questions whose answer sits on one public page are nearly solved (67-question sample: 89.6 to 100%).
This test keeps fixed-rule grading against an official source, but asks questions that one current page cannot answer.
It is run both closed book and with each company's own web search, and both are reported.

## Rules carried over from the first test

- Gold answers come from the official publisher (eCFR, OLRC, GPO, a state's own register or session laws, the Supreme Court), never from our corpus alone.
  Where our corpus is the frame, the gold is still re-read from the publisher and fingerprinted.
- Grading is by fixed rules, no AI grader. "I don't know" always allowed.
- Questions, rules and scoring locked and fingerprinted before any model sees a question. A secret share kept back.
- No per-question filtering on how any model, with or without search, answers. Kinds are chosen a priori; a pilot may drop a whole KIND (with the reason published), never single questions.
- Conflict of interest disclosed: these are the questions where a legal data supplier is most useful. The design must not tilt toward any one source: no question is built so that only our API can answer it.

## Candidate kinds (to be sized)

| Id | Kind | Question shape | Gold source | Grading |
| --- | --- | --- | --- | --- |
| H1 | Past text, regulations | What figure did 40 CFR X(b) state on 2019-03-01? (figure differs from today) | eCFR point-in-time (2017-01-03 onward) | exact figure, normalized |
| H2 | Past text, US Code | What figure did 26 U.S.C. X(a) state on 2015-01-01? (figure differs from today) | OLRC prior release points | exact figure, normalized |
| H3 | Which act changed it, federal statute | Which Public Law amended 42 U.S.C. X in 2018? | OLRC amendment notes | Pub. L. number exact |
| H4 | Which document changed it, federal regulation | Which Federal Register rule changed 21 CFR X on date D? | eCFR versions + Federal Register API | FR citation (vol + page) or doc number exact |
| H5 | Which act changed it, state statute | Which [state] act (year, chapter) amended section X? | the state's own session laws | year + chapter exact |
| H6 | Register-only text | A fact stated only in a state register filing (effective date, docket number, figure) | the state's own register PDF | exact field |
| H8 | Bill to law | Which bill became Pub. L. X? Did bill H.R. N (Congress C) pass the Senate? What figure did the introduced version state that the enacted one changed? | congress.gov / govinfo (BILLS, PLAW, bill status XML) | bill number, yes/no, figure exact |
| H9 | Agency decisions and guidance | A fact stated only in one agency decision or guidance document (outcome, date, docket, figure) | the agency's own site, or govinfo | exact field |
| H7 | Case treatment | Has [Supreme Court case] been overruled, and if so by which case? | Constitution Annotated table of overruled decisions (congress.gov) | yes/no + case exact |

Our corpus now also holds federal and state bills and a large set of federal agency material (guidance, adjudications, rulemaking dockets).
It may be used to FIND candidate items (the frame), never as the gold: each gold is re-read from the official publisher and fingerprinted, and an item whose gold cannot be confirmed there is dropped before locking.
Recently loaded sets with known open repairs (struck bill text, snapshot retirements) are excluded from the frame until those repairs are closed.

Open decisions after sizing: which kinds survive, counts per kind, whether H5/H6 can be built without leaning on our own corpus as the gold.

## Sizing results and proposed plan (2026-11-30, awaiting owner approval)

Sizing notes: scratchpad r3/{ecfr,usc,state,cases,agency,bills}/SIZING.md (copy into build_r3/sizing/ before building).

| Kind | Verdict | Proposed count | Gold | Main risk and rule |
| --- | --- | --- | --- | --- |
| P. Past text (H1 + H2 merged) | build with limits | 100 (50 CFR, 50 USC) | GPO annual editions on govinfo (CFR and US Code), cross-checked against eCFR point-in-time for CFR | only ~0.7% of amendments are figure-only; diff annual editions, not per-date eCFR; figure must differ from today |
| H3. Which Public Law changed it | build | 150 | OLRC amendment notes, current USLM | exactly one Pub. L. in that (section, year); 1957 and later; drop "not executed" notes |
| H4. Which FR document changed it | build with limits | 100 | eCFR source note page matched to an FR document by page range (federalregister.gov) | ~20% of events usable; gold = FR document number, accept the citation of its first page |
| H5. Which act changed a state statute | build with limits | 120 (WA, MN, FL, 40 each) | state history line AND the session law itself | our data parsed the same line, so a second, independent confirmation is required; drop WA "Prior:" entries |
| H6. Register-only facts | build with limits | 120 (WA, VA, NY, MN) | the state register page | register-only fields (filing id, docket, hearing or comment dates), every gold re-read from the PDF page (two-column layouts), no private names, PA excluded |
| H7. Case overruled | build with limits | 120 (80 overruled, 40 controls) | GPO-CONAN-2022 table of overruled decisions (govinfo) | prompt says "as of June 30, 2022"; whole overrulings only; parse every row against the PDF (one row looked misread); controls checked for later overruling against official opinions, not our citator |
| H9. Agency decisions | build | 120 (MSPB 80, OLC 40) | mspb.gov and justice.gov PDFs | single-disposition decisions only; spread across years, post-2025 decisions reported separately (after training) |
| H8. Bills | dropped from this test | 0 | govinfo BILLSTATUS | answerable on one congress.gov page, so not hard to look up; kept for a future closed-book round |

Total about 930 questions, 30% secret, drawn with a fixed seed, no per-question filtering on any model's answers.
Run: closed book (3 askings, batch) and with each company's own web search (budget option chosen by the owner).

## Decisions after building (pre-lock)

- H9: MSPB disposition questions DROPPED as a question type (before any model saw them): of 60 single-disposition candidates, 54 were "affirm", because the Board almost always pairs vacate with remand (mixed, ineligible). A constant "affirm" would score 90%, so the type cannot measure knowledge. H9 target becomes 80: 40 MSPB date questions + 40 OLC (20 date, 20 addressee). MSPB manifests only reach 2022 to 2026 and the OLC frame is the bound volumes plus listing page 0 (deep pagination 403); post-2025 items are reported separately.
- H3: en dashes in official section numbers (e.g. 78u–2) are printed as hyphens in prompts; items about 2025 or later laws are reported separately.
- P_past: the prompts must name the editions by the publisher's own labels. US Code: "the United States Code, 2012 Edition, Supplement III, published by the Government Publishing Office (laws enacted through January 3, 2016)", not "the 2015 annual edition". CFR: add the title's revision date, "the Code of Federal Regulations, 2016 edition, revised as of January 1 / April 1 / July 1 / October 1, 2016" (titles 1-16 / 17-27 / 28-41 / 42-50). Applied at assembly, before the lock. Verify the GPO package's own revision date per title from the saved bytes, not from this rule of thumb.
- H7: CONTROLS DROPPED and the question reworded to "Which later decision of the Supreme Court of the United States overruled <case, cite, year>? Give its U.S. Reports citation." Reason: the CONAN table covers decisions the Court itself identified as overruled; a case absent from it is not proven never overruled (statutory or sub silentio overrulings), and no official source can certify a negative. Every remaining item is gold-backed by a table row. H7 target becomes 80 overruled items.
- H7: exclude any overruled case that the table's own introductory notes (pages before the table, footnotes 1 to 14) discuss as a special or counterintuitive attribution (e.g. Plessy v. Ferguson, listed as overruled by Bob Jones University, not Brown; Olmstead, overruled sub silentio). Rule is source-based, decided before any model answer.
- H6: built 180 candidates (WA, VA, NY, MN, 45 each), target 120 after the seeded draw. Fields by state follow what each register states as a fixed fact: no NY comment-deadline questions (NY gives a relative period, "60 days after publication") and no MN hearing questions (MN hearings are conditional on requests). NY prompts identify the filing by I.D. No. or Subject plus Proposed Action, because the register text has no reliable agency header. Filings naming petitioners or appellants are excluded, so no private name appears in a prompt or answer.
- H5: built 180 candidates (WA, MN, FL, 60 each, acts 2000 to 2022), target 120 after the seeded draw. Each gold is confirmed twice from saved bytes: the section's history line names exactly one regular-session act in that year, and that act's own text names the section next to an amending verb (123 pairs failed the second check and were dropped). Years with a special-session act are excluded. The WA frame is a seeded 450 of 2,785 chapters (site speed); MN and FL use their full tables of contents. Known residual risk: an act that only changes a cross-reference still counts as amending.
- H4: built 150 candidates (150 distinct FR documents, effective 2017 to 2024), target 100 after the seeded draw. A first run lost 92 candidates because the eCFR section endpoint served the later version for the day-before date; the rerun reads the part-level XML. Pre-lock check over all 150 from saved bytes: the cited FR page is absent from the section's source note (CITA) the day before and present on the event date, and the gold document's page range contains it. eCFR prints "Link to an amendment published at ..." notices before an amendment takes effect; those are not the source note and are ignored. Prompt example citation is 81 FR 22345 (not a gold).
