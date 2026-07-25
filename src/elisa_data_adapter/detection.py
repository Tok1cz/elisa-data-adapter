from typing import Sequence

from .blocks import Block, contains, find_by_number
from .errors import UnknownReportKind
from .models import ReportKind

MULTI_FLOCK_MARKER = "Multiple Flocks"
MULTI_FLOCK_BLOCK_NUMBER = 2

TITER_GROUPS_MARKER = "Titergruppen"


def is_multi_flock(first_page: Sequence[Block]) -> bool:
    """Whether the document is a BioChek report covering several flocks."""
    header = find_by_number(first_page, MULTI_FLOCK_BLOCK_NUMBER)
    return header is not None and MULTI_FLOCK_MARKER in header.text


def detect_kind(page: Sequence[Block]) -> ReportKind:
    """Recognise the layout of a single report page by its header blocks."""
    for block in page:
        if block.number in (5, 7) and "Firma" in block.text:
            return ReportKind.BIOCHEK
        if TITER_GROUPS_MARKER in block.text:
            return ReportKind.IDEXX_TITER_GROUPS
        if block.number == 13 and "Test" in block.text:
            if contains(page, TITER_GROUPS_MARKER):
                return ReportKind.IDEXX_TITER_GROUPS
            return ReportKind.IDEXX_SMALL_FONT
        if block.number == 5 and "Test" in block.text:
            return ReportKind.IDEXX_BIG_FONT
    raise UnknownReportKind("Could not parse page.")
