from typing import Dict, Iterable, Sequence, Tuple

from ..blocks import Block
from ..errors import ParseError

IDEXX = "IDEXX"
BIOCHEK = "BioChek"


def text_blocks_by_number(blocks: Iterable[Block]) -> Dict[int, str]:
    """Map block number to block text, keeping the last block of each number."""
    return {block.number: block.text for block in blocks if block.is_text}


def blocks_by_number(blocks: Iterable[Block]) -> Dict[int, str]:
    """Map block number to block text, ignoring the block type."""
    return {block.number: block.text for block in blocks}


def require(texts: Dict[int, str], number: int, description: str) -> str:
    try:
        return texts[number]
    except KeyError:
        raise ParseError("Missing {} in block {}".format(description, number))


def as_int(raw: str, description: str) -> int:
    try:
        return int(raw)
    except ValueError:
        raise ParseError("{} is not a number: {!r}".format(description, raw))


def section(raw: str, marker: str, description: str) -> str:
    """The part of ``raw`` that follows ``marker``."""
    parts = raw.split(marker)
    if len(parts) < 2:
        raise ParseError("Missing {!r} in {}".format(marker, description))
    return parts[1]


def second_line(raw: str, description: str) -> str:
    lines = raw.split("\n")
    if len(lines) < 2:
        raise ParseError("Missing value line in {}".format(description))
    return lines[1]


def to_slash_date(raw: str) -> str:
    return raw.strip().replace(".", "/")


def with_lab_suffix(disease: str, lab: str) -> str:
    return "-".join([disease.upper(), lab])


def parse_comment(comment: str) -> Tuple[str, str]:
    """Extract ``BelegKomplett`` and ``Kennzeichnung`` from a comment block."""
    beleg_komplett = None
    kennzeichnung = None
    for snippet in comment.replace(",", ";").split(";"):
        if "Lab" in snippet:
            value = section(snippet, ":", "lab reference").strip().replace(" ", "")
            beleg_komplett = value.split("\n")[0]
        if "Stall" in snippet:
            for line in snippet.split("\n"):
                if "Stall" in line:
                    kennzeichnung = line.strip()
    if beleg_komplett is None:
        raise ParseError("No lab reference in comment block")
    if kennzeichnung is None:
        kennzeichnung = comment
    return beleg_komplett, kennzeichnung


def count_results(snippets: Sequence[str]) -> Tuple[int, int, int]:
    """Count positive, negative and suspicious samples in result snippets."""
    pos = neg = sus = 0
    for snippet in snippets:
        if "Pos" in snippet:
            pos += 1
        if "Neg" in snippet:
            neg += 1
        if "Sus" in snippet:
            sus += 1
    return pos, neg, sus
