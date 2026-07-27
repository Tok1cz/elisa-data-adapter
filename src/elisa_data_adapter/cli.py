import sys
from typing import Iterable, List, Optional

from .errors import ElisaReaderError
from .models import LabResult
from .repository import AccessRepository, RecordingRepository, ResultRepository
from .service import Outcome, ReportOutcome, read_document

DB_PATH = r"C:\synch\Server DB.accdb"

DRY_RUN_FLAG = "--dry-run"

# The exe shows the GUI by default; this flag forces the old text output, for
# headless runs and field debugging (``elisa-data-adapter.exe --console <pdf>``).
CONSOLE_FLAG = "--console"

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_ERROR = 1

USAGE = "usage: elisa-data-adapter [--dry-run] <pdf path>"


def report_line(outcome: ReportOutcome) -> str:
    """The console line describing what happened to one report."""
    if outcome.outcome is Outcome.DUPLICATE:
        return "Entry already exists, Skipping: row {} = {}".format(
            outcome.result.insert_layout.columns,
            outcome.result.row(outcome.position_lab),
        )
    if outcome.outcome is Outcome.FAILED:
        return str(outcome.error)
    return "New entry for {} - LabPos {} created: {} | row {} = {}".format(
        outcome.result.beleg_komplett,
        outcome.position_lab,
        _describe(outcome.result),
        outcome.result.insert_layout.columns,
        outcome.result.row(outcome.position_lab),
    )


def _describe(result: LabResult) -> str:
    return "{} {} {} ({} samples)".format(
        result.krankheit,
        result.kennzeichnung,
        result.ergebnis_datum,
        result.probenanzahl,
    )


def run(pdf_path: str, repository: ResultRepository) -> List[ReportOutcome]:
    """Process one PDF and print a line per report."""
    outcomes = []  # type: List[ReportOutcome]
    for outcome in read_document(pdf_path, repository):
        print(report_line(outcome))
        outcomes.append(outcome)
    return outcomes


def parse_args(argv: Iterable[str]) -> Optional[dict]:
    """Split the command line into a PDF path and the dry run flag.

    The Access front end passes unquoted paths, so all remaining arguments are
    joined back into a single path.
    """
    arguments = [argument for argument in argv]
    dry_run = DRY_RUN_FLAG in arguments
    parts = [argument for argument in arguments if argument != DRY_RUN_FLAG]
    pdf_path = " ".join(parts).strip()
    if not pdf_path:
        return None
    return {"pdf_path": pdf_path, "dry_run": dry_run}


def main(argv: Optional[Iterable[str]] = None) -> int:
    options = parse_args(sys.argv[1:] if argv is None else argv)
    if options is None:
        print(USAGE)
        return EXIT_USAGE

    if options["dry_run"]:
        repository = RecordingRepository()  # type: ResultRepository
    else:
        repository = AccessRepository.connect(DB_PATH)

    try:
        run(options["pdf_path"], repository)
    except ElisaReaderError as error:
        print(error)
        return EXIT_ERROR
    return EXIT_OK
