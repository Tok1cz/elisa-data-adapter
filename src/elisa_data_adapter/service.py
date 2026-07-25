from dataclasses import dataclass
from enum import Enum
from typing import Iterator, List, Optional, Sequence, Set

from . import parsers
from .blocks import Block, Page, load_pages
from .deduplication import decide, next_position_lab
from .detection import detect_kind, is_multi_flock
from .errors import ElisaReaderError
from .models import LabResult, ReportKind
from .pagination import stitch_report
from .repository import ResultRepository


class Outcome(Enum):
    """What happened to a single report of a document."""

    INSERTED = "inserted"
    DUPLICATE = "duplicate"
    FAILED = "failed"


@dataclass(frozen=True)
class ReportOutcome:
    """The result of processing one report of a document."""

    outcome: Outcome
    result: Optional[LabResult] = None
    position_lab: Optional[int] = None
    error: Optional[ElisaReaderError] = None

    @property
    def inserted(self) -> bool:
        return self.outcome is Outcome.INSERTED


def read_document(
    pdf_path: str, repository: ResultRepository
) -> Iterator[ReportOutcome]:
    """Parse every report in ``pdf_path`` and store the ones that are new."""
    pages = load_pages(pdf_path)
    if pages and is_multi_flock(pages[0]):
        return _read_multi_flock(pages, repository)
    return _read_pages(pages, repository)


def _read_multi_flock(
    pages: Sequence[Page], repository: ResultRepository
) -> Iterator[ReportOutcome]:
    try:
        flocks = parsers.split_flocks(_all_blocks(pages))
    except ElisaReaderError as error:
        yield ReportOutcome(Outcome.FAILED, error=error)
        return
    for flock in flocks:
        yield _process(flock, ReportKind.BIOCHEK_MULTI_FLOCK, repository)


def _read_pages(
    pages: Sequence[Page], repository: ResultRepository
) -> Iterator[ReportOutcome]:
    consumed = set()  # type: Set[int]
    for index, page in enumerate(pages):
        if index in consumed:
            continue
        try:
            kind = detect_kind(page)
        except ElisaReaderError as error:
            yield ReportOutcome(Outcome.FAILED, error=error)
            continue
        blocks, continuation_pages = stitch_report(pages, index, kind)
        consumed.update(continuation_pages)
        yield _process(blocks, kind, repository)


def _process(
    blocks: Sequence[Block], kind: ReportKind, repository: ResultRepository
) -> ReportOutcome:
    try:
        result = parsers.parse(kind, blocks)
    except ElisaReaderError as error:
        return ReportOutcome(Outcome.FAILED, error=error)

    rows = repository.rows_for(result)
    decision = decide(result, rows)
    if decision.is_duplicate:
        return ReportOutcome(
            Outcome.DUPLICATE,
            result=result,
            position_lab=next_position_lab(result.query_layout, rows),
        )

    repository.add(result, decision.position_lab)
    return ReportOutcome(
        Outcome.INSERTED, result=result, position_lab=decision.position_lab
    )


def _all_blocks(pages: Sequence[Page]) -> List[Block]:
    blocks = []  # type: List[Block]
    for page in pages:
        blocks.extend(page)
    return blocks
