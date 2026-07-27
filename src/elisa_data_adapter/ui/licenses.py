"""A small window listing the licenses of the app and its dependencies.

The license texts are shipped as files under ``src/third_party_licenses`` and
bundled into the exe via the PyInstaller spec's ``datas``. Keeping them as
committed files (rather than reading package metadata at runtime) means the page
works identically from source and inside the frozen onedir build.
"""
import os
from typing import List, Optional, Tuple

import customtkinter as ctk

from ..logs import get_logger
from .resources import resource_path

LICENSES_DIR = "third_party_licenses"

# (display label, filename). Order shown in the selector.
LICENSES = [
    ("ELISA Data Adapter (AGPL-3.0)", "elisa-data-adapter-AGPL-3.0.txt"),
    ("PyMuPDF (AGPL-3.0)", "pymupdf-AGPL-3.0.txt"),
    ("pyodbc (MIT-0)", "pyodbc-MIT-0.txt"),
    ("CustomTkinter (MIT)", "customtkinter-MIT.txt"),
    ("darkdetect (BSD-3-Clause)", "darkdetect-BSD-3-Clause.txt"),
]  # type: List[Tuple[str, str]]

_INTRO = (
    "ELISA Data Adapter is free software licensed under the GNU AGPL-3.0. It "
    "comes with ABSOLUTELY NO WARRANTY. It bundles the third-party components "
    "listed below, each under its own license.\n\n"
    "Source code: https://github.com/Tok1cz/elisa-data-adapter\n\n"
    "Select a component to read its full license text."
)


def _read_license(filename: str) -> str:
    path = resource_path(LICENSES_DIR, filename)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError as error:
        get_logger("licenses").warning("Could not read %s: %s", path, error)
        return "License text not found: {}".format(os.path.basename(path))


class LicensesWindow(ctk.CTkToplevel):
    """Modal-ish top-level with a component selector and a license text box."""

    def __init__(self, master):
        super().__init__(master)
        self.title("Third-party licenses")
        self.geometry("720x560")
        self.minsize(560, 400)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        intro = ctk.CTkLabel(
            self,
            text=_INTRO,
            wraplength=680,
            justify="left",
            anchor="w",
        )
        intro.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))

        self._selector = ctk.CTkOptionMenu(
            self,
            values=[label for label, _ in LICENSES],
            command=self._show,
        )
        self._selector.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 8))

        self._text = ctk.CTkTextbox(self, wrap="word", font=("Consolas", 12))
        self._text.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 8))

        close = ctk.CTkButton(self, text="Close", width=100, command=self.destroy)
        close.grid(row=3, column=0, sticky="e", padx=16, pady=(0, 16))

        first_label = LICENSES[0][0]
        self._selector.set(first_label)
        self._show(first_label)

        # Bring the window to the front and keep focus on it.
        self.after(50, self.lift)
        self.after(60, self.focus)

    def _show(self, label: str) -> None:
        filename = dict(LICENSES).get(label)
        text = _read_license(filename) if filename else ""
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.insert("1.0", text)
        self._text.configure(state="disabled")


_open_window = None  # type: Optional[LicensesWindow]


def open_licenses_window(master) -> None:
    """Open the licenses window, reusing it if already open."""
    global _open_window
    if _open_window is not None and _open_window.winfo_exists():
        _open_window.lift()
        _open_window.focus()
        return
    _open_window = LicensesWindow(master)
