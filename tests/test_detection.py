import pytest

from elisa_data_adapter.blocks import Block
from elisa_data_adapter.detection import detect_kind, is_multi_flock
from elisa_data_adapter.errors import UnknownReportKind
from elisa_data_adapter.models import ReportKind


def text(number, body):
    return Block(text=body, number=number, block_type=0)


def test_multi_flock_is_recognised_by_its_header():
    assert is_multi_flock([text(2, "Report Multiple Flocks\n")])


def test_single_flock_header_is_not_multi_flock():
    assert not is_multi_flock([text(2, "Report Single Flock\n")])


def test_missing_header_block_is_not_multi_flock():
    assert not is_multi_flock([text(0, "Testlaufbefund\n")])


@pytest.mark.parametrize("number", [5, 7])
def test_biochek_is_recognised_by_firma_block(number):
    assert detect_kind([text(number, "Firma :\n25-2022\n")]) is ReportKind.BIOCHEK


def test_titer_groups_are_recognised_by_their_marker():
    blocks = [text(4, "Titergruppen\n")]

    assert detect_kind(blocks) is ReportKind.IDEXX_TITER_GROUPS


def test_small_font_is_recognised_by_block_thirteen():
    blocks = [text(13, "Test\nDatum\n")]

    assert detect_kind(blocks) is ReportKind.IDEXX_SMALL_FONT


def test_small_font_with_histogram_is_a_titer_group_report():
    blocks = [text(13, "Test\nDatum\n"), text(20, "Titergruppen\n")]

    assert detect_kind(blocks) is ReportKind.IDEXX_TITER_GROUPS


def test_big_font_is_recognised_by_block_five():
    blocks = [text(5, "Test\nDatum\n10.01.2023\n")]

    assert detect_kind(blocks) is ReportKind.IDEXX_BIG_FONT


def test_unknown_layout_is_rejected():
    with pytest.raises(UnknownReportKind):
        detect_kind([text(0, "Testlaufbefund\n")])
