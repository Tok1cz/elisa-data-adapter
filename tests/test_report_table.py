from elisa_data_adapter.errors import ParseError
from elisa_data_adapter.models import LabResult, ReportKind
from elisa_data_adapter.service import Outcome, ReportOutcome
from elisa_data_adapter.ui.report_table import (
    STATUS_FAILED,
    STATUS_INSERTED,
    STATUS_SKIPPED,
    build_table,
)

BIOCHEK = LabResult(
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

IDEXX_SMALL = LabResult(
    kind=ReportKind.IDEXX_SMALL_FONT,
    beleg_komplett="26-2022",
    ergebnis_datum="25/03/2025",
    kennzeichnung="Stall:3",
    krankheit="NDV",
    probenanzahl=10,
    pos=9,
    neg=1,
    sus=0,
)


def test_inserted_row_carries_its_status_and_column_values():
    table = build_table([ReportOutcome(Outcome.INSERTED, result=BIOCHEK, position_lab=1)])

    (row,) = table.rows
    assert row.status == STATUS_INSERTED
    assert row.values["BelegKomplett"] == "25-2022"
    assert row.values["PositionLab"] == "1"
    assert row.values["Titer"] == "9334"


def test_duplicate_becomes_a_skipped_row():
    table = build_table([ReportOutcome(Outcome.DUPLICATE, result=BIOCHEK, position_lab=2)])

    (row,) = table.rows
    assert row.status == STATUS_SKIPPED
    assert row.values["PositionLab"] == "2"


def test_failed_row_shows_the_error_and_has_no_values():
    outcome = ReportOutcome(Outcome.FAILED, error=ParseError("Could not parse page."))

    table = build_table([outcome])

    (row,) = table.rows
    assert row.status == STATUS_FAILED
    assert row.failed
    assert row.error == "Could not parse page."
    assert row.values == {}


def test_headers_are_the_union_of_present_columns_in_big_order():
    table = build_table(
        [
            ReportOutcome(Outcome.INSERTED, result=BIOCHEK, position_lab=1),
            ReportOutcome(Outcome.INSERTED, result=IDEXX_SMALL, position_lab=1),
        ]
    )

    assert table.headers[0] == "Status"
    # Titer/cv/Labornummer come from the BioChek row; AnzahlPos etc. are shared.
    assert table.headers == [
        "Status",
        "BelegKomplett",
        "PositionLab",
        "ErgebnissDatum",
        "Labornummer",
        "Material",
        "Kennzeichnung",
        "Methode",
        "Krankheit",
        "Probenanzahl",
        "AnzahlPos",
        "AnzahlNeg",
        "na",
        "Titer",
        "cv",
    ]


def test_small_only_run_omits_biochek_only_columns():
    table = build_table([ReportOutcome(Outcome.INSERTED, result=IDEXX_SMALL, position_lab=1)])

    assert "Titer" not in table.headers
    assert "Labornummer" not in table.headers


def test_summary_counts_each_status():
    table = build_table(
        [
            ReportOutcome(Outcome.INSERTED, result=BIOCHEK, position_lab=1),
            ReportOutcome(Outcome.DUPLICATE, result=BIOCHEK, position_lab=1),
            ReportOutcome(Outcome.FAILED, error=ParseError("bad")),
        ]
    )

    assert table.summary == "1 inserted · 1 skipped · 1 failed"
