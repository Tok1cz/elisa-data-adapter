import pytest

from elisa_data_adapter.blocks import Block
from elisa_data_adapter.errors import ParseError
from elisa_data_adapter.models import ReportKind
from elisa_data_adapter.parsers import parse
from elisa_data_adapter.parsers._common import count_results, parse_comment
from elisa_data_adapter.parsers.biochek import split_flocks, split_reports

BIOCHEK_BLOCKS = {
    3: "Lab code :\n9929\n",
    5: "Firma :\n25-2022\n",
    10: "Stallnummer :\nStall: 1-2\n",
    13: "Test\nIBV\nLot:\nFS0026\n",
    14: "Blutentnahme :\n18.03.2025\nTest Datum :\n24.03.2025\n",
    15: "Durchschnittstiter:\n9334\nNo. Proben:\n30\n",
    16: "Min.- Max. Titer:\n2426 - 17300\nNeg/Sus/Pos:\n0/0/30\n",
    18: "%CV:\n35\n",
}

MULTI_FLOCK_BLOCKS = {
    3: "Lab code :\n9926\n",
    5: "Firma :\n24-82\n",
    16: "Assay:\nIBD\nLot number: FS0032\n",
    17: "Sampling date:\n29.12.2023\nTest date: 20.03.2025\n",
    18: "10\nNo.  samples:\n",
    19: "Mean\nTiter:\n8966\nVI:\n25\n358\n%CV:\n",
    20: "Stallnummer :\nDE07/700\n",
}

TITER_GROUPS_BLOCKS = {
    3: "Anzahl\n7\n",
    5: "Mittelwert\n11016\n",
    7: "% VK\n60,9\n",
    11: "Datum\n25.07.2019\n",
    12: "8208090ETH1-3405-APV\n",
    16: (
        "Probennahme am: 20.05.19; Lab.Nr.: \n"
        "4730/19; Stall:5; 40.LW\n"
        "APV - 25.07.2019 - KR\n"
    ),
}

SMALL_FONT_BLOCKS = {
    14: "04.09.2024\n",
    16: " 40\n",
    26: "Blutentnahme am \n02.09.2024; Stall 1-4; Lab.\nAI\n",
    30: (
        "Blutentnahme am 02.09.2024; Stall \n"
        "1-4; Lab.-Nr.: 24-6182\n"
        "AI - 04.09.2024 - ASS\n"
    ),
    31: "Vertiefung\nO.D.\nK Alter\nErgebnis\n",
    32: "Neg\nA1\n0,106\n",
    33: "Pos\nA3\n0,272\n",
    34: "57-0\nNeg\n1\nE7\n0,097\n",
    35: "57-0\nNeg\n2\nE8\n0,078\n",
    36: "57-0\nPos\n3\nE9\n0,891\n",
}

SMALL_FONT_WITH_REFERENCE_CONTROL_BLOCKS = {
    **SMALL_FONT_BLOCKS,
    37: "Pos\nAI-2025\nA5\n0,203\n",
    38: "Pos\nAI-2025\nA6\n0,216\n",
}

BIG_FONT_BLOCKS = {
    3: "Anzahl\n30\nGMittel\n0,054\nDatum\n10.01.2023\n",
    5: (
        "Test\nDatum\n10.01.2023\nAnzahl\n30\nGMittel\n0,054\n"
        "Kommentar\nLab.-Nr.: 51/23; Stall 1-7\nAI\n"
    ),
    6: (
        "Vertiefung\nO.D.\nK Alter\nErgebnis\n"
        "Neg\nA1\n0,047\nPos\nA4\n0,190\n"
        "18-0\nNeg\n1\nF5\n0,052\n18-0\nNeg\n2\nF6\n0,054\n"
    ),
}


def blocks(mapping):
    return [
        Block(text=text, number=number, block_type=0)
        for number, text in sorted(mapping.items())
    ]


def without(mapping, number):
    remaining = dict(mapping)
    del remaining[number]
    return blocks(remaining)


def test_biochek_report_is_parsed():
    result = parse(ReportKind.BIOCHEK, blocks(BIOCHEK_BLOCKS))

    assert result.values() == (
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


def test_biochek_report_without_lab_number_is_rejected():
    with pytest.raises(ParseError) as error:
        parse(ReportKind.BIOCHEK, without(BIOCHEK_BLOCKS, 3))

    assert str(error.value) == "Missing lab number (no 'Lab code' block)"


def test_biochek_fields_are_found_by_label_not_by_block_number():
    # BioChek Software 2026.1 adds a logo block and lets reports start
    # anywhere on a page, so the block numbers no longer line up.
    shifted = [
        Block(text=text, number=number + 40, block_type=0)
        for number, text in sorted(BIOCHEK_BLOCKS.items())
    ]

    result = parse(ReportKind.BIOCHEK, shifted)

    assert result.values() == parse(ReportKind.BIOCHEK, blocks(BIOCHEK_BLOCKS)).values()


def test_biochek_reports_are_split_at_their_title():
    leading = [Block("<image>", 0, 1), Block("Musterlabor GmbH\n", 1, 0)]
    first = [Block("Bericht : Histogramm/Blockdiagramm\n", 2, 0), Block("a\n", 3, 0)]
    second = [Block("Bericht : Histogramm/Blockdiagramm\n", 4, 0), Block("b\n", 5, 0)]

    reports = split_reports(leading + first + second)

    assert reports == [leading + first, second]


def test_biochek_blocks_without_a_title_are_one_report():
    run = blocks(BIOCHEK_BLOCKS)

    assert split_reports(run) == [run]


def test_biochek_report_with_unreadable_sample_count_is_rejected():
    broken = dict(BIOCHEK_BLOCKS)
    broken[15] = "Durchschnittstiter:\n9334\nNo. Proben:\nviele\n"

    with pytest.raises(ParseError) as error:
        parse(ReportKind.BIOCHEK, blocks(broken))

    assert "sample count is not a number" in str(error.value)


def test_multi_flock_report_is_parsed():
    result = parse(ReportKind.BIOCHEK_MULTI_FLOCK, blocks(MULTI_FLOCK_BLOCKS))

    assert result.values() == (
        "24-82",
        "20/03/2025",
        "9926",
        "Serum",
        "DE07/700",
        "ELISA",
        "IBD-BioChek",
        10,
        8966,
        25,
    )


def test_titer_group_report_is_parsed():
    result = parse(ReportKind.IDEXX_TITER_GROUPS, blocks(TITER_GROUPS_BLOCKS))

    assert result.values() == (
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


def test_titer_group_report_without_comment_is_rejected():
    with pytest.raises(ParseError) as error:
        parse(ReportKind.IDEXX_TITER_GROUPS, without(TITER_GROUPS_BLOCKS, 16))

    assert str(error.value) == "Missing comment in block 16"


def test_small_font_report_counts_samples_without_plate_controls():
    result = parse(ReportKind.IDEXX_SMALL_FONT, blocks(SMALL_FONT_BLOCKS))

    assert result.values() == (
        "24-6182",
        "04/09/2024",
        "Serum",
        "Stall 1-4",
        "ELISA",
        "AI-IDEXX",
        40,
        1,
        2,
        0,
    )


def test_big_font_report_is_parsed():
    result = parse(ReportKind.IDEXX_BIG_FONT, blocks(BIG_FONT_BLOCKS))

    assert result.values() == (
        "51/23",
        "10/01/2023",
        "Serum",
        "Stall 1-7",
        "ELISA",
        "AI-IDEXX",
        30,
        0,
        2,
        0,
    )


def test_small_font_report_ignores_ai_2025_reference_control():
    with_control = parse(
        ReportKind.IDEXX_SMALL_FONT, blocks(SMALL_FONT_WITH_REFERENCE_CONTROL_BLOCKS)
    )
    without_control = parse(ReportKind.IDEXX_SMALL_FONT, blocks(SMALL_FONT_BLOCKS))

    assert with_control.values() == without_control.values()


def test_big_font_report_ignores_ai_2025_reference_control():
    with_control = dict(BIG_FONT_BLOCKS)
    with_control[6] = with_control[6].replace(
        "Pos\nA4\n0,190\n",
        "Pos\nA4\n0,190\nPos\nAI-2025\nA5\n0,203\nPos\nAI-2025\nA6\n0,216\n",
    )

    result = parse(ReportKind.IDEXX_BIG_FONT, blocks(with_control))

    assert result.values() == (
        "51/23",
        "10/01/2023",
        "Serum",
        "Stall 1-7",
        "ELISA",
        "AI-IDEXX",
        30,
        0,
        2,
        0,
    )


def test_comment_yields_lab_reference_and_flock_label():
    beleg_komplett, kennzeichnung = parse_comment("Lab.-Nr.: 51/23; Stall 1-7\nAI\n")

    assert beleg_komplett == "51/23"
    assert kennzeichnung == "Stall 1-7"


def test_comment_without_lab_reference_is_rejected():
    with pytest.raises(ParseError):
        parse_comment("Stall 1-7\n")


def test_results_are_counted_per_snippet():
    assert count_results(["Neg\n1", "Pos\n2", "Sus\n3", "Neg\n4"]) == (1, 2, 1)


def test_flocks_are_split_on_their_markers():
    document = blocks(
        {
            0: "Lab code :\n1\n",
            1: "body\n",
            2: "Comment :\n",
            3: "Lab code :\n2\n",
            4: "Comment :\n",
        }
    )

    flocks = split_flocks(document)

    assert [[block.number for block in flock] for flock in flocks] == [[0, 1], [3]]


def test_unbalanced_flock_markers_are_rejected():
    document = blocks({0: "Lab code :\n1\n", 1: "Comment :\n", 2: "Lab code :\n2\n"})

    with pytest.raises(ParseError):
        split_flocks(document)
