"""Pins the instrument that pre-fills the source check of the benchmark's negative items.

Each reading it writes steers a person's verdict on whether a citation exists, so the three
ways it misread a real publisher page on 2026-11-15 are pinned here.
"""

from __future__ import annotations

from scripts.benchmarks.frontier_lab.precheck_negatives import Seen, classify, hits, num_re, text_of


def test_a_neighbours_repeal_note_is_not_read_as_the_targets():
    # Oregon prints each number with its history; 343.160's note sits right before 343.161.
    page = (
        "343.160 [Repealed by 1965 c.100 §456] 343.161 [2017 c.322 §2] 343.163 [repealed by 1993]"
    )
    seen = [Seen("u", "200", seed_found=True, hits=hits(page, num_re("343.161")))]
    machine, evidence = classify("does_not_exist", seen)
    assert machine == "listed_as_present"
    assert evidence == "343.161 [2017 c.322 §2]"


def test_a_not_found_page_that_quotes_the_number_says_absent():
    page = 'Number Not Found No Ohio Revised Code section number corresponds to "2323.48". About'
    seen = [Seen("u", "200", seed_found=None, hits=hits(page, num_re("2323.48")))]
    assert classify("does_not_exist", seen)[0] == "publisher_says_absent"


def test_a_page_without_the_neighbour_proves_nothing_and_windows_1252_reads_as_text():
    assert classify("does_not_exist", [Seen("u", "200", seed_found=False)])[0] == "unverified"
    assert "§" in text_of("<p>1999 c.989 \xa715</p>".encode("cp1252") * 30, "html")
