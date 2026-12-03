from typing import Callable, Sequence

from ..blocks import Block
from ..models import LabResult, ReportKind
from .biochek import parse_biochek, parse_multi_flock, split_flocks, split_reports
from .idexx import parse_big_font, parse_small_font, parse_titer_groups

PARSERS = {
    ReportKind.BIOCHEK: parse_biochek,
    ReportKind.BIOCHEK_MULTI_FLOCK: parse_multi_flock,
    ReportKind.IDEXX_SMALL_FONT: parse_small_font,
    ReportKind.IDEXX_BIG_FONT: parse_big_font,
    ReportKind.IDEXX_TITER_GROUPS: parse_titer_groups,
}  # type: dict


def parse(kind: ReportKind, blocks: Sequence[Block]) -> LabResult:
    return PARSERS[kind](blocks)


__all__ = [
    "PARSERS",
    "parse",
    "parse_biochek",
    "parse_big_font",
    "parse_multi_flock",
    "parse_small_font",
    "parse_titer_groups",
    "split_flocks",
    "split_reports",
]
