import pytest

from elisa_data_adapter.blocks import (
    Block,
    contains,
    find_by_number,
    find_containing,
    renumber_after,
)
from elisa_data_adapter.errors import ParseError


def text(number, body):
    return Block(text=body, number=number, block_type=0)


def image(number):
    return Block(text="<image>", number=number, block_type=1)


def test_from_tuple_reads_text_number_and_type():
    block = Block.from_tuple((0.0, 1.0, 2.0, 3.0, "body\n", 7, 0))

    assert block == Block(text="body\n", number=7, block_type=0)
    assert block.is_text


def test_image_blocks_are_not_text():
    assert not image(1).is_text


def test_find_by_number_ignores_image_blocks():
    blocks = [image(1), text(1, "wanted")]

    assert find_by_number(blocks, 1).text == "wanted"


def test_find_by_number_returns_none_when_missing():
    assert find_by_number([text(1, "a")], 2) is None


def test_find_containing_returns_first_match():
    blocks = [text(1, "Lab code: 1"), text(2, "Lab code: 2")]

    assert find_containing(blocks, "Lab code").number == 1


def test_find_containing_raises_when_absent():
    with pytest.raises(ParseError):
        find_containing([text(1, "a")], "Lab code")


def test_contains_checks_every_block():
    blocks = [text(1, "a"), text(2, "Firma")]

    assert contains(blocks, "Firma")
    assert not contains(blocks, "Assay")


def test_renumber_after_continues_previous_numbering():
    previous = [text(0, "a"), text(4, "b")]
    following = [text(0, "c"), text(1, "d")]

    assert [block.number for block in renumber_after(following, previous)] == [5, 6]
