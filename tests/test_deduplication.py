import datetime

from elisa_data_adapter.deduplication import (
    DUPLICATE_POSITION_LAB,
    decide,
    is_duplicate,
    next_position_lab,
)
from elisa_data_adapter.models import LAYOUT_BIG, LAYOUT_SMALL, LabResult, ReportKind

BIOCHEK_RESULT = LabResult(
    kind=ReportKind.BIOCHEK,
    beleg_komplett="25-2022",
    ergebnis_datum="24/03/2025",
    labor_nummer="9929",
    kennzeichnung="Stall:1-2",
    krankheit="IBV-BioChek",
    probenanzahl=30,
    pos=30,
    neg=0,
    sus=0,
    titer=9334,
    cv=35,
)

SMALL_FONT_RESULT = LabResult(
    kind=ReportKind.IDEXX_SMALL_FONT,
    beleg_komplett="24-6182",
    ergebnis_datum="04/09/2024",
    kennzeichnung="Stall 1-4",
    krankheit="AI-IDEXX",
    probenanzahl=40,
    pos=0,
    neg=40,
    sus=0,
)


def stored_row(result, position_lab):
    row = list(result.row(position_lab))
    index = result.query_layout.index_of("ergebnis_datum")
    row[index] = datetime.datetime.strptime(result.ergebnis_datum, "%d/%m/%Y")
    return tuple(row)


def test_identical_titer_row_is_a_duplicate():
    assert is_duplicate(BIOCHEK_RESULT, stored_row(BIOCHEK_RESULT, 1))


def test_differing_titer_is_not_a_duplicate():
    row = list(stored_row(BIOCHEK_RESULT, 1))
    row[BIOCHEK_RESULT.query_layout.index_of("titer")] = 1234

    assert not is_duplicate(BIOCHEK_RESULT, tuple(row))


def test_counted_results_match_on_a_disease_substring():
    row = list(stored_row(SMALL_FONT_RESULT, 1))
    row[SMALL_FONT_RESULT.query_layout.index_of("krankheit")] = "AI-IDEXX und mehr"

    assert is_duplicate(SMALL_FONT_RESULT, tuple(row))


def test_differing_sample_count_is_not_a_duplicate():
    row = list(stored_row(SMALL_FONT_RESULT, 1))
    row[SMALL_FONT_RESULT.query_layout.index_of("probenanzahl")] = 20

    assert not is_duplicate(SMALL_FONT_RESULT, tuple(row))


def test_first_position_lab_is_one():
    assert next_position_lab(LAYOUT_BIG, []) == 1


def test_position_lab_continues_after_the_highest_stored_one():
    rows = [stored_row(BIOCHEK_RESULT, 1), stored_row(BIOCHEK_RESULT, 3)]

    assert next_position_lab(LAYOUT_BIG, rows) == 4


def test_positions_of_unrelated_entries_are_ignored():
    rows = [stored_row(SMALL_FONT_RESULT, 2), stored_row(SMALL_FONT_RESULT, 101)]

    assert next_position_lab(LAYOUT_SMALL, rows) == 3


def test_duplicates_are_marked_and_not_positioned():
    decision = decide(BIOCHEK_RESULT, [stored_row(BIOCHEK_RESULT, 1)])

    assert decision.is_duplicate
    assert decision.position_lab == DUPLICATE_POSITION_LAB


def test_new_results_get_the_next_free_position():
    other = stored_row(BIOCHEK_RESULT, 1)
    row = list(other)
    row[BIOCHEK_RESULT.query_layout.index_of("titer")] = 1234

    decision = decide(BIOCHEK_RESULT, [tuple(row)])

    assert not decision.is_duplicate
    assert decision.position_lab == 2
