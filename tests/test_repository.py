import datetime

from elisa_data_adapter.models import LAYOUT_BIG, LAYOUT_SMALL, LabResult, ReportKind
from elisa_data_adapter.repository import (
    RecordingRepository,
    insert_statement,
    select_statement,
)

TITER_RESULT = LabResult(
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

COUNT_RESULT = LabResult(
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


def test_select_statement_queries_by_document():
    assert select_statement(LAYOUT_SMALL) == (
        "SELECT BelegKomplett, PositionLab, ErgebnissDatum, Material, "
        "Kennzeichnung, Methode, Krankheit, Probenanzahl, AnzahlPos, "
        "AnzahlNeg, na FROM LaborbefundT WHERE BelegKomplett = ?"
    )


def test_insert_statement_uses_one_placeholder_per_column():
    statement = insert_statement(LAYOUT_BIG)

    assert statement.startswith("INSERT INTO LaborbefundT (BelegKomplett, PositionLab")
    assert statement.count("?") == len(LAYOUT_BIG.columns)


def test_row_places_the_lab_position_in_the_second_column():
    assert TITER_RESULT.row(3)[:3] == ("25-2022", 3, "24/03/2025")


def test_recording_repository_keeps_inserts_out_of_the_database():
    repository = RecordingRepository()

    repository.add(TITER_RESULT, 1)

    assert repository.inserted == [(TITER_RESULT, 1)]


def test_stored_rows_are_filtered_by_document():
    repository = RecordingRepository(stored=[(TITER_RESULT, 1), (COUNT_RESULT, 1)])

    rows = repository.rows_for(TITER_RESULT)

    assert len(rows) == 1
    assert rows[0][0] == "25-2022"


def test_stored_rows_follow_the_query_layout_and_use_real_dates():
    repository = RecordingRepository(stored=[(COUNT_RESULT, 2)])

    row = repository.rows_for(COUNT_RESULT)[0]

    assert len(row) == len(LAYOUT_SMALL.columns)
    assert row[LAYOUT_SMALL.index_of("position_lab")] == 2
    assert row[LAYOUT_SMALL.index_of("ergebnis_datum")] == datetime.datetime(
        2024, 9, 4
    )
