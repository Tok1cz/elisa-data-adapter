from dataclasses import dataclass, replace
from typing import Iterable, List, Optional, Sequence

import fitz

from .errors import DocumentError, ParseError

TEXT_BLOCK = 0


@dataclass(frozen=True)
class Block:
    """A text block of a PDF page as returned by ``page.get_text("blocks")``."""

    text: str
    number: int
    block_type: int

    @property
    def is_text(self) -> bool:
        return self.block_type == TEXT_BLOCK

    @classmethod
    def from_tuple(cls, raw: Sequence) -> "Block":
        return cls(text=raw[4], number=raw[5], block_type=raw[6])

    def renumbered(self, number: int) -> "Block":
        return replace(self, number=number)


Page = List[Block]


def load_pages(pdf_path: str) -> List[Page]:
    """Read every page of ``pdf_path`` as a list of blocks."""
    try:
        document = fitz.open(pdf_path)
    except Exception as error:
        raise DocumentError("Could not open {}: {}".format(pdf_path, error))

    with document:
        return [
            [Block.from_tuple(raw) for raw in page.get_text("blocks")]
            for page in document.pages()
        ]


def find_by_number(blocks: Iterable[Block], number: int) -> Optional[Block]:
    """The first text block with the given block number, if any."""
    for block in blocks:
        if block.is_text and block.number == number:
            return block
    return None


def find_containing(blocks: Iterable[Block], needle: str) -> Block:
    """The first block whose text contains ``needle``."""
    for block in blocks:
        if needle in block.text:
            return block
    raise ParseError("No block containing {!r}".format(needle))


def contains(blocks: Iterable[Block], needle: str) -> bool:
    return any(needle in block.text for block in blocks)


def renumber_after(blocks: Sequence[Block], previous: Sequence[Block]) -> Page:
    """Shift block numbers so that ``blocks`` continue after ``previous``.

    Block numbers restart on every PDF page, but parsers address blocks by
    number across a stitched multi-page report.
    """
    offset = previous[-1].number + 1
    return [block.renumbered(block.number + offset) for block in blocks]
