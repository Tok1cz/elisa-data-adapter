import re
from typing import List, Sequence

from ..blocks import Block
from ..errors import ParseError
from ..models import LabResult, ReportKind
from ._common import (
    IDEXX,
    as_int,
    blocks_by_number,
    count_results,
    parse_comment,
    require,
    second_line,
    section,
    text_blocks_by_number,
    to_slash_date,
    with_lab_suffix,
)

SMALL_FONT_BLOCK_ERGEBNIS_DATUM = 14
SMALL_FONT_BLOCK_PROBENANZAHL = 16
SMALL_FONT_BLOCK_KRANKHEIT = 26
SMALL_FONT_BLOCK_COMMENT = 30

BIG_FONT_BLOCK_ERGEBNIS_DATUM = 3
BIG_FONT_BLOCK_HEADER = 5
BIG_FONT_BLOCK_RESULTS = 6
BIG_FONT_FALLBACK_RESULT_INDEX = 7

TITER_GROUPS_BLOCK_PROBENANZAHL = 3
TITER_GROUPS_BLOCK_TITER = 5
TITER_GROUPS_BLOCK_CV = 7
TITER_GROUPS_BLOCK_ERGEBNIS_DATUM = 11
TITER_GROUPS_BLOCK_KRANKHEIT = 12
TITER_GROUPS_BLOCK_COMMENT = 16

PLATE_HEADER_WELLS = ("A1", "A2", "A3", "A4")

# Some labs now print an extra reference control pair directly after the
# neg./pos. plate controls (usually wells A5/A6). It is only present on some
# reports, so we only filter it out when its marker actually shows up.
REFERENCE_CONTROL_MARKER = "AI-2025"
_REFERENCE_CONTROL_PATTERN = re.compile(
    r"(?:Pos|Neg|Sus)\n{}\n\S+\n[^\n]*\n".format(re.escape(REFERENCE_CONTROL_MARKER))
)


def parse_small_font(blocks: Sequence[Block]) -> LabResult:
    """Parse an IDEXX report rendered in the small font layout."""
    texts = text_blocks_by_number(blocks)
    comment = require(texts, SMALL_FONT_BLOCK_COMMENT, "comment")

    return LabResult(
        kind=ReportKind.IDEXX_SMALL_FONT,
        beleg_komplett=_small_font_beleg_komplett(comment),
        ergebnis_datum=to_slash_date(
            require(texts, SMALL_FONT_BLOCK_ERGEBNIS_DATUM, "test date")
            .replace(" ", "")
            .replace("\n", "")
        ),
        kennzeichnung=_small_font_kennzeichnung(comment),
        krankheit=_krankheit_from_last_line(
            require(texts, SMALL_FONT_BLOCK_KRANKHEIT, "assay")
        ),
        probenanzahl=as_int(
            require(texts, SMALL_FONT_BLOCK_PROBENANZAHL, "sample count")
            .replace("\n", "")
            .replace(" ", ""),
            "sample count",
        ),
        **_counted_results(_sample_result_snippets(blocks))
    )


def parse_big_font(blocks: Sequence[Block]) -> LabResult:
    """Parse an IDEXX report rendered in the big font layout."""
    texts = text_blocks_by_number(blocks)
    header = require(texts, BIG_FONT_BLOCK_HEADER, "header")
    comment = section(header, "Kommentar", "header")
    beleg_komplett, kennzeichnung = parse_comment(comment)

    return LabResult(
        kind=ReportKind.IDEXX_BIG_FONT,
        beleg_komplett=beleg_komplett,
        ergebnis_datum=to_slash_date(
            section(
                require(texts, BIG_FONT_BLOCK_ERGEBNIS_DATUM, "test date")
                .replace(" ", "")
                .replace("\n", ""),
                "Datum",
                "test date",
            )
        ),
        kennzeichnung=kennzeichnung,
        krankheit=_krankheit_from_last_line(header),
        probenanzahl=as_int(
            section(header, "Anzahl", "sample count").strip().split("\n")[0].strip(),
            "sample count",
        ),
        **_counted_results(_big_font_result_snippets(blocks, texts))
    )


def parse_titer_groups(blocks: Sequence[Block]) -> LabResult:
    """Parse an IDEXX report with a titer group histogram."""
    texts = blocks_by_number(blocks)
    beleg_komplett, kennzeichnung = parse_comment(
        require(texts, TITER_GROUPS_BLOCK_COMMENT, "comment")
    )

    krankheit_raw = require(texts, TITER_GROUPS_BLOCK_KRANKHEIT, "assay")
    cv_raw = second_line(require(texts, TITER_GROUPS_BLOCK_CV, "cv"), "cv")

    return LabResult(
        kind=ReportKind.IDEXX_TITER_GROUPS,
        beleg_komplett=beleg_komplett,
        ergebnis_datum=to_slash_date(
            second_line(
                require(texts, TITER_GROUPS_BLOCK_ERGEBNIS_DATUM, "test date"),
                "test date",
            )
        ),
        kennzeichnung=kennzeichnung,
        krankheit=with_lab_suffix(krankheit_raw.split("-")[-1].strip(), IDEXX),
        probenanzahl=as_int(
            second_line(
                require(texts, TITER_GROUPS_BLOCK_PROBENANZAHL, "sample count"),
                "sample count",
            ),
            "sample count",
        ),
        titer=as_int(
            second_line(require(texts, TITER_GROUPS_BLOCK_TITER, "titer"), "titer"),
            "titer",
        ),
        cv=_percent_to_int(cv_raw),
    )


def _counted_results(snippets: Sequence[str]) -> dict:
    pos, neg, sus = count_results(snippets)
    return {"pos": pos, "neg": neg, "sus": sus}


def _sample_result_snippets(blocks: Sequence[Block]) -> List[str]:
    """Block texts describing a single sample result.

    Plate controls (A1-A4) and, when present, the AI-2025 reference control
    that some labs now print right after them are excluded.
    """
    snippets = []
    for block in blocks:
        lines = block.text.split("\n")
        if (
            len(lines) > 1
            and lines[1] not in PLATE_HEADER_WELLS
            and lines[1] != REFERENCE_CONTROL_MARKER
        ):
            snippets.append(block.text)
    return snippets


def _big_font_result_snippets(blocks: Sequence[Block], texts: dict) -> List[str]:
    raw = require(texts, BIG_FONT_BLOCK_RESULTS, "results")
    try:
        return _big_font_result_lines(raw)
    except ParseError:
        if len(blocks) <= BIG_FONT_FALLBACK_RESULT_INDEX:
            raise
        return _big_font_result_lines(blocks[BIG_FONT_FALLBACK_RESULT_INDEX].text)


def _big_font_result_lines(raw: str) -> List[str]:
    results = section(raw, "Ergebnis", "results")
    after_plate_header = section(results, "A4", "results")
    return _REFERENCE_CONTROL_PATTERN.sub("", after_plate_header).split("\n")


def _small_font_beleg_komplett(comment: str) -> str:
    for snippet in _comment_snippets(comment):
        if "Lab" in snippet:
            first_line = snippet.strip().split("\n")[0]
            parts = first_line.split(" ")
            if len(parts) < 2:
                raise ParseError("Malformed lab reference: {!r}".format(first_line))
            return parts[1].strip()
    raise ParseError("No lab reference in comment block")


def _small_font_kennzeichnung(comment: str) -> str:
    snippets = _comment_snippets(comment)
    stall = [snippet for snippet in snippets if "Stall" in snippet]
    if stall:
        return stall[-1].strip().replace("\n", "")
    if len(snippets) < 3:
        raise ParseError("No flock label in comment block")
    return snippets[2].replace(" ", "").replace("\n", "")


def _comment_snippets(comment: str) -> List[str]:
    return comment.replace(",", ";").split(";")


def _krankheit_from_last_line(raw: str) -> str:
    disease = raw.strip().split("\n")[-1].replace(" ", "")
    return with_lab_suffix(disease, IDEXX)


def _percent_to_int(raw: str) -> int:
    try:
        return int(float(raw.replace(",", ".")))
    except ValueError:
        raise ParseError("cv is not a number: {!r}".format(raw))
