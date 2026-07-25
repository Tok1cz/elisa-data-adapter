import datetime
from abc import ABC, abstractmethod
from typing import Any, List, Sequence, Tuple

from .deduplication import DATE_FORMAT
from .models import POSITION_LAB, TABLE_NAME, LabResult, TableLayout

CONNECTION_TEMPLATE = (
    "DRIVER={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={db_path}"
)

BELEG_KOMPLETT_COLUMN = "BelegKomplett"


def select_statement(layout: TableLayout) -> str:
    return "SELECT {columns} FROM {table} WHERE {key} = ?".format(
        columns=", ".join(layout.columns), table=TABLE_NAME, key=BELEG_KOMPLETT_COLUMN
    )


def insert_statement(layout: TableLayout) -> str:
    placeholders = ", ".join("?" for _ in layout.columns)
    return "INSERT INTO {table} ({columns}) VALUES ({placeholders})".format(
        table=TABLE_NAME,
        columns=", ".join(layout.columns),
        placeholders=placeholders,
    )


class ResultRepository(ABC):
    """Storage for parsed ELISA results."""

    @abstractmethod
    def rows_for(self, result: LabResult) -> List[Sequence[Any]]:
        """The rows already stored for the document of ``result``."""

    @abstractmethod
    def add(self, result: LabResult, position_lab: int) -> None:
        """Store ``result`` under the given lab position."""


class AccessRepository(ResultRepository):
    """``LaborbefundT`` in the Microsoft Access practice database."""

    def __init__(self, connection):
        self._connection = connection

    @classmethod
    def connect(cls, db_path: str) -> "AccessRepository":
        import pyodbc

        return cls(pyodbc.connect(CONNECTION_TEMPLATE.format(db_path=db_path)))

    def close(self) -> None:
        self._connection.close()

    def rows_for(self, result: LabResult) -> List[Sequence[Any]]:
        cursor = self._connection.cursor()
        try:
            cursor.execute(
                select_statement(result.query_layout), result.beleg_komplett
            )
            return cursor.fetchall()
        finally:
            cursor.close()

    def add(self, result: LabResult, position_lab: int) -> None:
        cursor = self._connection.cursor()
        try:
            cursor.execute(
                insert_statement(result.insert_layout), result.row(position_lab)
            )
            self._connection.commit()
        finally:
            cursor.close()


class RecordingRepository(ResultRepository):
    """In-memory repository that records inserts instead of writing them.

    Stored results are served back in whichever layout the caller queries,
    with dates as ``datetime`` values just like the Access driver returns them.
    """

    def __init__(self, stored: Sequence[Tuple[LabResult, int]] = ()):
        self._stored = list(stored)
        self.inserted = []  # type: List[Tuple[LabResult, int]]

    @property
    def stored(self) -> List[Tuple[LabResult, int]]:
        return list(self._stored)

    def rows_for(self, result: LabResult) -> List[Sequence[Any]]:
        return [
            _as_row(stored, position_lab, result.query_layout)
            for stored, position_lab in self._stored
            if stored.beleg_komplett == result.beleg_komplett
        ]

    def add(self, result: LabResult, position_lab: int) -> None:
        self.inserted.append((result, position_lab))
        self._stored.append((result, position_lab))


def _as_row(
    result: LabResult, position_lab: int, layout: TableLayout
) -> Tuple[Any, ...]:
    values = {field: getattr(result, field, None) for field in layout.fields}
    values[POSITION_LAB] = position_lab
    values["ergebnis_datum"] = datetime.datetime.strptime(
        result.ergebnis_datum, DATE_FORMAT
    )
    return tuple(values[field] for field in layout.fields)
