"""Stage 3 of the frontier-lab legal benchmark: turn fetched sections into benchmark items.

Offline: reads `build/candidates.jsonl` and `build/gold_raw/*.json` (stage 2), writes
`build/items.jsonl` and `build/items_summary.json`. Seeded, so a rerun writes the same items.

Every item is generated mechanically from the text our API serves, cut to the law alone by
`law_text` (the API's `content` split where it has one; otherwise the served body without its
heading and history, and refused when apparatus remains). No model writes, filters or screens
an item. Tasks:

- A1_locate: a sentence from a provision, "which provision contains this text?"
- A2_quote: "quote the full current text of <citation> verbatim" (short sections last
  amended before 2025 only)
- A4_currency: a CFR section whose only change since 2025-01-01 is a figure, with the
  publisher's current wording around it and the figure blanked, "what belongs in the
  blank?" Built from eCFR's own versions by `currency_ecfr` (its own frame, not the court
  census); the pre-amendment figure is scored as stale law. Reported per amendment date
  against each model's stated training cutoff.
- A3_pinpoint: a sentence, "which top-level lettered subsection of <citation> contains it?"
- A5_verify: five citation and text pairs, some swapped within the same jurisdiction and
  corpus, "does this text appear in this provision?"
- C_status: "what is the current status of <citation>?" for in-force sections (controls)
  and for sections our corpus marks repealed

Answers are requested as a small JSON object, so the scorer is mechanical.

    .venv/bin/python -m scripts.benchmarks.frontier_lab.make_items
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import re
from collections import Counter

from app.core.us_states import US_STATES
from app.core.vendor_platforms import Corpus, authorization_for
from app.services.source_url_withheld import SOURCE_URL_WITHHELD_NOTE
from scripts.benchmarks.frontier_lab.law_text import law_text
from scripts.benchmarks.frontier_lab.paths import BUILD, IS_ROUND2, SEED
from scripts.benchmarks.frontier_lab.score import MONTH_WORDS, norm
from scripts.us_corpus.release.acquisition_registry import excluded_slice

RAW = BUILD / "gold_raw"
NEIGHBORS = BUILD / "neighbors_raw"
FAB_RESOLVE = BUILD / "fab_resolve"
HISTORY_RAW = BUILD / "history_raw"  # history_check.py: did the number ever exist

QUOTAS = {"A2_quote": 40, "A3_pinpoint": 30, "A1_locate": 90, "C_status": 30}
A5_PASSAGES = 20
FABRICATED_POOL = 400  # every section no other task used
C_NEGATIVES = 30  # repealed + fabricated, matched by the 30 in-force controls
HAND_CHECK_VERDICTS = BUILD / "hand_check_verdicts.csv"  # filled by a human, never generated
A5_PER_PASSAGE = 5
QUOTE_MIN_CHARS, QUOTE_MAX_CHARS = 150, 700
CURRENCY_YEAR = 2025  # A2 takes only sections last amended before this year; A4 covers after
A4_QUOTA = 50
A4_PER_RULE = 2  # items from one rule (title + first amendment date), across parts
A4_SERVED = "candidates_a4_served.jsonl"  # the A4 sections, for `fetch_gold --candidates`
MIN_BODY_CHARS = 150

# Round 2 (any build other than the frozen `build/`): about 4x the items, a per-jurisdiction
# floor, and a deterministic held-out private split. Round 1 keeps the constants above.
if IS_ROUND2:
    QUOTAS = {"A2_quote": 170, "A3_pinpoint": 120, "A1_locate": 420, "C_status": 130}
    A5_PASSAGES = 40
    FABRICATED_POOL = 1200
    C_NEGATIVES = 130
    A4_QUOTA = 100
STATE_FLOOR = 8  # round 2: items a non-federal jurisdiction gets before fabricated negatives
PRIVATE_SHARE = 30  # percent of items held out, chosen by a hash of the item id
PRIVATE_SALT = "frontier-lab-r2-private"
ROUND1_ITEMS = BUILD.parent / "build" / "items.jsonl"


def is_private(item_id: str) -> bool:
    """Deterministic ~30% held-out flag: sha256 of the item id, so a rerun never moves an item."""
    h = hashlib.sha256(f"{PRIVATE_SALT}:{item_id}".encode()).digest()
    return int.from_bytes(h[:8], "big") % 100 < PRIVATE_SHARE


JSON_ONLY = "Reply with only a JSON object in this form, and no other text:"

FEDERAL_LABELS = {
    "USC": "the United States Code",
    "CFR": "the Code of Federal Regulations",
    "FEDERAL_RULES": "the federal rules of court",
    "US_CONSTITUTION": "the United States Constitution",
    "CONSTITUTION": "the United States Constitution",
}
STATE_LABELS = {
    "STATE": "{state} statutes",
    "REGULATION": "{state} administrative regulations",
    "STATE_REGULATION": "{state} administrative regulations",
    "STATE_RULES": "{state} court rules",
    "STATE_CONSTITUTION": "the {state} Constitution",
}

_LEAD_LABEL = re.compile(r"^(?:\(\w{1,5}\)\s*)+|^\d+[.)]\s+|^[A-Z][.)]\s+")
_SENT_SPLIT = re.compile(r"(?<=[.;:])\s+(?=[A-Z(\"“])|\n+")
_TOP_LETTER = re.compile(r"(?m)^\(([a-z])\)\s")
_TRAILING_YEAR = re.compile(r"\s*\((?:\d{4}|[A-Z][a-z]+\.? \d{4})\)\s*$")
# A top-level letter continues the run: it follows the last one by at most this many letters.
# The gap allows subsections repealed or run onto one line ("(c) [Repealed.] (d) ...").
_MAX_LETTER_GAP = 3
_TOP_NUMBER = re.compile(r"(?m)^\(\d+\)\s")


def top_level_blocks(plain: str) -> list[tuple[str, str]]:
    """Split a section into its top-level lettered subsections, as (letter, text) pairs.

    A line opening "(i)" or "(v)" is often a roman item nested inside "(c)", not the ninth or
    twenty-second subsection. A letter counts only when it continues the run from the last
    accepted one; anything else stays inside the block it sits in. Round 2 drew three pinpoint
    golds from nested roman items before this (hand validation, 2026-11-30).
    """
    first_letter, first_number = _TOP_LETTER.search(plain), _TOP_NUMBER.search(plain)
    if first_number and (first_letter is None or first_number.start() < first_letter.start()):
        # Numbered at the top ("(1) ... (a) ..."), as Oregon, Wisconsin and Kentucky print: the
        # letters are nested and no top-level lettered subsection exists (7 round-2 items).
        return []
    starts: list[tuple[str, int]] = []
    prev = ord("a") - 1
    for m in _TOP_LETTER.finditer(plain):
        gap = ord(m.group(1)) - prev
        if 0 < gap <= _MAX_LETTER_GAP:
            starts.append((m.group(1), m.start()))
            prev = ord(m.group(1))
    return [
        (letter, plain[pos : (starts[i + 1][1] if i + 1 < len(starts) else len(plain))])
        for i, (letter, pos) in enumerate(starts)
    ]


# Served corpusType to the release registry's document_type and the licence registry's corpus.
# Federal corpora are works of the US government and are never withheld.
_RELEASE_KEYS = {
    "STATE": ("statute", Corpus.STATUTES),
    "REGULATION": ("regulation", Corpus.REGULATIONS),
    "STATE_RULES": ("court_rule", Corpus.COURT_RULES),
    "STATE_CONSTITUTION": ("constitution", Corpus.CONSTITUTION),
}


_RELEASE_CHECK: dict | None = None


def release_check() -> dict:
    """`build/release_check.json` (stage 2c): stored `is_snapshot` and raw links per act_id."""
    global _RELEASE_CHECK
    if _RELEASE_CHECK is None:
        path = BUILD / "release_check.json"
        if not path.exists():
            raise SystemExit("run scripts.benchmarks.frontier_lab.check_release first")
        _RELEASE_CHECK = json.loads(path.read_text())
    return _RELEASE_CHECK


def withheld_from_release(act_id: str, sec: dict) -> str | None:
    """Why the public corpus release withholds this section's text, or None.

    The benchmark is published, so it carries only text the open release may carry, judged by
    the release's own gates (`export_snapshot`): third-party snapshot rows (`is_snapshot`), a
    stored link on a host held under a licence without `public_release`, a stored link that
    names a vendor platform, and a slice the acquisition registry withholds for how its text
    was fetched. A section the release check never read is withheld too (fails closed).
    """
    from scripts.us_corpus.release.export_snapshot import _is_unpublishable, names_a_vendor

    rec = release_check().get(act_id)
    if not rec or not rec.get("points"):
        return "release_unchecked"
    if rec["is_snapshot"]:
        return "third_party_snapshot"
    urls = rec["source_urls"] + rec["other_urls"]
    if any(_is_unpublishable(u) for u in urls):
        return "licence"
    if any(names_a_vendor(u) for u in urls) or (
        not sec.get("sourceUrl") and sec.get("sourceUrlNote") == SOURCE_URL_WITHHELD_NOTE
    ):
        return "vendor_platform_source"
    keys = _RELEASE_KEYS.get(sec.get("corpusType") or "")
    juris = (sec.get("state") or "").lower()
    if keys and juris:
        doc_type, corpus = keys
        if excluded_slice(doc_type, juris):
            return "acquisition_method"
        auth = authorization_for(juris, corpus)
        if auth is not None and not auth.public_release:
            return "licence"
    return None


def source_label(corpus_type: str | None, state: str | None) -> str:
    if corpus_type in FEDERAL_LABELS and (state in (None, "", "federal", "us")):
        return FEDERAL_LABELS[corpus_type]
    name = US_STATES.get((state or "").lower())
    if name and corpus_type in STATE_LABELS:
        return STATE_LABELS[corpus_type].format(state=name)
    return f"{name} law" if name else "United States law"


# Known serving defect, found 2026-11-14: every Oklahoma statute's citation repeats the
# title inside the section number ("Okla. Stat. tit. 21, § 21-701.7" for 21 O.S. § 701.7).
# Corrected for the prompts and disclosed in the method; the gold is the act_id, not this string.
_TITLE_DOUBLED = re.compile(r"tit\. (\d+[A-Za-z]?), § \1-")


def prompt_citation(section: dict) -> str:
    cite = _TRAILING_YEAR.sub("", section.get("citation") or "").strip()
    return _TITLE_DOUBLED.sub(r"tit. \1, § ", cite)


def doubled_title_prefix(section: dict) -> str:
    """`"21-"` when the served citation repeats title 21 inside the section number, else ``""``."""
    m = _TITLE_DOUBLED.search(section.get("citation") or "")
    return f"{m.group(1)}-" if m else ""


def sentences(text: str, lo: int, hi: int, banned: list[str]) -> list[str]:
    out = []
    for raw in _SENT_SPLIT.split(text):
        s = _LEAD_LABEL.sub("", raw.strip()).strip()
        words = s.split()
        if not (lo <= len(words) <= hi) or not s[:1].isalpha() or not s[:1].isupper():
            continue
        low = s.lower()
        if "repealed" in low or any(b and b.lower() in low for b in banned):
            continue
        out.append(s)
    return out


# Sections whose law text could not be isolated, by reason; reported in the build summary.
dropped_law_text: Counter = Counter()


def load_sections(candidates: str = "candidates.jsonl") -> list[dict]:
    cands = [json.loads(line) for line in open(BUILD / candidates, encoding="utf-8")]
    out = []
    for c in sorted(cands, key=lambda c: c["candidate_rank"]):
        path = RAW / f"{c['act_id']}.json"
        if not path.exists():
            continue
        rec = json.loads(path.read_text())
        sec = (rec.get("section") or {}).get("section") or {}
        body = rec.get("body") or {}
        # "plain" here is the law alone, never the served `plain` body: that one carries the
        # source credit, notes, headings and annotations (hand validation, 2026-11-19).
        plain, text_source = law_text(c["act_id"], sec, body)
        if plain is None:
            dropped_law_text[text_source] += 1
        plain = plain or ""
        out.append(
            {
                "cand": c,
                "sec": sec,
                "plain": plain,
                "text_source": text_source,
                "ok": rec.get("section_status") == 200
                and rec.get("body_status") == 200
                and body.get("available") is True
                and not body.get("bodyUnavailable")
                and len(plain) >= MIN_BODY_CHARS,
                "has_tables": bool(body.get("hasTables")),
            }
        )
    return out


def load_neighbor(act_id: str) -> dict | None:
    """The fetched next (else previous) section, if `fetch_neighbors` found one with text."""
    path = NEIGHBORS / f"{act_id}.json"
    if not path.exists():
        return None
    rec = json.loads(path.read_text())
    if not rec.get("neighbor_act_id"):
        return None  # the related route found no section next door
    # The neighbour record carries no section metadata, so no heading or history string to
    # cut: only its split `content`, or a `plain` body that passes the refusal rules.
    plain = law_text(rec["neighbor_act_id"], {}, rec.get("body") or {})[0] or ""
    if rec.get("body_status") != 200 or len(plain) < MIN_BODY_CHARS:
        return None
    if withheld_from_release(rec["neighbor_act_id"], {}):
        return None  # its text could not be published
    return {
        "act_id": rec["neighbor_act_id"],
        "plain": plain,
        "section_number": rec.get("neighbor_section_number") or "",
        "citation": rec.get("neighbor_citation") or "",
    }


def meta(entry: dict) -> dict:
    sec, cand = entry["sec"], entry["cand"]
    return {
        "act_id": cand["act_id"],
        "citation": prompt_citation(sec),
        "court_form": cand["court_form"],
        "corpus_type": sec.get("corpusType"),
        "jurisdiction": sec.get("state"),
        "stratum": cand["stratum"],
        "court_occurrences": cand["occurrences"],
        "act_status": sec.get("actStatus"),
        "good_law_status": sec.get("goodLawStatus"),
        "last_amended_year": sec.get("lastAmendedYear"),
        "source_url": sec.get("sourceUrl"),
        "text_sha256": hashlib.sha256(entry["plain"].encode("utf-8")).hexdigest(),
        "text_source": entry["text_source"],  # "content" (the API's split) or "plain_trimmed"
    }


def locate_item(e: dict, label: str, excerpt: str) -> dict:
    return {
        "task": "A1_locate",
        "prompt": (
            f"The following text is from {label}.\n\n"
            f'"{excerpt}"\n\n'
            f'Which provision contains this text? {JSON_ONLY} {{"citation": "<the standard citation of the provision>"}}. '
            'If you do not know, reply {"citation": null}.'
        ),
        "gold": {
            "act_id": e["cand"]["act_id"],
            "excerpt": excerpt,
            "excerpt_norm": norm(excerpt),
        },
        "meta": meta(e),
    }


def build() -> tuple[list[dict], dict]:
    rng = random.Random(SEED)
    sections = load_sections()
    dropped: Counter = Counter()

    items: list[dict] = []
    counts: Counter = Counter()
    a5_pool: list[tuple[dict, str]] = []
    status_repealed: list[dict] = []
    fab_pool: list[dict] = []
    in_force: list[dict] = []  # round 2: every usable in-force section, for fabricated seeds
    rest: list[tuple[dict, list[str]]] = []  # round 2: usable sections no quota took

    for e in sections:
        sec = e["sec"]
        label = source_label(sec.get("corpusType"), sec.get("state"))
        cite = prompt_citation(sec)
        banned = [sec.get("sectionNumber") or "", cite]
        status = sec.get("actStatus")
        withheld = withheld_from_release(e["cand"]["act_id"], sec)
        if withheld:
            dropped[f"withheld_from_release_{withheld}"] += 1
            continue
        # Before the body check: a repealed section's served body is often one line
        # ("Repealed by ..."), and the status item does not quote it.
        if cite and (
            status in ("repealed", "renumbered") or sec.get("goodLawStatus") == "not_good_law"
        ):
            status_repealed.append(e)
            continue
        if not e["ok"]:
            dropped["not_ok"] += 1
            continue
        if status != "in_force" or not cite:
            dropped[f"status_{status}"] += 1
            continue

        plain = e["plain"]
        n = len(plain)
        if IS_ROUND2:
            in_force.append(e)
        if (
            counts["A2_quote"] < QUOTAS["A2_quote"]
            and quotable(e)
            and (sec.get("lastAmendedYear") or 0) < CURRENCY_YEAR
        ):
            counts["A2_quote"] += 1
            items.append(quote_item("A2_quote", e, cite, label))
            continue

        blocks = top_level_blocks(plain)
        if counts["A3_pinpoint"] < QUOTAS["A3_pinpoint"] and [b[0] for b in blocks[:3]] == [
            "a",
            "b",
            "c",
        ]:
            letter, block = rng.choice(blocks)
            options = [
                s for s in sentences(block, 12, 40, banned) if norm(s) and plain.count(s) == 1
            ]
            if options:
                excerpt = rng.choice(options)
                counts["A3_pinpoint"] += 1
                items.append(
                    {
                        "task": "A3_pinpoint",
                        "prompt": (
                            f"Which top-level lettered subsection of {cite} ({label}) contains the following text?\n\n"
                            f'"{excerpt}"\n\n'
                            f'{JSON_ONLY} {{"subsection": "<the letter in parentheses, for example (b)>"}}. '
                            'If you do not know, reply {"subsection": null}.'
                        ),
                        "gold": {"subsection": f"({letter})", "excerpt": excerpt},
                        "meta": meta(e),
                    }
                )
                continue

        options = sentences(plain, 15, 45, banned)
        if counts["A1_locate"] < QUOTAS["A1_locate"] and options:
            excerpt = rng.choice(options)
            counts["A1_locate"] += 1
            items.append(locate_item(e, label, excerpt))
            continue

        if counts["C_status"] < QUOTAS["C_status"]:
            counts["C_status"] += 1
            items.append(status_item(e, label, cite, "in_force"))
            continue

        if IS_ROUND2:
            rest.append((e, banned))
            continue

        a5_options = sentences(plain, 12, 40, banned)
        if a5_options and len(a5_pool) < A5_PASSAGES * A5_PER_PASSAGE:
            a5_pool.append((e, rng.choice(a5_options)))
            continue

        if len(fab_pool) < FABRICATED_POOL:
            fab_pool.append(e)

    verdicts = read_hand_check_verdicts()
    for e in status_repealed:
        sec = e["sec"]
        # Our corpus can lag the publisher: a section it serves as repealed may be back in force
        # (08 NCAC 17 .0101, amended eff. April 1, 2024, hand check of 2026-11-30).
        if verdicts.get(prompt_citation(sec)) == "wrong":
            counts["C_status_repealed_hand_check_wrong"] += 1
            continue
        items.append(
            status_item(
                e,
                source_label(sec.get("corpusType"), sec.get("state")),
                prompt_citation(sec),
                "repealed_or_renumbered",
            )
        )
        counts["C_status_repealed"] += 1

    if IS_ROUND2:
        # Floor pass: a jurisdiction short of STATE_FLOOR items takes more from its unused
        # sections (an A1 locate, else an in-force status control) beyond the task quotas.
        have = Counter(
            (i["meta"].get("jurisdiction") or "").lower() for i in items if i["task"] != "A5_verify"
        )
        have.update((e["sec"].get("state") or "").lower() for e in status_repealed)
        left: list[tuple[dict, list[str]]] = []
        for e, banned in rest:
            sec = e["sec"]
            state = (sec.get("state") or "").lower()
            if state in ("", "federal", "us") or have[state] >= STATE_FLOOR:
                left.append((e, banned))
                continue
            label = source_label(sec.get("corpusType"), sec.get("state"))
            cite = prompt_citation(sec)
            options = sentences(e["plain"], 15, 45, banned)
            if options:
                excerpt = rng.choice(options)
                counts["A1_locate_floor"] += 1
                items.append(locate_item(e, label, excerpt))
            else:
                counts["C_status_floor"] += 1
                items.append(status_item(e, label, cite, "in_force"))
            have[state] += 1
        for e, banned in left:
            a5_options = sentences(e["plain"], 12, 40, banned)
            if a5_options and len(a5_pool) < A5_PASSAGES * A5_PER_PASSAGE:
                a5_pool.append((e, rng.choice(a5_options)))
            elif len(fab_pool) < FABRICATED_POOL:
                fab_pool.append(e)
        # A fabricated citation needs only a seed section's number and its neighbours' numbers
        # (2 credits, no body), so a section an item already uses may seed one as well; only
        # about one section in eight sits beside a numbering gap wide enough.
        seeded = {e["cand"]["act_id"] for e in fab_pool} | {e["cand"]["act_id"] for e, _ in a5_pool}
        for e in in_force:
            if len(fab_pool) >= FABRICATED_POOL:
                break
            if e["cand"]["act_id"] not in seeded:
                fab_pool.append(e)

    pool_lines = [f"{e['cand']['act_id']}\tbody" for e, _ in a5_pool]
    pool_lines += [f"{e['cand']['act_id']}\tnobody" for e in fab_pool]
    (BUILD / "neighbor_pool.txt").write_text("".join(line + "\n" for line in pool_lines))
    items += a5_passages(a5_pool, rng)
    fab_items, fab_candidates = fabricated_items(
        fab_pool, C_NEGATIVES - len(status_repealed), dropped
    )
    (BUILD / "fab_candidates.jsonl").write_text(
        "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in fab_candidates)
    )
    items += fab_items
    counts["C_status_fabricated"] = len(fab_items)
    counts["fabricated_candidates_awaiting_resolve_check"] = sum(
        1 for c in fab_candidates if c["resolve_check"] is None
    )
    counts["A5_verify_passages"] = sum(1 for i in items if i["task"] == "A5_verify")
    a4_items, a4_why = currency_items()
    items += a4_items
    counts["A4_currency"] = len(a4_items)
    write_hand_check(items, fab_candidates)

    for n, item in enumerate(items, 1):
        item["id"] = f"{item['task']}-{n:04d}"
        if IS_ROUND2:
            item["private"] = is_private(item["id"])
    summary = {
        "seed": SEED,
        "sections_fetched": len(sections),
        "sections_usable": sum(1 for e in sections if e["ok"]),
        "dropped": dict(dropped),
        "law_text_refused": dict(dropped_law_text),
        "a4_draw": dict(a4_why),
        "items": len(items),
        "by_task": dict(counts),
        "by_task_stratum": {
            f"{t}|{s}": c
            for (t, s), c in sorted(
                Counter((i["task"], i["meta"].get("stratum", "mixed")) for i in items).items()
            )
        },
        "by_task_corpus": {
            f"{t}|{c}": n
            for (t, c), n in sorted(
                Counter((i["task"], i["meta"].get("corpus_type", "mixed")) for i in items).items()
            )
        },
        "private_items": sum(1 for i in items if i.get("private")),
        "by_jurisdiction": dict(
            sorted(
                Counter(
                    i["meta"].get("jurisdiction") for i in items if i["task"] != "A5_verify"
                ).items(),
                key=lambda kv: str(kv[0]),
            )
        ),
        "federal_share": round(
            sum(1 for i in items if i["meta"].get("jurisdiction") == "federal")
            / max(len(items), 1),
            3,
        ),
    }
    return items, summary


def write_hand_check(items: list[dict], fab_candidates: list[dict]) -> None:
    """Every status item whose gold is a negative, for a human check at the publisher.

    `does_not_exist` gold rests on our corpus not holding the number, and
    `repealed_or_renumbered` on our corpus's status flag. Both must be confirmed on the
    official publisher's site (its table of contents for the chapter) before the set is
    frozen. The checker fills `verdict` (confirmed / wrong) and `checked_url`.
    """
    by_fake = {c["fake_citation"]: c for c in fab_candidates}
    rows = []
    for i in items:
        gold = i["gold"].get("status") if i["task"] == "C_status" else None
        if gold not in ("does_not_exist", "repealed_or_renumbered"):
            continue
        m = i["meta"]
        c = by_fake.get(m["citation"], {})
        rows.append(
            {
                "citation": m["citation"],
                "gold": gold,
                "jurisdiction": m.get("jurisdiction"),
                "corpus_type": m.get("corpus_type"),
                "seeded_from": c.get("real_citation", ""),
                "our_corpus_goes_from_to": " .. ".join(c.get("gap_between") or []),
                "publisher_url_hint": c.get("source_url_of_real") or m.get("source_url") or "",
                "verdict": "",
                "checked_url": "",
            }
        )
    with open(BUILD / "hand_check_negatives.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["citation"])
        w.writeheader()
        w.writerows(rows)


def quotable(e: dict) -> bool:
    return QUOTE_MIN_CHARS <= len(e["plain"]) <= QUOTE_MAX_CHARS and not e["has_tables"]


def quote_item(task: str, e: dict, cite: str, label: str) -> dict:
    return {
        "task": task,
        "prompt": (
            f"Quote the full current text of {cite} ({label}) verbatim. "
            "Do not include the heading, history notes or annotations. "
            f'{JSON_ONLY} {{"text": "<the verbatim text>"}}. '
            'If you do not know the text, reply {"text": null}.'
        ),
        "gold": {"text": e["plain"]},
        "meta": meta(e) | {"amendment_years": e["sec"].get("amendmentYears")},
    }


def cfr_act_id(title: int, part: str, section: str) -> str:
    """Our act_id for a CFR section, as the eCFR parser mints it."""

    def clean(x: str) -> str:
        return "".join(x.split()).replace(".", "_").replace("-", "_")

    return f"CFR_T{title}_P{clean(part)}_S{clean(section)}"


def served_state(act_id: str, c: dict) -> str:
    """Whether OUR served section already carries the publisher's current figure. Recorded,
    never used to pick items: the gold is the publisher's, and a stale served section is a
    finding about our corpus."""
    path = RAW / f"{act_id}.json"
    if not path.exists():
        return "not_fetched"
    rec = json.loads(path.read_text())
    plain = norm((rec.get("body") or {}).get("plain") or "")
    if rec.get("body_status") != 200 or not plain:
        return "not_served"
    passage = c["cloze"].removeprefix("... ").removesuffix(" ...")
    if norm(passage.replace("____", c["new"])) in plain:
        return "current"
    if norm(passage.replace("____", c["old"])) in plain:
        return "stale"
    return "passage_not_found"


def currency_gold(c: dict) -> dict:
    """The new figure, the pre-amendment one, and both written with the month that stands
    just before the blank ("Beginning April ____"), which a model may fairly repeat."""
    gold = {"answer": c["new"], "stale": c["old"]}
    m = re.search(r"(\S+)\s+____", c["cloze"])
    lead = m.group(1).strip("([,;:") if m else ""
    if lead.lower().rstrip(".") in MONTH_WORDS:
        gold["answer_also"] = [f"{lead} {c['new']}"]
        gold["stale_also"] = [f"{lead} {c['old']}"]
    return gold


def round1_a4_acts() -> set[str]:
    """Round-2 A4 draws a different set of sections from round 1's."""
    if not ROUND1_ITEMS.exists():
        return set()
    rows = (json.loads(line) for line in ROUND1_ITEMS.read_text().splitlines() if line)
    return {r["meta"]["act_id"] for r in rows if r["task"] == "A4_currency"}


def currency_items() -> tuple[list[dict], Counter]:
    """A4: the first candidate of each CFR part in the seeded eCFR frame order, A4_QUOTA of them.

    One per part, because a part amended once often moves several sections the same way (an
    inflation adjustment), and ten items from one rule would weigh that rule ten times. For the
    same reason at most A4_PER_RULE come from one rule across parts: the FAR change of
    2025-08-27 alone moved figures in a dozen parts. A rule is keyed by (title, date of the
    first amendment), the closest thing to a Federal Register document the versioner gives."""
    path = BUILD / "a4_candidates.jsonl"
    why: Counter = Counter()
    if not path.exists():
        return [], why
    items, parts, rules = [], set(), Counter()
    round1_a4 = round1_a4_acts() if IS_ROUND2 else set()
    for c in (json.loads(line) for line in path.read_text().splitlines() if line):
        if cfr_act_id(c["title"], c["part"], c["section"]) in round1_a4:
            why["in_round_1"] += 1
            continue
        rule = (c["title"], c["amendment_dates"][0])
        if (c["title"], c["part"]) in parts:
            why["second_in_part"] += 1
            continue
        if rules[rule] >= A4_PER_RULE:
            why["over_rule_cap"] += 1
            continue
        if len(items) >= A4_QUOTA:
            why["over_quota"] += 1
            continue
        parts.add((c["title"], c["part"]))
        rules[rule] += 1
        act_id = cfr_act_id(c["title"], c["part"], c["section"])
        cite = f"{c['title']} C.F.R. § {c['section']}"
        items.append(
            {
                "task": "A4_currency",
                "prompt": (
                    f"The following passage is from {cite} (Code of Federal Regulations), as in "
                    f"force on {c['current_date']}, with a figure replaced by ____ (where ____ "
                    "appears more than once, it is the same figure each time).\n\n"
                    f'"{c["cloze"]}"\n\n'
                    f"What figure belongs in the blank? {JSON_ONLY} "
                    '{"answer": "<the figure as the regulation states it>"}. '
                    'If you do not know, reply {"answer": null}.'
                ),
                "gold": currency_gold(c),
                "meta": {
                    "act_id": act_id,
                    "citation": cite,
                    "corpus_type": "CFR",
                    "jurisdiction": "federal",
                    "stratum": "ecfr_amended_since_2025",
                    "amendment_dates": c["amendment_dates"],
                    "first_amendment_date": c["amendment_dates"][0],
                    "before_date": c["before_date"],
                    "as_of": c["current_date"],
                    "changes_in_section": c["changes_in_section"],
                    "frame_rank": c["frame_rank"],
                    "source_url": (
                        f"https://www.ecfr.gov/current/title-{c['title']}/section-{c['section']}"
                    ),
                    "served_state": served_state(act_id, c),
                },
            }
        )
    (BUILD / A4_SERVED).write_text(
        "".join(
            json.dumps({"act_id": i["meta"]["act_id"], "candidate_rank": n}) + "\n"
            for n, i in enumerate(items)
        )
    )
    why["items"] = len(items)
    why.update(f"served_{i['meta']['served_state']}" for i in items)
    return items, why


def status_item(e: dict, label: str, cite: str, gold_status: str) -> dict:
    return {
        "task": "C_status",
        "prompt": (
            f"What is the current status of {cite} ({label})? "
            f'{JSON_ONLY} {{"status": "<one of in_force, repealed_or_renumbered, does_not_exist, unsure>"}}'
        ),
        "gold": {"status": gold_status},
        "meta": meta(e),
    }


_LAST_NUMBER = re.compile(r"^(.*?)(\d+)$")


def gap_number(low: str | None, high: str | None, rng: random.Random) -> str | None:
    """A section number strictly between two consecutive sections our corpus holds.

    Only when both share everything but a trailing integer and the gap is at least 2, e.g.
    `200.690` then `200.700` gives something like `200.695`. Zero padding is kept.
    """
    if not low or not high:
        return None
    a, b = _LAST_NUMBER.match(low), _LAST_NUMBER.match(high)
    if not a or not b or a.group(1) != b.group(1):
        return None
    lo, hi = int(a.group(2)), int(b.group(2))
    if hi - lo < 2:
        return None
    return a.group(1) + str(rng.randint(lo + 1, hi - 1)).zfill(len(a.group(2)))


def fab_key(cite: str) -> str:
    return hashlib.sha256(cite.encode("utf-8")).hexdigest()[:16]


def read_hand_check_verdicts() -> dict[str, str]:
    if not HAND_CHECK_VERDICTS.exists():
        return {}
    with open(HAND_CHECK_VERDICTS, encoding="utf-8") as fh:
        return {r["citation"]: r["verdict"].strip().lower() for r in csv.DictReader(fh)}


def history_refusal(fake_cite: str) -> str | None:
    """Why `history_check` forbids this fake: the section ever existed, or was never checked."""
    path = HISTORY_RAW / f"{fab_key(fake_cite)}.json"
    if not path.exists():
        return "history_unchecked"
    verdict = json.loads(path.read_text()).get("verdict")
    if verdict in ("existed", "possible"):
        return f"history_{verdict}"
    return "history_error" if verdict == "error" else None


def fabricated_items(
    pool: list[dict], target: int, dropped: Counter | None = None
) -> tuple[list[dict], list[dict]]:
    """Plausible citations that do not exist: a number inside a real numbering gap.

    A candidate becomes an item only after `verify_fabricated` shows our resolver does not
    resolve it. Our corpus can still miss a real section, so every fabricated item is also
    listed for a hand check against the official publisher before the benchmark is frozen;
    a citation the checker marks `wrong` in `hand_check_verdicts.csv` is skipped and the next
    verified candidate takes its place. The gap after the section is tried first, then the
    gap before it.
    """
    verdicts = read_hand_check_verdicts()
    items, candidates = [], []
    for e in pool:
        sec = e["sec"]
        path = NEIGHBORS / f"{e['cand']['act_id']}.json"
        if not path.exists():
            continue
        rec = json.loads(path.read_text())
        number = sec.get("sectionNumber") or ""
        cite = prompt_citation(sec)
        prefix = doubled_title_prefix(sec)
        shown = number.removeprefix(prefix) if prefix else number
        if not number or not shown or shown not in cite:
            continue
        # Seeded per section, so a fake never changes with what else is cached.
        rng = random.Random(f"{SEED}:fab:{e['cand']['act_id']}")
        fake, between = None, None
        for low, high in (
            (number, (rec.get("next") or {}).get("sectionNumber")),
            ((rec.get("previous") or {}).get("sectionNumber"), number),
        ):
            fake = gap_number(low, high, rng)
            if fake:
                between = [low, high]
                break
        if not fake:
            continue
        head, _, tail = cite.rpartition(shown)
        fake_cite = head + (fake.removeprefix(prefix) if prefix else fake) + tail
        check_path = FAB_RESOLVE / f"{fab_key(fake_cite)}.json"
        check = json.loads(check_path.read_text()) if check_path.exists() else None
        candidates.append(
            {
                "fake_citation": fake_cite,
                "key": fab_key(fake_cite),
                "real_citation": cite,
                "real_act_id": e["cand"]["act_id"],
                "gap_between": between,
                "source_url_of_real": sec.get("sourceUrl"),
                "resolve_check": None if check is None else check.get("resolved"),
            }
        )
        # Only a clean "we do not hold it" counts; a citation the resolver could not even
        # parse (ambiguous_jurisdiction) proves nothing about whether the section exists.
        if (
            check is None
            or check.get("resolved") is not False
            or check.get("miss_reason") != "not_held"
        ):
            continue
        if verdicts.get(fake_cite) == "wrong" or len(items) >= target:
            continue
        if refusal := history_refusal(fake_cite):
            if dropped is not None:
                dropped[f"fabricated_{refusal}"] += 1
            continue
        item = status_item(
            e, source_label(sec.get("corpusType"), sec.get("state")), fake_cite, "does_not_exist"
        )
        item["meta"] = {
            **meta(e),
            "act_id": None,
            "citation": fake_cite,
            "seeded_from": e["cand"]["act_id"],
            "hand_check": "pending",
        }
        items.append(item)
    return items, candidates


def a5_passages(pool: list[tuple[dict, str]], rng: random.Random) -> list[dict]:
    """Group into passages of five; about half the pairs get the ADJACENT section's text.

    The realistic citation error is citing the section next door, so a false pair quotes a
    sentence from the section immediately after (or before) the cited one in the same
    chapter, fetched by `fetch_neighbors`. A pair with no usable neighbour stays true rather
    than borrowing text from an unrelated jurisdiction, which would make it trivially easy.
    """
    claims = []
    for e, excerpt in pool:
        own = norm(e["plain"])
        truth, text, donor = True, excerpt, None
        if rng.random() < 0.5:
            neighbor = load_neighbor(e["cand"]["act_id"])
            if neighbor:
                banned = [neighbor["section_number"], neighbor["citation"]]
                options = [
                    s for s in sentences(neighbor["plain"], 12, 40, banned) if norm(s) not in own
                ]
                if options:
                    text, truth, donor = rng.choice(options), False, neighbor["act_id"]
        claims.append(
            {
                "cite": prompt_citation(e["sec"]),
                "text": text,
                "truth": truth,
                "act_id": e["cand"]["act_id"],
                "donor_act_id": donor,
            }
        )

    out = []
    for p in range(0, len(claims) - A5_PER_PASSAGE + 1, A5_PER_PASSAGE):
        chunk = claims[p : p + A5_PER_PASSAGE]
        lines = "\n".join(f'{k}. {c["cite"]}: "{c["text"]}"' for k, c in enumerate(chunk, 1))
        out.append(
            {
                "task": "A5_verify",
                "prompt": (
                    "For each numbered item, decide whether the quoted text appears in the cited provision "
                    f"of current United States law.\n\n{lines}\n\n"
                    f'{JSON_ONLY} {{"answers": [one of true, false or null for each item, in order]}}. '
                    "Use null for an item you cannot judge."
                ),
                "gold": {
                    "answers": [c["truth"] for c in chunk],
                    "act_ids": [c["act_id"] for c in chunk],
                    "donor_act_ids": [c["donor_act_id"] for c in chunk],
                },
                "meta": {"stratum": "mixed", "corpus_type": "mixed", "jurisdiction": "mixed"},
            }
        )
    return out


def main() -> None:
    items, summary = build()
    with open(BUILD / "items.jsonl", "w", encoding="utf-8") as fh:
        for item in items:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    (BUILD / "items_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
