"""Entry point for the frozen ``elisa-data-adapter.exe``.

Called by the Access front end as ``elisa-data-adapter.exe <pdf path>``. By
default it opens the CustomTkinter window; pass ``--console`` to fall back to the
old text output (headless runs, field debugging).
"""
import os
import sys
import traceback

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from elisa_data_adapter.cli import CONSOLE_FLAG, main as console_main, parse_args
from elisa_data_adapter.logs import configure_logging, get_logger


def main():
    argv = sys.argv[1:]
    if CONSOLE_FLAG in argv:
        return console_main([arg for arg in argv if arg != CONSOLE_FLAG])

    configure_logging()
    try:
        from elisa_data_adapter.ui.app import run_gui

        options = parse_args(argv)
        if options is None:
            return run_gui(None, False)
        return run_gui(options["pdf_path"], options["dry_run"])
    except Exception:
        get_logger().error("Fatal launcher error:\n%s", traceback.format_exc())
        return 1


if __name__ == "__main__":
    sys.exit(main())
