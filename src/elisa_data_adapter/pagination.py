from typing import List, Sequence, Tuple

from .blocks import Block, Page, renumber_after
from .models import ReportKind

CONTINUATION_MARKERS_BIOCHEK = ("pos", "neg", "sus")
CONTINUATION_MARKER_IDEXX = "Vertiefung"


def _continues_biochek(page: Sequence[Block]) -> bool:
    if not page:
        return False
    return any(marker in page[0].text for marker in CONTINUATION_MARKERS_BIOCHEK)


def _continues_idexx_small_font(page: Sequence[Block]) -> bool:
    if len(page) < 4:
        return False
    return CONTINUATION_MARKER_IDEXX in page[3].text


_CONTINUATION_CHECKS = {
    ReportKind.BIOCHEK: _continues_biochek,
    ReportKind.IDEXX_SMALL_FONT: _continues_idexx_small_font,
}


def stitch_report(
    pages: Sequence[Page], start: int, kind: ReportKind
) -> Tuple[Page, List[int]]:
    """Join the report starting at ``pages[start]`` with its continuation pages.

    Returns the combined blocks and the indices of the consumed follow-up pages.
    """
    continues = _CONTINUATION_CHECKS.get(kind)
    blocks = list(pages[start])
    consumed = []  # type: List[int]
    if continues is None:
        return blocks, consumed

    previous = list(pages[start])
    index = start + 1
    while index < len(pages) and continues(pages[index]):
        appended = renumber_after(pages[index], previous)
        blocks.extend(appended)
        previous = appended
        consumed.append(index)
        index += 1

    return blocks, consumed
