import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

FIXTURES_ROOT = os.path.join(ROOT, "tests", "fixtures")

# Small, anonymized samples committed to the repo - always present, never skipped.
SAMPLE_PDFS = {
    "biochek": os.path.join(FIXTURES_ROOT, "sample_biochek.pdf"),
    "biochek_multi_flock": os.path.join(
        FIXTURES_ROOT, "sample_biochek_multi_flock.pdf"
    ),
    "idexx_small_font": os.path.join(FIXTURES_ROOT, "sample_idexx_small_font.pdf"),
    "idexx_big_font": os.path.join(FIXTURES_ROOT, "sample_idexx_big_font.pdf"),
    # Filename intentionally contains spaces: exercises the CLI's unquoted-path
    # rejoining (see test_entry_point_runs_as_a_subprocess in test_cli.py).
    "idexx_titer_groups": os.path.join(
        FIXTURES_ROOT, "sample idexx titer groups.pdf"
    ),
    "mixed": os.path.join(FIXTURES_ROOT, "sample_mixed.pdf"),
    # BioChek Software 2026.1 layout: reports run on across page breaks.
    "biochek_continuous": os.path.join(
        FIXTURES_ROOT, "sample_biochek_continuous.pdf"
    ),
}

# The full real-customer corpus, kept locally only (gitignored, never committed).
# Not required to run the suite; only used by tests that opt in via private_pdf().
PRIVATE_PDF_ROOT = os.path.join(FIXTURES_ROOT, "private")


def sample_pdf(name):
    path = SAMPLE_PDFS[name]
    if not os.path.exists(path):
        pytest.skip("sample PDF not available: {}".format(path))
    return path


def private_pdf(*relative_parts):
    """Path into the local-only, gitignored real-PDF corpus (skips if absent)."""
    path = os.path.join(PRIVATE_PDF_ROOT, *relative_parts)
    if not os.path.exists(path):
        pytest.skip("private sample PDF not available: {}".format(path))
    return path


@pytest.fixture
def repository():
    from elisa_data_adapter.repository import RecordingRepository

    return RecordingRepository()
