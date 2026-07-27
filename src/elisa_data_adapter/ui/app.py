"""The CustomTkinter window shown when a PDF is processed.

Replaces the old console output. Processing runs in a worker thread; progress and
the final outcomes are handed back to the Tk main thread through a queue and
drained by :meth:`App._poll_queue` (Tk widgets must only be touched from the main
thread). The results are rendered as a dark-styled ``ttk.Treeview`` table built
from :func:`elisa_data_adapter.ui.report_table.build_table`.
"""
import os
import queue
import threading
import traceback
from tkinter import ttk
from typing import List, Optional, Tuple

import customtkinter as ctk

from ..cli import DB_PATH, report_line
from ..errors import ElisaReaderError
from ..logs import configure_logging, get_logger, log_path
from ..repository import AccessRepository, RecordingRepository, ResultRepository
from ..service import ReportOutcome, read_document
from . import report_table
from .licenses import open_licenses_window
from .resources import resource_path

APP_TITLE = "ELISA Data Adapter"

# Dark palette for the ttk table (ttk widgets don't follow the CTk theme).
_TABLE_BG = "#2b2b2b"
_TABLE_FG = "#dce4ee"
_TABLE_HEADING_BG = "#1f6aa5"
_TABLE_HEADING_FG = "#ffffff"
_TABLE_SELECTED = "#144870"
_INSERTED_FG = "#2fa572"
_SKIPPED_FG = "#9aa0a6"
_FAILED_FG = "#e05561"

_WIDE_COLUMNS = ("Krankheit", "Kennzeichnung", "Details")
_MEDIUM_COLUMNS = ("BelegKomplett", "ErgebnissDatum", "Labornummer")
_LEFT_COLUMNS = (
    "Status",
    "BelegKomplett",
    "Krankheit",
    "Kennzeichnung",
    "Details",
)

_TAG_BY_STATUS = {
    report_table.STATUS_INSERTED: "inserted",
    report_table.STATUS_SKIPPED: "skipped",
    report_table.STATUS_FAILED: "failed",
}


class App(ctk.CTk):
    """Main window: shows progress, then either a results table or an error."""

    def __init__(self, pdf_path: Optional[str], dry_run: bool):
        super().__init__()
        self._pdf_path = pdf_path
        self._dry_run = dry_run
        self._queue = queue.Queue()  # type: queue.Queue
        self._finished = False
        self._determinate = False
        self._log = get_logger("run")

        self.title(APP_TITLE)
        self.geometry("940x600")
        self.minsize(720, 480)
        self._set_icon()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_header()
        self._content = ctk.CTkFrame(self, fg_color="transparent")
        self._content.grid(row=1, column=0, sticky="nsew", padx=20, pady=(0, 10))
        self._content.grid_columnconfigure(0, weight=1)
        self._content.grid_rowconfigure(0, weight=1)
        self._build_footer()

        if not pdf_path:
            self._show_error(
                "No PDF was provided",
                "The adapter was started without a PDF path. It is normally "
                "launched from the Access front end, which supplies the file.",
            )
            return

        self._show_progress()
        self._start()

    # -- construction -----------------------------------------------------

    def _set_icon(self) -> None:
        icon = resource_path("doc.ico")
        if os.path.exists(icon):
            try:
                self.iconbitmap(icon)
            except Exception:  # pragma: no cover - platform dependent
                pass

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 10))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text=APP_TITLE,
            font=ctk.CTkFont(size=20, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        subtitle = os.path.basename(self._pdf_path) if self._pdf_path else ""
        if self._dry_run:
            subtitle = "{}   ·   dry run (database not touched)".format(subtitle)
        ctk.CTkLabel(
            header,
            text=subtitle,
            anchor="w",
            text_color=("gray40", "gray70"),
        ).grid(row=1, column=0, sticky="w")

    def _build_footer(self) -> None:
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 16))
        footer.grid_columnconfigure(0, weight=1)

        ctk.CTkButton(
            footer,
            text="Licenses",
            width=110,
            fg_color="transparent",
            border_width=1,
            command=self._open_licenses,
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            footer, text="Close", width=110, command=self.destroy
        ).grid(row=0, column=1, sticky="e")

    def _clear_content(self) -> None:
        for child in self._content.winfo_children():
            child.destroy()

    # -- progress view ----------------------------------------------------

    def _show_progress(self) -> None:
        self._clear_content()
        frame = ctk.CTkFrame(self._content, fg_color="transparent")
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_rowconfigure(3, weight=1)

        self._status = ctk.CTkLabel(
            frame, text="Reading PDF…", font=ctk.CTkFont(size=15)
        )
        self._status.grid(row=1, column=0, pady=(0, 14))

        self._progress = ctk.CTkProgressBar(frame, width=440)
        self._progress.grid(row=2, column=0)
        self._progress.configure(mode="indeterminate")
        self._progress.start()

    def _on_progress(self, done: int, total: int) -> None:
        if not self._determinate:
            try:
                self._progress.stop()
            except Exception:
                pass
            self._progress.configure(mode="determinate")
            self._determinate = True
        self._progress.set(1.0 if total <= 0 else done / total)
        if total:
            self._status.configure(text="Processing… {} / {}".format(done, total))
        else:
            self._status.configure(text="No pages found")

    # -- results view -----------------------------------------------------

    def _show_results(self, outcomes: List[ReportOutcome]) -> None:
        table = report_table.build_table(outcomes)
        self._clear_content()

        container = ctk.CTkFrame(self._content, fg_color="transparent")
        container.grid(row=0, column=0, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(1, weight=1)

        headline = table.summary if outcomes else "Nothing to import"
        ctk.CTkLabel(
            container,
            text=headline,
            font=ctk.CTkFont(size=16, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w", pady=(0, 10))

        self._build_tree(container, table)

    def _build_tree(self, parent, table: "report_table.Table") -> None:
        headers, data_columns = self._table_columns(table)

        frame = ctk.CTkFrame(parent)
        frame.grid(row=1, column=0, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)

        self._style_tree()
        tree = ttk.Treeview(
            frame, columns=headers, show="headings", style="Elisa.Treeview"
        )
        for column in headers:
            tree.heading(column, text=column)
            tree.column(
                column,
                width=self._column_width(column),
                anchor="w" if column in _LEFT_COLUMNS else "center",
                stretch=False,
            )

        tree.tag_configure("inserted", foreground=_INSERTED_FG)
        tree.tag_configure("skipped", foreground=_SKIPPED_FG)
        tree.tag_configure("failed", foreground=_FAILED_FG)

        for row in table.rows:
            tree.insert(
                "",
                "end",
                values=self._row_values(row, data_columns),
                tags=(_TAG_BY_STATUS.get(row.status, ""),),
            )

        vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

    @staticmethod
    def _table_columns(
        table: "report_table.Table",
    ) -> Tuple[List[str], List[str]]:
        """Full header list and the data columns (everything but Status).

        Failed reports carry a message rather than column values; if the run has
        nothing but failures there are no data columns, so add a ``Details`` one
        to hold the messages.
        """
        headers = list(table.headers)
        data_columns = headers[1:]
        if any(row.failed for row in table.rows) and not data_columns:
            headers = headers + ["Details"]
            data_columns = ["Details"]
        return headers, data_columns

    @staticmethod
    def _row_values(row: "report_table.TableRow", data_columns: List[str]):
        values = [row.status]
        for index, column in enumerate(data_columns):
            if row.failed:
                values.append(row.error if index == 0 else "")
            else:
                values.append(row.values.get(column, ""))
        return values

    @staticmethod
    def _column_width(column: str) -> int:
        if column in _WIDE_COLUMNS:
            return 170
        if column in _MEDIUM_COLUMNS:
            return 110
        return 90

    def _style_tree(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Elisa.Treeview",
            background=_TABLE_BG,
            fieldbackground=_TABLE_BG,
            foreground=_TABLE_FG,
            rowheight=26,
            borderwidth=0,
            font=("Segoe UI", 11),
        )
        style.configure(
            "Elisa.Treeview.Heading",
            background=_TABLE_HEADING_BG,
            foreground=_TABLE_HEADING_FG,
            relief="flat",
            font=("Segoe UI", 11, "bold"),
        )
        style.map(
            "Elisa.Treeview.Heading", background=[("active", _TABLE_HEADING_BG)]
        )
        style.map(
            "Elisa.Treeview",
            background=[("selected", _TABLE_SELECTED)],
            foreground=[("selected", "#ffffff")],
        )

    # -- error view -------------------------------------------------------

    def _show_error(self, title: str, detail: str) -> None:
        self._clear_content()
        frame = ctk.CTkFrame(self._content, fg_color="transparent")
        frame.grid(row=0, column=0, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_rowconfigure(5, weight=1)

        ctk.CTkLabel(
            frame, text="⚠", font=ctk.CTkFont(size=48), text_color=_FAILED_FG
        ).grid(row=1, column=0)
        ctk.CTkLabel(
            frame, text=title, font=ctk.CTkFont(size=18, weight="bold")
        ).grid(row=2, column=0, pady=(6, 4))
        ctk.CTkLabel(
            frame,
            text=detail,
            wraplength=660,
            justify="center",
            text_color=("gray40", "gray70"),
        ).grid(row=3, column=0, pady=(0, 10))
        ctk.CTkLabel(
            frame,
            text="Details written to  {}".format(log_path()),
            font=ctk.CTkFont(size=11),
            text_color=("gray50", "gray60"),
        ).grid(row=4, column=0)

    # -- worker + queue ---------------------------------------------------

    def _start(self) -> None:
        threading.Thread(target=self._work, daemon=True).start()
        self.after(80, self._poll_queue)

    def _build_repository(self) -> ResultRepository:
        if self._dry_run:
            return RecordingRepository()
        return AccessRepository.connect(DB_PATH)

    def _work(self) -> None:
        try:
            repository = self._build_repository()
        except Exception as error:
            self._log.error("Database connection failed: %s", error)
            self._queue.put(
                (
                    "error",
                    "Could not connect to the database",
                    "{}\n\nDatabase: {}".format(error, DB_PATH),
                )
            )
            return

        self._log.info(
            "Processing %s%s",
            self._pdf_path,
            " (dry run)" if self._dry_run else "",
        )
        outcomes = []  # type: List[ReportOutcome]
        try:
            for outcome in read_document(
                self._pdf_path, repository, self._emit_progress
            ):
                outcomes.append(outcome)
                self._log.info(report_line(outcome))
            self._log.info("Done: %d report(s)", len(outcomes))
            self._queue.put(("done", outcomes))
        except ElisaReaderError as error:
            self._log.error("Failed to read PDF: %s", error)
            self._queue.put(("error", "Could not read the PDF", str(error)))
        except Exception as error:  # pragma: no cover - defensive
            self._log.error("Unexpected error:\n%s", traceback.format_exc())
            self._queue.put(("error", "Unexpected error", str(error)))
        finally:
            self._close_repository(repository)

    def _emit_progress(self, done: int, total: int) -> None:
        # Called from the worker thread; only enqueues.
        self._queue.put(("progress", done, total))

    @staticmethod
    def _close_repository(repository: ResultRepository) -> None:
        close = getattr(repository, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass

    def _poll_queue(self) -> None:
        try:
            while True:
                self._handle(self._queue.get_nowait())
        except queue.Empty:
            pass
        if not self._finished:
            self.after(80, self._poll_queue)

    def _handle(self, message) -> None:
        kind = message[0]
        if kind == "progress":
            self._on_progress(message[1], message[2])
        elif kind == "done":
            self._finished = True
            self._show_results(message[1])
        elif kind == "error":
            self._finished = True
            self._show_error(message[1], message[2])

    # -- misc -------------------------------------------------------------

    def _open_licenses(self) -> None:
        open_licenses_window(self)


def run_gui(pdf_path: Optional[str], dry_run: bool = False) -> int:
    """Show the window for ``pdf_path`` and run the Tk event loop."""
    configure_logging()
    log = get_logger()
    try:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        app = App(pdf_path, dry_run)
        app.mainloop()
        return 0
    except Exception:
        log.error("Fatal GUI error:\n%s", traceback.format_exc())
        return 1
