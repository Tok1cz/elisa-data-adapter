import pytest

from conftest import sample_pdf
from elisa_data_adapter.errors import DocumentError
from elisa_data_adapter.models import ReportKind
from elisa_data_adapter.repository import RecordingRepository
from elisa_data_adapter.service import Outcome, read_document

EXPECTED = {
    "biochek": [
        (
            "25-2022",
            "24/03/2025",
            "9929",
            "Serum",
            "Stall:1-2",
            "ELISA",
            "IBV-BioChek",
            30,
            30,
            0,
            0,
            9334,
            35,
        )
    ],
    "biochek_multi_flock": [
        (
            "24-9320",
            "20/03/2025",
            "9926",
            "Serum",
            "DE07/700",
            "ELISA",
            "IBD-BioChek",
            10,
            7077,
            32,
        ),
        (
            "24-9320",
            "20/03/2025",
            "9926",
            "Serum",
            "DE13/015",
            "ELISA",
            "IBD-BioChek",
            10,
            7424,
            24,
        ),
    ],
    "idexx_small_font": [
        (
            "24-6182",
            "04/09/2024",
            "Serum",
            "Stall 1-4",
            "ELISA",
            "AI-IDEXX",
            40,
            0,
            40,
            0,
        )
    ],
    "idexx_big_font": [
        ("51/23", "10/01/2023", "Serum", "Stall 1-7", "ELISA", "AI-IDEXX", 30, 0, 30, 0),
        (
            "123/23",
            "10/01/2023",
            "Serum",
            "Stall 1-5",
            "ELISA",
            "AI-IDEXX",
            30,
            0,
            30,
            0,
        ),
        (
            "10001/22",
            "10/01/2023",
            "Serum",
            "Stall 3-5",
            "ELISA",
            "AI-IDEXX",
            18,
            0,
            18,
            0,
        ),
        (
            "10000/22",
            "10/01/2023",
            "Serum",
            "Stall 1-2",
            "ELISA",
            "AI-IDEXX",
            12,
            0,
            12,
            0,
        ),
    ],
}

KINDS = {
    "biochek": ReportKind.BIOCHEK,
    "biochek_multi_flock": ReportKind.BIOCHEK_MULTI_FLOCK,
    "idexx_small_font": ReportKind.IDEXX_SMALL_FONT,
    "idexx_big_font": ReportKind.IDEXX_BIG_FONT,
}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_documents_are_parsed_and_inserted(name, repository):
    outcomes = list(read_document(sample_pdf(name), repository))

    assert [outcome.outcome for outcome in outcomes] == [Outcome.INSERTED] * len(
        EXPECTED[name]
    )
    assert [outcome.result.values() for outcome in outcomes] == EXPECTED[name]
    assert [outcome.result.kind for outcome in outcomes] == [KINDS[name]] * len(
        EXPECTED[name]
    )


def test_reports_of_one_document_get_consecutive_lab_positions(repository):
    outcomes = list(read_document(sample_pdf("idexx_big_font"), repository))

    assert [outcome.position_lab for outcome in outcomes] == [1, 1, 1, 1]


def test_titer_group_document_yields_one_result_per_page(repository):
    outcomes = list(read_document(sample_pdf("idexx_titer_groups"), repository))

    assert len(outcomes) == 18
    assert all(outcome.inserted for outcome in outcomes)
    assert outcomes[0].result.values() == (
        "4730/19",
        "25/07/2019",
        None,
        "Serum",
        "Stall:5",
        "ELISA",
        "APV-IDEXX",
        7,
        None,
        None,
        None,
        11016,
        60,
    )
    assert [outcome.position_lab for outcome in outcomes[:5]] == [1, 2, 3, 4, 5]


def test_biochek_reports_running_across_page_breaks_are_all_read(repository):
    # Report 2 starts mid-page and report 3's header is split over two pages.
    outcomes = list(read_document(sample_pdf("biochek_continuous"), repository))

    assert [outcome.outcome for outcome in outcomes] == [Outcome.INSERTED] * 3
    assert [outcome.result.values() for outcome in outcomes] == [
        ("26-0001", "30/11/2026", "686", "Serum", "Stall:1-2", "ELISA",
         "MG-BioChek", 6, 0, 6, 0, 51, 147),
        ("26-0001", "30/11/2026", "686", "Serum", "Stall:1-2", "ELISA",
         "MS-BioChek", 4, 0, 4, 0, 8, 112),
        ("26-0001", "30/11/2026", "687", "Serum", "Stall:3", "ELISA",
         "IBV-BioChek", 3, 3, 0, 0, 14276, 37),
    ]
    assert [outcome.position_lab for outcome in outcomes] == [1, 2, 3]


def test_progress_reaches_the_end_of_a_continuous_biochek_document(repository):
    calls = []

    list(read_document(
        sample_pdf("biochek_continuous"),
        repository,
        lambda done, total: calls.append((done, total)),
    ))

    assert calls[-1] == (3, 3)


def test_continuation_pages_belong_to_the_preceding_report(repository):
    outcomes = list(read_document(sample_pdf("idexx_small_font"), repository))

    assert len(outcomes) == 1


def test_known_results_are_reported_as_duplicates(repository):
    first = list(read_document(sample_pdf("biochek"), repository))
    second = list(read_document(sample_pdf("biochek"), repository))

    assert [outcome.outcome for outcome in first] == [Outcome.INSERTED]
    assert [outcome.outcome for outcome in second] == [Outcome.DUPLICATE]
    assert [outcome.position_lab for outcome in second] == [2]
    assert len(repository.inserted) == 1


def test_missing_document_is_reported_as_a_document_error(tmpdir):
    with pytest.raises(DocumentError):
        list(read_document(str(tmpdir.join("nope.pdf")), RecordingRepository()))


def test_unparsable_pages_do_not_stop_the_remaining_reports(repository):
    outcomes = list(read_document(sample_pdf("mixed"), repository))

    assert [outcome.outcome for outcome in outcomes] == [
        Outcome.FAILED,
        Outcome.FAILED,
        Outcome.INSERTED,
        Outcome.FAILED,
        Outcome.INSERTED,
    ]
    assert len(repository.inserted) == 2
