"""Locate bundled data files both from source and inside the frozen exe."""
import os
import sys


def resource_path(*parts: str) -> str:
    """Absolute path to a bundled resource.

    When frozen by PyInstaller, data files added via the spec's ``datas`` live
    under ``sys._MEIPASS``. From source they live next to the package, under
    ``src/``.
    """
    if getattr(sys, "frozen", False):
        base = sys._MEIPASS  # type: ignore[attr-defined]
    else:
        # this file is src/elisa_data_adapter/ui/resources.py -> up to src/
        base = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..")
        )
    return os.path.join(base, *parts)
