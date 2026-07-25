import datetime
from dataclasses import dataclass
from typing import Any, Callable, Sequence

from .models import POSITION_LAB, LabResult, ReportKind, TableLayout

DUPLICATE_POSITION_LAB = -999
FIRST_POSITION_LAB = 1
MAX_POSITION_LAB = 100
DATE_FORMAT = "%d/%m/%Y"

Comparator = Callable[[Any, Any], bool]


def _equal(stored: Any, parsed: Any) -> bool:
    return stored == parsed


def _same_date(stored: Any, parsed: Any) -> bool:
    return stored == datetime.datetime.strptime(parsed, DATE_FORMAT)


def _contains(stored: Any, parsed: Any) -> bool:
    return str(parsed).lower() in str(stored).lower()


_TITER_MATCH = (
    ("beleg_komplett", _equal),
    ("ergebnis_datum", _same_date),
    ("labor_nummer", _equal),
    ("titer", _equal),
    ("cv", _equal),
)

_COUNT_MATCH = (
    ("beleg_komplett", _equal),
    ("ergebnis_datum", _same_date),
    ("material", _equal),
    ("krankheit", _contains),
    ("probenanzahl", _equal),
    ("pos", _equal),
    ("neg", _equal),
    ("sus", _equal),
)

DUPLICATE_CRITERIA = {
    ReportKind.BIOCHEK: _TITER_MATCH,
    ReportKind.BIOCHEK_MULTI_FLOCK: _TITER_MATCH,
    ReportKind.IDEXX_SMALL_FONT: _COUNT_MATCH,
    ReportKind.IDEXX_BIG_FONT: _COUNT_MATCH,
    ReportKind.IDEXX_TITER_GROUPS: (
        ("beleg_komplett", _equal),
        ("ergebnis_datum", _same_date),
        ("titer", _equal),
    ),
}


@dataclass(frozen=True)
class Decision:
    """Whether a result may be stored, and under which lab position."""

    is_duplicate: bool
    position_lab: int


def is_duplicate(result: LabResult, row: Sequence[Any]) -> bool:
    """Whether a stored row describes the same result."""
    layout = result.query_layout
    criteria = DUPLICATE_CRITERIA[result.kind]
    return all(
        matches(row[layout.index_of(field)], getattr(result, field))
        for field, matches in criteria
    )


def next_position_lab(layout: TableLayout, rows: Sequence[Sequence[Any]]) -> int:
    """The next free lab position for a document.

    Positions of 100 and above belong to unrelated entries and are ignored.
    """
    index = layout.index_of(POSITION_LAB)
    positions = [row[index] for row in rows if row[index] < MAX_POSITION_LAB]
    if not positions:
        return FIRST_POSITION_LAB
    return max(positions) + 1


def decide(result: LabResult, rows: Sequence[Sequence[Any]]) -> Decision:
    """Compare a parsed result against the rows already stored for its document."""
    if any(is_duplicate(result, row) for row in rows):
        return Decision(True, DUPLICATE_POSITION_LAB)
    return Decision(False, next_position_lab(result.query_layout, rows))
