class ElisaReaderError(Exception):
    """Base class for all errors raised by this package."""


class DocumentError(ElisaReaderError):
    """The PDF file could not be opened or read."""


class ParseError(ElisaReaderError):
    """A report page did not contain the expected data."""


class UnknownReportKind(ParseError):
    """The layout of a report page could not be recognised."""
