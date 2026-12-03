from typing import Callable, List, Sequence

from ..blocks import Block, find_containing
from ..errors import ParseError
from ..models import LabResult, ReportKind
from ._common import (
    BIOCHEK,
    as_int,
    second_line,
    section,
    to_slash_date,
    with_lab_suffix,
)

# Every BioChek report starts with this title block. Since BioChek Software
# 2026.1 reports no longer start on a fresh page, so the stitched pages of a
# document are split into reports at this marker.
REPORT_START_MARKER = "Bericht : Histogramm"

LABEL_LABOR_NUMMER = "Lab code"
LABEL_BELEG_KOMPLETT = "Firma"
LABEL_KENNZEICHNUNG = "Stallnummer"
LABEL_KRANKHEIT = "Test\n"
LABEL_ERGEBNIS_DATUM = "Test Datum"
LABEL_PROBENANZAHL_TITER = "No. Proben"
LABEL_NEG_SUS_POS = "Neg/Sus/Pos"
LABEL_CV = "%CV"

FLOCK_START_MARKER = "Lab code"
FLOCK_END_MARKER = "Comment"


def split_reports(blocks: Sequence[Block]) -> List[List[Block]]:
    """Split the stitched blocks of consecutive BioChek pages into reports.

    Blocks before the first report title belong to the first report, so a run
    without any title still yields exactly one report.
    """
    starts = [
        index
        for index, block in enumerate(blocks)
        if block.is_text and block.text.startswith(REPORT_START_MARKER)
    ]
    bounds = [0] + starts[1:] + [len(blocks)]
    return [list(blocks[begin:end]) for begin, end in zip(bounds, bounds[1:])]


def _labelled(
    blocks: Sequence[Block],
    label: str,
    description: str,
    matches: Callable[[str, str], bool] = str.startswith,
) -> str:
    """The text of the first text block carrying ``label``.

    Fields are found by their label rather than by block number: the block
    numbers shift with the page layout and with where a page break falls.
    """
    for block in blocks:
        if block.is_text and matches(block.text, label):
            return block.text
    raise ParseError("Missing {} (no {!r} block)".format(description, label.strip()))


def _contains(text: str, label: str) -> bool:
    return label in text


def parse_biochek(blocks: Sequence[Block]) -> LabResult:
    """Parse one BioChek report (one assay for one flock)."""
    beleg_komplett = second_line(
        _labelled(blocks, LABEL_BELEG_KOMPLETT, "lab reference"), "lab reference"
    ).replace(" ", "")
    labor_nummer = second_line(
        _labelled(blocks, LABEL_LABOR_NUMMER, "lab number"), "lab number"
    ).replace(" ", "")
    kennzeichnung = second_line(
        _labelled(blocks, LABEL_KENNZEICHNUNG, "flock label"), "flock label"
    ).replace(" ", "")

    datum_raw = _labelled(blocks, LABEL_ERGEBNIS_DATUM, "test date", _contains)
    ergebnis_datum = to_slash_date(
        section(datum_raw, "Test Datum", "test date").replace(":", "")
    )

    krankheit_raw = _labelled(blocks, LABEL_KRANKHEIT, "assay")
    krankheit = with_lab_suffix(
        krankheit_raw.split("Lot")[0].replace("Test", "").replace(":", "").strip(),
        BIOCHEK,
    )

    titer_raw, probenanzahl_raw = _split_titer_and_sample_count(
        _labelled(blocks, LABEL_PROBENANZAHL_TITER, "sample count", _contains)
    )
    probenanzahl = as_int(probenanzahl_raw.replace(":", "").strip(), "sample count")
    titer = as_int(
        titer_raw.replace("Durchschnittstiter", "").replace(":", "").strip(), "titer"
    )

    neg, sus, pos = _parse_neg_sus_pos(
        _labelled(blocks, LABEL_NEG_SUS_POS, "results", _contains)
    )

    cv_raw = _labelled(blocks, LABEL_CV, "cv")
    cv = as_int(cv_raw.replace("%CV", "").replace(":", "").strip(), "cv")

    return LabResult(
        kind=ReportKind.BIOCHEK,
        beleg_komplett=beleg_komplett,
        ergebnis_datum=ergebnis_datum,
        labor_nummer=labor_nummer,
        kennzeichnung=kennzeichnung,
        krankheit=krankheit,
        probenanzahl=probenanzahl,
        pos=pos,
        neg=neg,
        sus=sus,
        titer=titer,
        cv=cv,
    )


def _split_titer_and_sample_count(raw: str):
    parts = raw.split("No. Proben")
    if len(parts) < 2:
        raise ParseError("Missing sample count in {!r}".format(raw))
    return parts[0], parts[1]


def _parse_neg_sus_pos(raw: str):
    counts = section(raw, "Neg/Sus/Pos", "results").replace(":", "").strip().split("/")
    if len(counts) < 3:
        raise ParseError("Malformed Neg/Sus/Pos value: {!r}".format(raw))
    return (
        as_int(counts[0], "negative count"),
        as_int(counts[1], "suspicious count"),
        as_int(counts[2], "positive count"),
    )


def split_flocks(blocks: Sequence[Block]) -> List[List[Block]]:
    """Split a multi-flock BioChek document into one block list per flock."""
    starts = [i for i, block in enumerate(blocks) if FLOCK_START_MARKER in block.text]
    ends = [i for i, block in enumerate(blocks) if FLOCK_END_MARKER in block.text]
    if len(starts) != len(ends):
        raise ParseError(
            "Could not parse histogram pdf. "
            "Number of start elements does not match number of end elements!"
        )
    return [list(blocks[start:end]) for start, end in zip(starts, ends)]


def parse_multi_flock(blocks: Sequence[Block]) -> LabResult:
    """Parse the blocks of one flock of a multi-flock BioChek report."""
    labor_nummer = (
        find_containing(blocks, "Lab code").text.replace("Lab code", "").replace(":", "").strip()
    )
    beleg_komplett = (
        find_containing(blocks, "Firma").text.replace("Firma", "").replace(":", "").strip()
    )
    ergebnis_datum = to_slash_date(
        section(find_containing(blocks, "Test date").text, "Test date", "test date").replace(":", "")
    )
    kennzeichnung = (
        find_containing(blocks, "Stallnummer").text.replace("Stallnummer", "").replace(":", "").strip()
    )
    krankheit = with_lab_suffix(
        find_containing(blocks, "Assay").text.split("Lot")[0].replace("Assay", "").replace(":", "").strip(),
        BIOCHEK,
    )
    probenanzahl = as_int(
        find_containing(blocks, "No.  samples").text.split("No")[0].strip(), "sample count"
    )

    titer_cv = section(
        find_containing(blocks, "Mean\nTiter").text, "Titer", "titer and cv"
    )
    titer = as_int(titer_cv.split("VI")[0].replace(":", "").strip(), "titer")
    cv = as_int(
        second_line(section(titer_cv, "VI", "cv").replace(":", ""), "cv").strip(), "cv"
    )

    return LabResult(
        kind=ReportKind.BIOCHEK_MULTI_FLOCK,
        beleg_komplett=beleg_komplett,
        ergebnis_datum=ergebnis_datum,
        labor_nummer=labor_nummer,
        kennzeichnung=kennzeichnung,
        krankheit=krankheit,
        probenanzahl=probenanzahl,
        titer=titer,
        cv=cv,
    )
