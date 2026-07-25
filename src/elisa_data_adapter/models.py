from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Tuple

TABLE_NAME = "LaborbefundT"

MATERIAL = "Serum"
METHODE = "ELISA"

POSITION_LAB = "position_lab"

COLUMNS_BIG = (
    "BelegKomplett",
    "PositionLab",
    "ErgebnissDatum",
    "Labornummer",
    "Material",
    "Kennzeichnung",
    "Methode",
    "Krankheit",
    "Probenanzahl",
    "AnzahlPos",
    "AnzahlNeg",
    "na",
    "Titer",
    "cv",
)

COLUMNS_SMALL = (
    "BelegKomplett",
    "PositionLab",
    "ErgebnissDatum",
    "Material",
    "Kennzeichnung",
    "Methode",
    "Krankheit",
    "Probenanzahl",
    "AnzahlPos",
    "AnzahlNeg",
    "na",
)

COLUMNS_MULTI = (
    "BelegKomplett",
    "PositionLab",
    "ErgebnissDatum",
    "Labornummer",
    "Material",
    "Kennzeichnung",
    "Methode",
    "Krankheit",
    "Probenanzahl",
    "Titer",
    "cv",
)

FIELDS_BIG = (
    "beleg_komplett",
    POSITION_LAB,
    "ergebnis_datum",
    "labor_nummer",
    "material",
    "kennzeichnung",
    "methode",
    "krankheit",
    "probenanzahl",
    "pos",
    "neg",
    "sus",
    "titer",
    "cv",
)

FIELDS_SMALL = (
    "beleg_komplett",
    POSITION_LAB,
    "ergebnis_datum",
    "material",
    "kennzeichnung",
    "methode",
    "krankheit",
    "probenanzahl",
    "pos",
    "neg",
    "sus",
)

FIELDS_MULTI = (
    "beleg_komplett",
    POSITION_LAB,
    "ergebnis_datum",
    "labor_nummer",
    "material",
    "kennzeichnung",
    "methode",
    "krankheit",
    "probenanzahl",
    "titer",
    "cv",
)


class ReportKind(Enum):
    """Recognised report layouts, named after the lab and the page style."""

    BIOCHEK = "biochek"
    BIOCHEK_MULTI_FLOCK = "biochek_multi_flock"
    IDEXX_SMALL_FONT = "idexx_small_font"
    IDEXX_BIG_FONT = "idexx_big_font"
    IDEXX_TITER_GROUPS = "idexx_titer_groups"


@dataclass(frozen=True)
class TableLayout:
    """Column and field order of a ``LaborbefundT`` row."""

    columns: Tuple[str, ...]
    fields: Tuple[str, ...]

    def index_of(self, field: str) -> int:
        return self.fields.index(field)


LAYOUT_BIG = TableLayout(COLUMNS_BIG, FIELDS_BIG)
LAYOUT_SMALL = TableLayout(COLUMNS_SMALL, FIELDS_SMALL)
LAYOUT_MULTI = TableLayout(COLUMNS_MULTI, FIELDS_MULTI)

INSERT_LAYOUTS = {
    ReportKind.BIOCHEK: LAYOUT_BIG,
    ReportKind.IDEXX_TITER_GROUPS: LAYOUT_BIG,
    ReportKind.IDEXX_SMALL_FONT: LAYOUT_SMALL,
    ReportKind.IDEXX_BIG_FONT: LAYOUT_SMALL,
    ReportKind.BIOCHEK_MULTI_FLOCK: LAYOUT_MULTI,
}

QUERY_LAYOUTS = {
    ReportKind.BIOCHEK: LAYOUT_BIG,
    ReportKind.IDEXX_TITER_GROUPS: LAYOUT_BIG,
    ReportKind.IDEXX_SMALL_FONT: LAYOUT_SMALL,
    ReportKind.IDEXX_BIG_FONT: LAYOUT_SMALL,
    ReportKind.BIOCHEK_MULTI_FLOCK: LAYOUT_BIG,
}


@dataclass(frozen=True)
class LabResult:
    """A single ELISA result ready to be stored in ``LaborbefundT``."""

    kind: ReportKind
    beleg_komplett: str
    ergebnis_datum: str
    krankheit: str
    probenanzahl: int
    kennzeichnung: str
    labor_nummer: Optional[str] = None
    pos: Optional[int] = None
    neg: Optional[int] = None
    sus: Optional[int] = None
    titer: Optional[int] = None
    cv: Optional[int] = None
    material: str = MATERIAL
    methode: str = METHODE

    @property
    def insert_layout(self) -> TableLayout:
        return INSERT_LAYOUTS[self.kind]

    @property
    def query_layout(self) -> TableLayout:
        return QUERY_LAYOUTS[self.kind]

    def values(self) -> Tuple[Any, ...]:
        """The result fields in table column order, without ``PositionLab``."""
        fields = self.insert_layout.fields
        return tuple(getattr(self, name) for name in fields if name != POSITION_LAB)

    def row(self, position_lab: int) -> Tuple[Any, ...]:
        """The full table row, with ``PositionLab`` in its second column."""
        values = self.values()
        return values[:1] + (position_lab,) + values[1:]
