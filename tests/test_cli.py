import os
import subprocess
import sys

import pytest

from conftest import ROOT, sample_pdf
from elisa_data_adapter.cli import (
    CONSOLE_FLAG,
    DRY_RUN_FLAG,
    EXIT_ERROR,
    EXIT_OK,
    EXIT_USAGE,
    USAGE,
    main,
    parse_args,
    report_line,
    run,
)
from elisa_data_adapter.errors import ParseError
from elisa_data_adapter.models import LabResult, ReportKind
from elisa_data_adapter.service import Outcome, ReportOutcome

ENTRY_POINT = os.path.join(ROOT, "src", "launcher.py")

RESULT = LabResult(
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


def test_unquoted_path_arguments_are_joined_back_together():
    options = parse_args(["C:\\pdfs\\Alle", "Betriebe", "IB.pdf"])

    assert options == {"pdf_path": "C:\\pdfs\\Alle Betriebe IB.pdf", "dry_run": False}


def test_dry_run_flag_is_removed_from_the_path():
    options = parse_args([DRY_RUN_FLAG, "C:\\pdfs\\Alle", "Betriebe", "IB.pdf"])

    assert options == {"pdf_path": "C:\\pdfs\\Alle Betriebe IB.pdf", "dry_run": True}


def test_empty_command_line_has_no_options():
    assert parse_args([]) is None


def test_missing_path_prints_the_usage(capsys):
    assert main([]) == EXIT_USAGE
    assert capsys.readouterr().out.strip() == USAGE


def test_inserted_report_is_announced():
    outcome = ReportOutcome(Outcome.INSERTED, result=RESULT, position_lab=1)

    assert report_line(outcome) == (
        "New entry for 25-2022 - LabPos 1 created: "
        "IBV-BioChek Stall:1-2 24/03/2025 (30 samples) | "
        "row ('BelegKomplett', 'PositionLab', 'ErgebnissDatum', 'Labornummer', "
        "'Material', 'Kennzeichnung', 'Methode', 'Krankheit', 'Probenanzahl', "
        "'AnzahlPos', 'AnzahlNeg', 'na', 'Titer', 'cv') = "
        "('25-2022', 1, '24/03/2025', '9929', 'Serum', 'Stall:1-2', 'ELISA', "
        "'IBV-BioChek', 30, 30, 0, 0, 9334, 35)"
    )


def test_duplicate_report_is_announced():
    outcome = ReportOutcome(Outcome.DUPLICATE, result=RESULT, position_lab=1)

    assert report_line(outcome) == (
        "Entry already exists, Skipping: "
        "row ('BelegKomplett', 'PositionLab', 'ErgebnissDatum', 'Labornummer', "
        "'Material', 'Kennzeichnung', 'Methode', 'Krankheit', 'Probenanzahl', "
        "'AnzahlPos', 'AnzahlNeg', 'na', 'Titer', 'cv') = "
        "('25-2022', 1, '24/03/2025', '9929', 'Serum', 'Stall:1-2', 'ELISA', "
        "'IBV-BioChek', 30, 30, 0, 0, 9334, 35)"
    )


def test_failed_report_shows_the_parse_error():
    outcome = ReportOutcome(Outcome.FAILED, error=ParseError("Could not parse page."))

    assert report_line(outcome) == "Could not parse page."


def test_run_prints_one_line_per_report(repository, capsys):
    outcomes = run(sample_pdf("biochek"), repository)

    assert len(outcomes) == 1
    assert capsys.readouterr().out.splitlines() == [report_line(outcomes[0])]


def test_dry_run_reports_without_touching_the_database(capsys):
    assert main([DRY_RUN_FLAG, sample_pdf("biochek")]) == EXIT_OK
    assert "New entry for 25-2022 - LabPos 1 created:" in capsys.readouterr().out


def test_broken_document_exits_with_an_error(tmpdir, capsys):
    missing = str(tmpdir.join("nope.pdf"))

    assert main([DRY_RUN_FLAG, missing]) == EXIT_ERROR
    assert "Could not open" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["biochek", "idexx_titer_groups"])
def test_entry_point_runs_as_a_subprocess(name):
    completed = subprocess.run(
        [sys.executable, ENTRY_POINT, CONSOLE_FLAG, DRY_RUN_FLAG]
        + sample_pdf(name).split(" "),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    assert completed.returncode == EXIT_OK
    assert b"New entry for" in completed.stdout
    assert completed.stderr == b""
