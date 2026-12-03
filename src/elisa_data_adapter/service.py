from dataclasses import dataclass
from enum import Enum
from typing import Callable, Iterator, List, Optional, Sequence, Set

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


# ``(done, total)`` — how many units of work have finished out of the total.
ProgressCallback = Callable[[int, int], None]


def _noop_progress(done: int, total: int) -> None:
    """Default progress sink used when the caller does not want progress."""


def read_document(
    pdf_path: str,
    repository: ResultRepository,
    on_progress: Optional[ProgressCallback] = None,
) -> Iterator[ReportOutcome]:
    """Parse every report in ``pdf_path`` and store the ones that are new.

    ``on_progress(done, total)`` is called once the total amount of work is
    known and again after every unit of work; ``total`` may be ``0`` for an
    empty document. It is optional so ``cli.run`` and the tests are unaffected.
    """
    progress = on_progress or _noop_progress
    pages = load_pages(pdf_path)
    if pages and is_multi_flock(pages[0]):
        return _read_multi_flock(pages, repository, progress)
    return _read_pages(pages, repository, progress)


def _read_multi_flock(
    pages: Sequence[Page],
    repository: ResultRepository,
    progress: ProgressCallback,
) -> Iterator[ReportOutcome]:
    try:
        flocks = parsers.split_flocks(_all_blocks(pages))
    except ElisaReaderError as error:
        progress(1, 1)
        yield ReportOutcome(Outcome.FAILED, error=error)
        return
    total = len(flocks)
    progress(0, total)
    for done, flock in enumerate(flocks, start=1):
        outcome = _process(flock, ReportKind.BIOCHEK_MULTI_FLOCK, repository)
        progress(done, total)
        yield outcome


def _read_pages(
    pages: Sequence[Page],
    repository: ResultRepository,
    progress: ProgressCallback,
) -> Iterator[ReportOutcome]:
    total = len(pages)
    progress(0, total)
    consumed = set()  # type: Set[int]
    for index, page in enumerate(pages):
        if index in consumed:
            progress(index + 1, total)
            continue
        try:
            kind = detect_kind(page)
        except ElisaReaderError as error:
            progress(index + 1, total)
            yield ReportOutcome(Outcome.FAILED, error=error)
            continue
        blocks, continuation_pages = stitch_report(pages, index, kind)
        consumed.update(continuation_pages)
        last_page = max([index] + continuation_pages)
        for report in _reports(blocks, kind):
            outcome = _process(report, kind, repository)
            yield outcome
        progress(last_page + 1, total)


def _reports(blocks: Sequence[Block], kind: ReportKind) -> List[List[Block]]:
    """The reports in stitched pages: BioChek runs several onto one page."""
    if kind is ReportKind.BIOCHEK:
        return parsers.split_reports(blocks)
    return [list(blocks)]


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
