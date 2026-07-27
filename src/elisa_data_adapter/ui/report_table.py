"""Turn a stream of :class:`ReportOutcome` into a renderable table.

Pure logic, free of any GUI toolkit, so it can be unit tested. The widget layer
(:mod:`elisa_data_adapter.ui.app`) only lays the result out on screen.

Different report kinds insert different column sets (``COLUMNS_BIG`` /
``COLUMNS_SMALL`` / ``COLUMNS_MULTI``). The table shows the union of the columns
actually present in the run, ordered like ``COLUMNS_BIG``, so a mixed PDF still
lines up in one grid. The values come straight from the same
``insert_layout.columns`` / ``row(position_lab)`` pair that the console output in
``cli.report_line`` uses, so the GUI and the log agree.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Sequence

from ..models import COLUMNS_BIG
from ..service import Outcome, ReportOutcome

STATUS_COLUMN = "Status"

STATUS_INSERTED = "Inserted"
STATUS_SKIPPED = "Skipped"
STATUS_FAILED = "Failed"

_STATUS_BY_OUTCOME = {
    Outcome.INSERTED: STATUS_INSERTED,
    Outcome.DUPLICATE: STATUS_SKIPPED,
    Outcome.FAILED: STATUS_FAILED,
}


@dataclass(frozen=True)
class TableRow:
    """One processed report, ready to render."""

    status: str
    #: Column name -> cell text, for the columns this report's layout inserts.
    values: Dict[str, str] = field(default_factory=dict)
    #: Set on failed reports; there are no column values to show.
    error: str = ""

    @property
    def failed(self) -> bool:
        return self.status == STATUS_FAILED


@dataclass(frozen=True)
class Table:
    """Everything the results view needs to draw itself."""

    headers: List[str]
    rows: List[TableRow]
    summary: str


def _cell(value: object) -> str:
    """Render a single database value as table text (``None`` -> blank)."""
    if value is None:
        return ""
    return str(value)


def _row_values(outcome: ReportOutcome) -> Dict[str, str]:
    """Column name -> text for one inserted/skipped report."""
    layout = outcome.result.insert_layout
    row = outcome.result.row(outcome.position_lab)
    return {column: _cell(value) for column, value in zip(layout.columns, row)}


def _present_columns(rows: Sequence[TableRow]) -> List[str]:
    """Columns that appear in at least one row, in ``COLUMNS_BIG`` order."""
    seen = set()  # type: set
    for row in rows:
        seen.update(row.values)
    ordered = [column for column in COLUMNS_BIG if column in seen]
    extras = [column for column in sorted(seen) if column not in COLUMNS_BIG]
    return ordered + extras


def _summary(rows: Sequence[TableRow]) -> str:
    inserted = sum(1 for row in rows if row.status == STATUS_INSERTED)
    skipped = sum(1 for row in rows if row.status == STATUS_SKIPPED)
    failed = sum(1 for row in rows if row.status == STATUS_FAILED)
    return "{} inserted · {} skipped · {} failed".format(
        inserted, skipped, failed
    )


def build_table(outcomes: Sequence[ReportOutcome]) -> Table:
    """Build the results table for a finished run."""
    rows = []  # type: List[TableRow]
    for outcome in outcomes:
        status = _STATUS_BY_OUTCOME[outcome.outcome]
        if outcome.outcome is Outcome.FAILED:
            rows.append(TableRow(status=status, error=str(outcome.error)))
        else:
            rows.append(TableRow(status=status, values=_row_values(outcome)))

    headers = [STATUS_COLUMN] + _present_columns(rows)
    return Table(headers=headers, rows=rows, summary=_summary(rows))
