from typing import List, Sequence

from ..blocks import Block, find_containing
from ..errors import ParseError
from ..models import LabResult, ReportKind
from ._common import (
    BIOCHEK,
    as_int,
    require,
    second_line,
    section,
    text_blocks_by_number,
    to_slash_date,
    with_lab_suffix,
)

BLOCK_LABOR_NUMMER = 3
BLOCK_BELEG_KOMPLETT = 5
BLOCK_KENNZEICHNUNG = 10
BLOCK_KRANKHEIT = 13
BLOCK_ERGEBNIS_DATUM = 14
BLOCK_PROBENANZAHL_TITER = 15
BLOCK_NEG_SUS_POS = 16
BLOCK_CV = 18

FLOCK_START_MARKER = "Lab code"
FLOCK_END_MARKER = "Comment"


def parse_biochek(blocks: Sequence[Block]) -> LabResult:
    """Parse a single-flock BioChek report page."""
    texts = text_blocks_by_number(blocks)

    beleg_komplett = second_line(
        require(texts, BLOCK_BELEG_KOMPLETT, "lab reference"), "lab reference"
    ).replace(" ", "")
    labor_nummer = second_line(
        require(texts, BLOCK_LABOR_NUMMER, "lab number"), "lab number"
    ).replace(" ", "")
    kennzeichnung = second_line(
        require(texts, BLOCK_KENNZEICHNUNG, "flock label"), "flock label"
    ).replace(" ", "")

    datum_raw = require(texts, BLOCK_ERGEBNIS_DATUM, "test date")
    ergebnis_datum = to_slash_date(
        section(datum_raw, "Test Datum", "test date").replace(":", "")
    )

    krankheit_raw = require(texts, BLOCK_KRANKHEIT, "assay")
    krankheit = with_lab_suffix(
        krankheit_raw.split("Lot")[0].replace("Test", "").replace(":", "").strip(),
        BIOCHEK,
    )

    titer_raw, probenanzahl_raw = _split_titer_and_sample_count(
        require(texts, BLOCK_PROBENANZAHL_TITER, "sample count")
    )
    probenanzahl = as_int(probenanzahl_raw.replace(":", "").strip(), "sample count")
    titer = as_int(
        titer_raw.replace("Durchschnittstiter", "").replace(":", "").strip(), "titer"
    )

    neg, sus, pos = _parse_neg_sus_pos(require(texts, BLOCK_NEG_SUS_POS, "results"))

    cv_raw = require(texts, BLOCK_CV, "cv")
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
        raise ParseError("Missing sample count in block {}".format(BLOCK_PROBENANZAHL_TITER))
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
