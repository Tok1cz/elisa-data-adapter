"""Generate synthetic PDF fixtures for the parser test-suite.

These PDFs are built entirely from scratch (no real customer data). Each
report field is written as its own text block, in the exact order the parser
code expects, so that PyMuPDF's ``page.get_text("blocks")`` block numbering
lines up with the ``BLOCK_*`` constants in ``elisa_data_adapter.parsers``.

Run with the elisa-data-adapter virtualenv, from anywhere:

    python scripts/build_fixtures.py [fixture name ...]
"""

import os
import sys

import pymupdf

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "..", "tests", "fixtures")
PAGE_SIZE = (595, 842)
IMAGE = object()  # sentinel: insert a placeholder image block instead of text


def placeholder_pixmap():
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 40))
    pix.set_rect(pix.irect, (222, 226, 230))
    return pix


def add_page(doc, blocks):
    """Add a page whose blocks (in order) reproduce ``blocks``.

    ``blocks`` is a list where each item is either a text string (may contain
    ``\\n`` for multiple lines) or the ``IMAGE`` sentinel.

    PyMuPDF silently drops any text that overflows the page bottom, which would
    desynchronise the returned block numbers from the ``BLOCK_*`` constants the
    parser addresses. So we lay the blocks out first, then create the page tall
    enough to hold every one of them.
    """
    y = 20.0
    layout = []
    for item in blocks:
        if item is IMAGE:
            layout.append((item, y, 40))
            y += 50
        else:
            line_count = item.count("\n") + 1
            height = max(14, line_count * 11 + 6)
            layout.append((item, y, height))
            y += height + 6

    page = doc.new_page(width=PAGE_SIZE[0], height=max(PAGE_SIZE[1], y + 20))
    placeholder = placeholder_pixmap()
    for item, top, height in layout:
        if item is IMAGE:
            page.insert_image(pymupdf.Rect(20, top, 60, top + height), pixmap=placeholder)
        else:
            page.insert_textbox(
                pymupdf.Rect(20, top, 560, top + height),
                item,
                fontsize=7,
                fontname="helv",
            )
    return page


def neg_rows(count):
    return ["Neg\nW{}\n".format(i) for i in range(1, count + 1)]


# --------------------------------------------------------------------------
# BioChek single flock
# --------------------------------------------------------------------------


def biochek_blocks(
    labor_nummer,
    beleg_komplett,
    stall,
    disease,
    lot,
    blutentnahme,
    test_datum,
    titer,
    probenanzahl,
    titer_range,
    neg,
    sus,
    pos,
    gmt,
    cv,
    kundenname="Musterhof",
):
    return [
        "Musterlabor GmbH\n",  # 0
        "Musterweg 1\n12345 Berlin\n",  # 1
        "Bericht : Histogramm/Blockdiagramm\n",  # 2
        "Lab code :\n{}\n".format(labor_nummer),  # 3
        "Kundenname :\n{}\n".format(kundenname),  # 4
        "Firma :\n{}\n".format(beleg_komplett),  # 5
        "Blutentnahmedatum :\n{}\n".format(blutentnahme),  # 6
        "Alter :\n32 Woche(s)\n",  # 7
        "Typ :\nMastelterntieren\n",  # 8
        "Code :\nSAMPLE001\n",  # 9
        "Stallnummer :\nStall: {}\n".format(stall),  # 10
        "Grund :\nRoutine\n",  # 11
        "Histogramm\n",  # 12 (stand-in for the chart image)
        "Test\n{}\nLot:\n{}\n".format(disease, lot),  # 13
        "Blutentnahme :\n{}\nTest Datum :\n{}\n".format(blutentnahme, test_datum),  # 14
        "Durchschnittstiter:\n{}\nNo. Proben:\n{}\n".format(titer, probenanzahl),  # 15
        "Min.- Max. Titer:\n{}\nNeg/Sus/Pos:\n{}/{}/{}\n".format(
            titer_range, neg, sus, pos
        ),  # 16
        "Durchschnitts GMT:\n{}\n".format(gmt),  # 17
        "%CV:\n{}\n".format(cv),  # 18
        "Kommentar:\n",
        "Printed by Sample Generator on {}\n1/1\n".format(test_datum),
    ]


def build_biochek(doc):
    add_page(
        doc,
        biochek_blocks(
            labor_nummer="9929",
            beleg_komplett="25-2022",
            stall="1-2",
            disease="IBV",
            lot="FS0026",
            blutentnahme="18.03.2025",
            test_datum="24.03.2025",
            titer="9334",
            probenanzahl="30",
            titer_range="2426 - 17300",
            neg=0,
            sus=0,
            pos=30,
            gmt="8718",
            cv="35",
        ),
    )


# --------------------------------------------------------------------------
# BioChek multi flock
# --------------------------------------------------------------------------


def flock_blocks(labor_nummer, beleg_komplett, stall, sampling_date, test_date, disease, lot, count, titer, cv, filler):
    return [
        "Lab code :\n{}\n".format(labor_nummer),
        "Kundenname :\nMusterhof\n",
        "Firma :\n{}\n".format(beleg_komplett),
        "Blutentnahmedatum :\n{}\n".format(sampling_date),
        "Alter :\n0 Tage(s)\n",
        "Typ :\nMastelterntieren A\n",
        "Code :\nSAMPLE001\n",
        "Stallnummer :\n{}\n".format(stall),
        "Grund :\nAbklaerung\n",
        filler,
        "Assay:\n{}\nLot number: {}\n".format(disease, lot),
        "Sampling date:\n{}\nTest date: {}\n".format(sampling_date, test_date),
        "{}\nNo.  samples:\n".format(count),
        "Mean\nTiter:\n{}\nVI:\n{}\n221\n%CV:\n".format(titer, cv),
        "Target\n%CV:\nVI:\nTiter:\n",
        "Interpret\nTiter:\nVI:\nCV:\n",
        "Comments:\n",
        "Sonder Elisa\n",
    ]


def build_biochek_multi_flock(doc):
    blocks = [
        "Musterlabor GmbH\n",  # 0
        "Musterweg 1\n12345 Berlin\n",  # 1
        "Report Multiple Flocks/Page\n",  # 2 - multi flock marker
    ]
    blocks += flock_blocks(
        labor_nummer="9926",
        beleg_komplett="24-9320",
        stall="DE07/700",
        sampling_date="29.12.2024",
        test_date="20.03.2025",
        disease="IBD",
        lot="FS0032",
        count=10,
        titer=7077,
        cv=32,
        filler="Histogramm\n",
    )
    blocks += flock_blocks(
        labor_nummer="9926",
        beleg_komplett="24-9320",
        stall="DE13/015",
        sampling_date="29.12.2024",
        test_date="20.03.2025",
        disease="IBD",
        lot="FS0032",
        count=10,
        titer=7424,
        cv=24,
        filler="Histogramm\n",
    )
    blocks.append("Printed by Sample Generator on 20.03.2025\n1/1\n")
    add_page(doc, blocks)


# --------------------------------------------------------------------------
# IDEXX small font (2-page continuation)
# --------------------------------------------------------------------------


def build_idexx_small_font(doc):
    first_page = (
        [
            "Tierklinik Muster\n",  # 0
            "Musterweg 1\n12345 Berlin\n",  # 1
            "Testlaufbefund\n",  # 2
            "Anzahl\n40\n",  # 3
            "GMittel\n0,406\n",  # 4
            "Mittelwert\n0,008\n",  # 5
            "SD\n0,074\n",  # 6
            "% VK\n983,9\n",  # 7
            "Min.\n-0,171\n",  # 8
            "Max.\n0,206\n",  # 9
            "Laborant\nASS\n",  # 10
            "Datum\n04.09.2024\n",  # 11
            "SAMPLE001-AI\n",  # 12
            "Test\nDatum\n",  # 13 - detection marker
            "04.09.2024\n",  # 14 - test date
            "Anzahl\n",  # 15
            " 40\n",  # 16 - sample count
            "GMittel\n0,406\n",  # 17
            "% VK\n983,9\n",  # 18
            "Alter\n57-0\n",  # 19
            "Testlauf ID\nSAMPLE001\n",  # 20
            "Kommentar\n",  # 21
            "AI\n",  # 22 - placeholder (unused index)
            "Testlauf\nCharge\n",  # 23
            "Kommentare\n",  # 24
            "Ablaufdatum\nSAMPLE001 - 04.09.2024\n",  # 25
            "AI\n",  # 26 - disease (last line only matters)
            "Vertiefung\nO.D.\nK Alter\nErgebnis\n",  # 27
            "Neg\nA1\n0,106\n",  # 28
            "Neg\nA2\n0,076\n",  # 29 (not counted, but harmless if it were: contains Neg)
            # Keep "Stall 1-4" on one line: PyMuPDF trims trailing spaces at line
        # ends, so a "Stall \n1-4" split would lose the space and yield "Stall1-4".
        "Blutentnahme am 02.09.2024; Stall 1-4; Lab.-Nr.: 24-6182\nAI - 04.09.2024 - ASS\n",  # 30 - comment
        ]
        + neg_rows(20)
    )
    second_page = ["Tierklinik Muster\n", "Musterweg 1\n12345 Berlin\n", "Testlaufbefund\n", "Vertiefung\nO.D.\nK Alter\nErgebnis\n"] + neg_rows(20) + [
        "1\n"
    ]
    add_page(doc, first_page)
    add_page(doc, second_page)


# --------------------------------------------------------------------------
# IDEXX big font (4 independent pages)
# --------------------------------------------------------------------------


def big_font_page_blocks(beleg_komplett, stall, count, date):
    return [
        "Tierklinik Muster\n",  # 0
        "Musterweg 1\n12345 Berlin\n",  # 1
        "Testlaufbefund\n",  # 2
        "Anzahl\n{}\nGMittel\n0,054\nDatum\n{}\n".format(count, date),  # 3 - test date
        "SAMPLE001-AI\n",  # 4
        # Block 5 doubles as the big-font detection marker: detect_kind() keys on
        # "Test" appearing in block number 5.
        "Test\nDatum\n{}\nAnzahl\n{}\nGMittel\n0,054\n"
        "Kommentar\nLab.-Nr.: {}; Stall {}\nAI\n".format(
            date, count, beleg_komplett, stall
        ),  # 5 - header
        "Vertiefung\nO.D.\nErgebnis\nA4\n" + "\n".join(["Neg"] * count) + "\n",  # 6 - results
        "Testlauf\nCharge\nKommentare\n",  # 7
        "Ablaufdatum\nSAMPLE001 - {}\n".format(date),  # 8
        "1\n",  # 9
    ]


def build_idexx_big_font(doc):
    rows = [
        ("51/23", "1-7", 30, "10.01.2023"),
        ("123/23", "1-5", 30, "10.01.2023"),
        ("10001/22", "3-5", 18, "10.01.2023"),
        ("10000/22", "1-2", 12, "10.01.2023"),
    ]
    for beleg, stall, count, date in rows:
        add_page(doc, big_font_page_blocks(beleg, stall, count, date))


# --------------------------------------------------------------------------
# IDEXX titer groups (18 independent pages)
# --------------------------------------------------------------------------


def titer_group_page_blocks(beleg_komplett, stall, probenanzahl, titer, cv_str, date):
    return [
        "Tierklinik Muster\n",  # 0
        "Musterweg 1\n12345 Berlin\n",  # 1
        "Testlaufbefund\n",  # 2
        "Anzahl\n{}\n".format(probenanzahl),  # 3 - sample count
        "GMittel\n8779\n",  # 4
        "Mittelwert\n{}\n".format(titer),  # 5 - titer
        "SD\n6712\n",  # 6
        "% VK\n{}\n".format(cv_str),  # 7 - cv
        "Min.\n2475\n",  # 8
        "Max.\n21898\n",  # 9
        "Laborant\nKR\n",  # 10
        "Datum\n{}\n".format(date),  # 11 - test date
        "SAMPLE-APV\n",  # 12 - disease
        "Testlauf\nCharge\n",  # 13
        "Kommentare\n",  # 14
        "Ablaufdatum\nSAMPLE - {}\n".format(date),  # 15
        "Lab.Nr.: {}; Stall:{}\n".format(beleg_komplett, stall),  # 16 - comment
        "Titergruppen\n",  # 17 - detection marker
        "1\n",
    ]


def build_idexx_titer_groups(doc):
    # All 18 pages belong to one lab submission (same BelegKomplett), so they get
    # consecutive PositionLab values. Titers differ per page so the pages are not
    # flagged as duplicates of one another.
    rows = [("4730/19", "5", 7, 11016, "60,9", "25.07.2019")]
    for i in range(2, 19):
        rows.append(("4730/19", "5", 7, 11016 + i, "60,9", "25.07.2019"))
    for beleg, stall, count, titer, cv_str, date in rows:
        add_page(doc, titer_group_page_blocks(beleg, stall, count, titer, cv_str, date))


# --------------------------------------------------------------------------
# Mixed document: unparsable and parsable pages back to back
# --------------------------------------------------------------------------


def build_mixed(doc):
    # Page 0: blank / unrecognisable page -> FAILED
    doc.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])

    # Page 1: detected as BioChek but missing the required lab-number block
    # (block 3 is an image instead of text) -> FAILED
    add_page(
        doc,
        [
            "Musterlabor GmbH\n",  # 0
            "Musterweg 1\n12345 Berlin\n",  # 1
            "Bericht : Histogramm/Blockdiagramm\n",  # 2
            IMAGE,  # 3 - stands where "Lab code" text should be, so it's missing
            "Kundenname :\nMusterhof\n",  # 4
            "Firma :\n00-0000\n",  # 5 - makes detect_kind() recognise BIOCHEK
        ],
    )

    # Page 2: a fully valid BioChek report -> INSERTED
    add_page(
        doc,
        biochek_blocks(
            labor_nummer="9713",
            beleg_komplett="24-2135",
            stall="1-5",
            disease="IBV",
            lot="FS9751",
            blutentnahme="26.03.2024",
            test_datum="19.09.2024",
            titer="10129",
            probenanzahl="50",
            titer_range="2610 - 20798",
            neg=0,
            sus=0,
            pos=50,
            gmt="8976",
            cv="47",
        ),
    )

    # Page 3: unrelated content that no detector recognises -> FAILED
    add_page(doc, ["Unrelated document content\n"])

    # Page 4: another fully valid BioChek report -> INSERTED
    add_page(
        doc,
        biochek_blocks(
            labor_nummer="9714",
            beleg_komplett="24-2136",
            stall="1-6",
            disease="AI",
            lot="FS9752",
            blutentnahme="27.03.2024",
            test_datum="20.09.2024",
            titer="9000",
            probenanzahl="45",
            titer_range="2000 - 18000",
            neg=0,
            sus=0,
            pos=45,
            gmt="8000",
            cv="40",
        ),
    )


# --------------------------------------------------------------------------
# BioChek continuous layout (BioChek Software 2026.1 and later)
# --------------------------------------------------------------------------

CONTINUOUS_FOOTER = "Printed by BioChek Software Version 2026.1.0000.0 on 30.11.2026\n{}/3\n"


def continuous_header(beleg_komplett, labor_nummer, stall):
    """Report header up to the flock label; a logo image opens every report."""
    return [
        IMAGE,
        "Musterlabor GmbH\nMusterweg 1\n12345 Berlin\n",
        "Bericht : Histogramm/Blockdiagramm\n",
        "Lab code :\n{}\n".format(labor_nummer),
        "Kundenname :\nMusterhof\n",
        "Firma :\n{}\n".format(beleg_komplett),
        "Blutentnahmedatum :\n17.11.2026\n",
        "Alter :\n0 Day(s)\n",
        "Typ :\nGrosseltern- A\n",
        "Code :\nSAMPLE001\n",
        "Stallnummer :\n{}\n".format(stall),
        "Grund :\nRoutine\n",
    ]


def continuous_summary(disease, titer, probenanzahl, neg, pos, cv):
    return [
        IMAGE,  # histogram
        "Test\n{}\nLot:\nBC0001\n".format(disease),
        "Blutentnahme :\n17.11.2026\nTest Datum :\n30.11.2026\n",
        "Durchschnittstiter:\n{}\nNo. Proben:\n{}\n".format(titer, probenanzahl),
        "Min.- Max. Titer:\n1 - 999\nNeg/Sus/Pos:\n{}/0/{}\n".format(neg, pos),
        "Durchschnitts GMT:\n10\n",
        "%CV:\n{}\n".format(cv),
        "Erwarteter %CV:\n",
        "VI Index:\n0\n",
        "Proben ID\nVertiefung\nO.D.\nS/P Ratio\nTiter\nTiter Gruppe\nErgebnis\n",
    ]


def continuous_rows(first, last, result):
    return [
        "{:02d}\nA{:02d}\n0,100\n0,050\n50\n0\n{}\n".format(i, i, result)
        for i in range(first, last + 1)
    ]


def build_biochek_continuous(doc):
    """Three reports printed back to back without page breaks.

    Report 2 starts in the middle of page 2 and the header of report 3 is
    split across pages 2 and 3, the way BioChek Software 2026.1 prints.
    """
    page_1 = (
        continuous_header("26-0001", "686", "Stall: 1-2")
        + continuous_summary("Mg", 51, 6, 6, 0, 147)
        + continuous_rows(1, 4, "neg")
        + [CONTINUOUS_FOOTER.format(1)]
    )
    page_2 = (
        continuous_rows(5, 6, "neg")
        + ["Kommentar:\n"]
        + continuous_header("26-0001", "686", "Stall: 1-2")
        + continuous_summary("Ms", 8, 4, 4, 0, 112)
        + continuous_rows(1, 4, "neg")
        + ["Kommentar:\n"]
        + continuous_header("26-0001", "687", "Stall: 3")[:6]
        + [CONTINUOUS_FOOTER.format(2)]
    )
    page_3 = (
        continuous_header("26-0001", "687", "Stall: 3")[6:]
        + continuous_summary("IBV", 14276, 3, 0, 3, 37)
        + continuous_rows(1, 3, "pos")
        + ["Kommentar:\n", CONTINUOUS_FOOTER.format(3)]
    )
    for blocks in (page_1, page_2, page_3):
        add_page(doc, blocks)


def main(names=None):
    """Write every fixture, or only the ones named on the command line."""
    targets = {
        "sample_biochek.pdf": build_biochek,
        "sample_biochek_multi_flock.pdf": build_biochek_multi_flock,
        "sample_idexx_small_font.pdf": build_idexx_small_font,
        "sample_idexx_big_font.pdf": build_idexx_big_font,
        "sample idexx titer groups.pdf": build_idexx_titer_groups,
        "sample_mixed.pdf": build_mixed,
        "sample_biochek_continuous.pdf": build_biochek_continuous,
    }
    for name, builder in targets.items():
        if names and name not in names:
            continue
        doc = pymupdf.open()
        builder(doc)
        path = os.path.join(FIXTURES_DIR, name)
        doc.save(path)
        doc.close()
        print("wrote", path)


if __name__ == "__main__":
    main(sys.argv[1:])
