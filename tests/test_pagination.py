from elisa_data_adapter.blocks import Block
from elisa_data_adapter.models import ReportKind
from elisa_data_adapter.pagination import stitch_report


def text(number, body):
    return Block(text=body, number=number, block_type=0)


def biochek_page(first_line):
    return [text(0, first_line), text(1, "body\n")]


def idexx_small_font_page(fourth_line):
    return [text(index, "body\n") for index in range(3)] + [text(3, fourth_line)]


def test_single_page_report_consumes_no_further_pages():
    pages = [biochek_page("Firma :\n"), biochek_page("Firma :\n")]

    blocks, consumed = stitch_report(pages, 0, ReportKind.BIOCHEK)

    assert consumed == []
    assert blocks == pages[0]


def test_biochek_continuation_pages_are_appended_and_renumbered():
    pages = [biochek_page("Firma :\n"), biochek_page("pos\n"), biochek_page("neg\n")]

    blocks, consumed = stitch_report(pages, 0, ReportKind.BIOCHEK)

    assert consumed == [1, 2]
    assert [block.number for block in blocks] == [0, 1, 2, 3, 4, 5]


def test_stitching_stops_at_the_next_report():
    pages = [
        biochek_page("Firma :\n"),
        biochek_page("sus\n"),
        biochek_page("Firma :\n"),
    ]

    blocks, consumed = stitch_report(pages, 0, ReportKind.BIOCHEK)

    assert consumed == [1]
    assert len(blocks) == 4


def test_continuous_biochek_pages_are_stitched_into_one_run():
    # BioChek Software 2026.1 runs reports on without page breaks: a page may
    # open with the rest of a header, and a new report may start mid-page.
    footer = "Printed by BioChek Software Version 2026.1.9330.0 on 30.11.2026\n2/3\n"
    pages = [
        biochek_page("Firma :\n"),
        [text(0, "Code :\nSAMPLE001\n"), text(1, footer)],
        [text(0, "Musterlabor GmbH\n"), text(1, "Bericht : Histogramm/Blockdiagramm\n")],
        [text(0, "Unrelated document content\n")],
    ]

    blocks, consumed = stitch_report(pages, 0, ReportKind.BIOCHEK)

    assert consumed == [1, 2]
    assert len(blocks) == 6


def test_small_font_continuation_is_detected_by_the_well_header():
    pages = [
        idexx_small_font_page("Test\n"),
        idexx_small_font_page("Vertiefung\nO.D.\n"),
    ]

    blocks, consumed = stitch_report(pages, 0, ReportKind.IDEXX_SMALL_FONT)

    assert consumed == [1]
    assert [block.number for block in blocks] == [0, 1, 2, 3, 4, 5, 6, 7]


def test_kinds_without_continuations_are_returned_unchanged():
    pages = [biochek_page("Test\n"), biochek_page("pos\n")]

    blocks, consumed = stitch_report(pages, 0, ReportKind.IDEXX_BIG_FONT)

    assert consumed == []
    assert blocks == pages[0]
