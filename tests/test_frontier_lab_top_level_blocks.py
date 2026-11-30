"""Pins how the A3 pinpoint items find a section's top-level lettered subsections. No network."""

from scripts.benchmarks.frontier_lab.make_items import top_level_blocks


def letters(plain: str) -> str:
    return "".join(letter for letter, _ in top_level_blocks(plain))


def test_a_nested_roman_item_stays_inside_its_subsection():
    # 20 C.F.R. 404.1520c shape (round-2 item A3_pinpoint-0298): "(i)" and "(v)" sit under "(c)".
    plain = "(a) A.\n(b) B.\n(c) C.\n(i) one.\n(v) five, under c.\n(d) D.\n"
    blocks = dict(top_level_blocks(plain))
    assert letters(plain) == "abcd"
    assert "five, under c." in blocks["c"]


def test_a_roman_item_after_the_last_letter_is_not_a_new_subsection():
    # Kan. Admin. Regs. 44-15-102 shape (A3_pinpoint-0723).
    assert letters("(a) A.\n(b) B.\n(c) C.\n(d) D.\n(i) nested.\n") == "abcd"


def test_a_real_ninth_subsection_is_kept():
    plain = "".join(f"({c}) Text {c}.\n" for c in "abcdefghij")
    assert letters(plain) == "abcdefghij"


def test_subsections_repealed_onto_one_line_leave_a_gap_that_is_allowed():
    # Alaska Stat. 28.35.030 shape: "(c) [Repealed.] (d) ..." runs (d) onto the line of (c).
    plain = (
        "(a) A.\n(b) B.\n(c) [Repealed.] (d) D.\n(e) E.\n(f) [Repealed.] (g) G.\n(h) H.\n(i) I.\n"
    )
    assert letters(plain) == "abcefhi"


def test_a_section_numbered_at_the_top_has_no_top_level_letters():
    # OAR 839-010-0140 shape (A3_pinpoint-0225): "(1) ... (a) (b) (c)", then "(2)".
    plain = "(1) The employee has:\n(a) Filed.\n(b) Testified.\n(c) Appeared.\n(2) Other.\n"
    assert top_level_blocks(plain) == []


def test_numbers_nested_under_letters_are_fine():
    assert letters("(a) A:\n(1) one.\n(2) two.\n(b) B.\n(c) C.\n") == "abc"
