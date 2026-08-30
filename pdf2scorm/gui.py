from __future__ import annotations

import queue
import threading
import zipfile
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree

from .config import ConversionConfig
from .converter import Converter
from .errors import Pdf2ScormError
from .paths import sanitize_stem


STAGE_PROGRESS = {
    "Inspecting PDF": (0, 8),
    "Rendering pages": (8, 72),
    "Building viewer": (72, 82),
    "Creating SCORM manifest": (82, 88),
    "Validating package": (88, 94),
    "Packaging ZIP": (94, 100),
}


@dataclass(frozen=True)
class BulkItem:
    source_text: str
    resolved_path: Path | None
    status: str = "Pending"
    output_path: Path | None = None
    error: str = ""


class Pdf2ScormApp:
    def __init__(self, root: object) -> None:
        from tkinter import StringVar
        from tkinter import ttk

        self.root = root
        self.root.title("PDF to SCORM Builder")
        self.root.minsize(920, 620)

        self.messages: queue.Queue[tuple[str, object]] = queue.Queue()
        self.single_pdf = StringVar()
        self.single_status = StringVar(value="Select a PDF to convert.")
        self.bulk_excel = StringVar()
        self.bulk_directory = StringVar()
        self.bulk_status = StringVar(value="Select an Excel file and search directory.")
        self.bulk_items: list[BulkItem] = []
        self.busy = False

        self._configure_style()
        self._build_ui()
        self.root.after(100, self._poll_messages)

    def _configure_style(self) -> None:
        from tkinter import ttk

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TFrame", background="#f3f5f7")
        style.configure("Card.TFrame", background="#ffffff", relief="flat")
        style.configure("TLabel", background="#f3f5f7", foreground="#202327")
        style.configure("Card.TLabel", background="#ffffff", foreground="#202327")
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"), background="#f3f5f7")
        style.configure("Section.TLabel", font=("Segoe UI", 11, "bold"), background="#ffffff")
        style.configure("Muted.TLabel", foreground="#69727c", background="#ffffff")
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"))
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

    def _build_ui(self) -> None:
        from tkinter import BOTH
        from tkinter import ttk

        shell = ttk.Frame(self.root, padding=18)
        shell.pack(fill=BOTH, expand=True)

        ttk.Label(shell, text="PDF to SCORM Builder", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            shell,
            text="Convert PDFs into SCORM 1.2 flipbook packages.",
            foreground="#69727c",
        ).pack(anchor="w", pady=(2, 16))

        tabs = ttk.Notebook(shell)
        tabs.pack(fill=BOTH, expand=True)
        tabs.add(self._single_tab(tabs), text="Single PDF")
        tabs.add(self._bulk_tab(tabs), text="Bulk Convert")

    def _single_tab(self, parent: object) -> object:
        from tkinter import BOTH
        from tkinter import ttk

        tab = ttk.Frame(parent, padding=18)
        card = ttk.Frame(tab, style="Card.TFrame", padding=18)
        card.pack(fill=BOTH, expand=True)

        ttk.Label(card, text="Single PDF Conversion", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            card,
            text="The SCORM ZIP is saved beside the selected PDF.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(3, 16))

        ttk.Label(card, text="PDF file", style="Card.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Entry(card, textvariable=self.single_pdf).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 12))
        ttk.Button(card, text="Browse", command=self._browse_single_pdf).grid(row=3, column=2, sticky="ew", padx=(10, 0), pady=(6, 12))

        self.single_progress = ttk.Progressbar(card, mode="determinate", maximum=100)
        self.single_progress.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(10, 6))
        ttk.Label(card, textvariable=self.single_status, style="Muted.TLabel").grid(row=5, column=0, columnspan=3, sticky="w")

        self.single_start_button = ttk.Button(
            card,
            text="Start Convert",
            style="Primary.TButton",
            command=self._start_single_conversion,
        )
        self.single_start_button.grid(row=6, column=0, sticky="w", pady=(22, 0))

        card.columnconfigure(0, weight=1)
        card.columnconfigure(1, weight=1)
        return tab

    def _bulk_tab(self, parent: object) -> object:
        from tkinter import BOTH
        from tkinter import ttk

        tab = ttk.Frame(parent, padding=18)
        card = ttk.Frame(tab, style="Card.TFrame", padding=18)
        card.pack(fill=BOTH, expand=True)

        ttk.Label(card, text="Bulk Conversion", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(
            card,
            text="Excel rows can contain a full PDF path or a filename. Filenames are searched inside the selected directory.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(3, 16))

        ttk.Label(card, text="Excel file", style="Card.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Entry(card, textvariable=self.bulk_excel).grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 10))
        ttk.Button(card, text="Browse", command=self._browse_bulk_excel).grid(row=3, column=3, sticky="ew", padx=(10, 0), pady=(6, 10))

        ttk.Label(card, text="Search directory", style="Card.TLabel").grid(row=4, column=0, sticky="w")
        ttk.Entry(card, textvariable=self.bulk_directory).grid(row=5, column=0, columnspan=3, sticky="ew", pady=(6, 12))
        ttk.Button(card, text="Browse", command=self._browse_bulk_directory).grid(row=5, column=3, sticky="ew", padx=(10, 0), pady=(6, 12))

        actions = ttk.Frame(card, style="Card.TFrame")
        actions.grid(row=6, column=0, columnspan=4, sticky="ew", pady=(2, 12))
        self.bulk_load_button = ttk.Button(actions, text="Load List", command=self._load_bulk_items)
        self.bulk_load_button.pack(side="left")
        self.bulk_start_button = ttk.Button(actions, text="Start Bulk Convert", style="Primary.TButton", command=self._start_bulk_conversion)
        self.bulk_start_button.pack(side="left", padx=(10, 0))
        self.bulk_template_button = ttk.Button(actions, text="Download Template", command=self._download_bulk_template)
        self.bulk_template_button.pack(side="left", padx=(10, 0))

        self.bulk_progress = ttk.Progressbar(card, mode="determinate", maximum=100)
        self.bulk_progress.grid(row=7, column=0, columnspan=4, sticky="ew", pady=(0, 6))
        ttk.Label(card, textvariable=self.bulk_status, style="Muted.TLabel").grid(row=8, column=0, columnspan=4, sticky="w")

        table_frame = ttk.Frame(card, style="Card.TFrame")
        table_frame.grid(row=9, column=0, columnspan=4, sticky="nsew", pady=(12, 0))
        columns = ("source", "resolved", "status", "output", "error")
        self.bulk_table = ttk.Treeview(table_frame, columns=columns, show="headings")
        headings = {
            "source": "Excel value",
            "resolved": "Resolved PDF",
            "status": "Status",
            "output": "Output ZIP",
            "error": "Error",
        }
        widths = {"source": 190, "resolved": 260, "status": 110, "output": 240, "error": 240}
        for col in columns:
            self.bulk_table.heading(col, text=headings[col])
            self.bulk_table.column(col, width=widths[col], minwidth=80)
        yscroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.bulk_table.yview)
        self.bulk_table.configure(yscrollcommand=yscroll.set)
        self.bulk_table.pack(side="left", fill=BOTH, expand=True)
        yscroll.pack(side="right", fill="y")

        card.columnconfigure(0, weight=1)
        card.columnconfigure(1, weight=1)
        card.columnconfigure(2, weight=1)
        card.rowconfigure(9, weight=1)
        return tab

    def _browse_single_pdf(self) -> None:
        from tkinter import filedialog

        path = filedialog.askopenfilename(title="Select PDF", filetypes=[("PDF files", "*.pdf")])
        if path:
            self.single_pdf.set(path)
            self.single_status.set("Ready to convert.")

    def _browse_bulk_excel(self) -> None:
        from tkinter import filedialog

        path = filedialog.askopenfilename(title="Select Excel file", filetypes=[("Excel files", "*.xlsx")])
        if path:
            self.bulk_excel.set(path)

    def _browse_bulk_directory(self) -> None:
        from tkinter import filedialog

        path = filedialog.askdirectory(title="Select search directory")
        if path:
            self.bulk_directory.set(path)

    def _download_bulk_template(self) -> None:
        from tkinter import filedialog, messagebox

        path = filedialog.asksaveasfilename(
            title="Save bulk Excel template",
            defaultextension=".xlsx",
            initialfile="pdf2scorm_bulk_template.xlsx",
            filetypes=[("Excel files", "*.xlsx")],
        )
        if not path:
            return
        output = Path(path)
        if output.suffix.lower() != ".xlsx":
            output = output.with_suffix(".xlsx")
        try:
            write_bulk_template(output)
        except Exception as exc:
            messagebox.showerror("Template Error", str(exc))
            return
        messagebox.showinfo("Template Saved", f"Excel template saved:\n{output}")

    def _start_single_conversion(self) -> None:
        from tkinter import messagebox

        if self.busy:
            return
        source = Path(self.single_pdf.get().strip())
        if not source.exists() or source.suffix.lower() != ".pdf":
            messagebox.showerror("Invalid PDF", "Select a valid PDF file.")
            return
        self._set_busy(True)
        self.single_progress["value"] = 0
        self.single_status.set("Starting conversion...")
        thread = threading.Thread(target=self._single_worker, args=(source,), daemon=True)
        thread.start()

    def _single_worker(self, source: Path) -> None:
        try:
            result = Converter(ConversionConfig()).convert(source, progress_callback=self._single_progress_callback)
            self.messages.put(("single_done", result.output_path))
        except (Pdf2ScormError, OSError, ValueError) as exc:
            self.messages.put(("single_error", str(exc)))
        except Exception as exc:
            self.messages.put(("single_error", f"Unexpected error: {exc}"))

    def _single_progress_callback(self, message: str, current: int, total: int) -> None:
        self.messages.put(("single_progress", (message, stage_percent(message, current, total))))

    def _load_bulk_items(self) -> None:
        from tkinter import messagebox

        if self.busy:
            return
        excel = Path(self.bulk_excel.get().strip())
        root = Path(self.bulk_directory.get().strip())
        if not excel.exists() or excel.suffix.lower() != ".xlsx":
            messagebox.showerror("Invalid Excel", "Select a valid .xlsx file.")
            return
        if not root.exists() or not root.is_dir():
            messagebox.showerror("Invalid Directory", "Select a valid search directory.")
            return
        self.bulk_items = []
        self._refresh_bulk_table()
        self._set_busy(True)
        self.bulk_progress.configure(mode="indeterminate")
        self.bulk_progress.start(12)
        self.bulk_status.set("Loading Excel rows and searching PDF files...")
        thread = threading.Thread(target=self._bulk_load_worker, args=(excel, root), daemon=True)
        thread.start()

    def _bulk_load_worker(self, excel: Path, root: Path) -> None:
        try:
            values = read_excel_pdf_values(excel)
            if not values:
                raise ValueError("No PDF filenames or paths were found in the Excel file.")
            self.messages.put(("bulk_load_status", f"Searching {root} for PDF files..."))
            index = build_pdf_index(root)
            items = [resolve_bulk_item(value, root, index) for value in values]
            found = sum(1 for item in items if item.resolved_path)
            self.messages.put(("bulk_load_done", (items, found)))
        except Exception as exc:
            self.messages.put(("bulk_load_error", str(exc)))

    def _start_bulk_conversion(self) -> None:
        if self.busy:
            return
        if not self.bulk_items:
            self._load_bulk_items()
            return
        self._set_busy(True)
        self.bulk_progress.configure(mode="determinate")
        self.bulk_progress["value"] = 0
        thread = threading.Thread(target=self._bulk_worker, daemon=True)
        thread.start()

    def _bulk_worker(self) -> None:
        total = len(self.bulk_items)
        converted = 0
        failed = 0
        items = list(self.bulk_items)
        for index, item in enumerate(items):
            if not item.resolved_path:
                failed += 1
                item = BulkItem(item.source_text, None, "Failed", error=item.error or "PDF not found.")
                items[index] = item
                self.messages.put(("bulk_row", (index, item)))
                self.messages.put(("bulk_overall", (index + 1, total, converted, failed, "PDF not found.")))
                continue
            self.messages.put(("bulk_row", (index, BulkItem(item.source_text, item.resolved_path, "Converting"))))
            try:
                result = Converter(ConversionConfig()).convert(
                    item.resolved_path,
                    progress_callback=lambda message, current, stage_total, row=index, count=total: self._bulk_progress_callback(
                        row, count, message, current, stage_total
                    ),
                )
                converted += 1
                item = BulkItem(item.source_text, item.resolved_path, "Done", result.output_path)
                items[index] = item
                self.messages.put(("bulk_row", (index, item)))
            except Exception as exc:
                failed += 1
                item = BulkItem(item.source_text, item.resolved_path, "Failed", error=str(exc))
                items[index] = item
                self.messages.put(("bulk_row", (index, item)))
            self.messages.put(("bulk_overall", (index + 1, total, converted, failed, "")))
        self.messages.put(("bulk_done", (items, converted, failed)))

    def _bulk_progress_callback(self, row_index: int, total_rows: int, message: str, current: int, total: int) -> None:
        current_file_fraction = stage_percent(message, current, total) / 100
        overall = ((row_index + current_file_fraction) / max(1, total_rows)) * 100
        self.messages.put(("bulk_progress", (overall, f"File {row_index + 1}/{total_rows}: {message}")))

    def _poll_messages(self) -> None:
        from tkinter import END, messagebox

        try:
            while True:
                kind, payload = self.messages.get_nowait()
                if kind == "single_progress":
                    message, percent = payload  # type: ignore[misc]
                    self.single_progress["value"] = percent
                    self.single_status.set(f"{message}... {int(percent)}%")
                elif kind == "single_done":
                    self.single_progress["value"] = 100
                    self.single_status.set(f"Done: {payload}")
                    self._set_busy(False)
                    messagebox.showinfo("Conversion Complete", f"SCORM package created:\n{payload}")
                elif kind == "single_error":
                    self.single_status.set(f"Failed: {payload}")
                    self._set_busy(False)
                    messagebox.showerror("Conversion Failed", str(payload))
                elif kind == "bulk_progress":
                    self.bulk_progress.configure(mode="determinate")
                    percent, text = payload  # type: ignore[misc]
                    self.bulk_progress["value"] = percent
                    self.bulk_status.set(text)
                elif kind == "bulk_row":
                    row_index, item = payload  # type: ignore[misc]
                    self.bulk_items[row_index] = item
                    self._update_bulk_row(row_index, item)
                elif kind == "bulk_overall":
                    done, total, converted, failed, note = payload  # type: ignore[misc]
                    self.bulk_progress["value"] = done / max(1, total) * 100
                    suffix = f" {note}" if note else ""
                    self.bulk_status.set(f"{done}/{total} processed. Done: {converted}. Failed: {failed}.{suffix}")
                elif kind == "bulk_done":
                    items, converted, failed = payload  # type: ignore[misc]
                    self.bulk_items = items
                    self.bulk_progress["value"] = 100
                    self.bulk_status.set(f"Bulk complete. Done: {converted}. Failed: {failed}.")
                    self._set_busy(False)
                    messagebox.showinfo("Bulk Complete", f"Done: {converted}\nFailed: {failed}")
                elif kind == "bulk_load_status":
                    self.bulk_status.set(str(payload))
                elif kind == "bulk_load_done":
                    items, found = payload  # type: ignore[misc]
                    self.bulk_progress.stop()
                    self.bulk_progress.configure(mode="determinate")
                    self.bulk_progress["value"] = 0
                    self.bulk_items = items
                    self._refresh_bulk_table()
                    self.bulk_status.set(f"Loaded {len(items)} rows. Resolved {found} PDF files.")
                    self._set_busy(False)
                elif kind == "bulk_load_error":
                    self.bulk_progress.stop()
                    self.bulk_progress.configure(mode="determinate")
                    self.bulk_progress["value"] = 0
                    self.bulk_status.set(f"Load failed: {payload}")
                    self._set_busy(False)
                    messagebox.showerror("Excel Error", str(payload))
        except queue.Empty:
            pass
        self.root.after(100, self._poll_messages)

    def _refresh_bulk_table(self) -> None:
        from tkinter import END

        self.bulk_table.delete(*self.bulk_table.get_children())
        for index, item in enumerate(self.bulk_items):
            self.bulk_table.insert("", END, iid=str(index), values=bulk_row_values(item))

    def _update_bulk_row(self, index: int, item: BulkItem) -> None:
        iid = str(index)
        if self.bulk_table.exists(iid):
            self.bulk_table.item(iid, values=bulk_row_values(item))
        else:
            self.bulk_table.insert("", END, iid=iid, values=bulk_row_values(item))

    def _set_busy(self, busy: bool) -> None:
        from tkinter import DISABLED, NORMAL

        self.busy = busy
        state = DISABLED if busy else NORMAL
        for button in (self.single_start_button, self.bulk_load_button, self.bulk_start_button, self.bulk_template_button):
            button.configure(state=state)


def stage_percent(message: str, current: int, total: int) -> float:
    start, end = STAGE_PROGRESS.get(message, (0, 100))
    if total <= 0:
        return float(start)
    return start + (end - start) * max(0, min(1, current / total))


def bulk_row_values(item: BulkItem) -> tuple[str, str, str, str, str]:
    display, _ = bulk_row_display_and_tooltips(item)
    return display


def bulk_row_display_and_tooltips(item: BulkItem) -> tuple[tuple[str, str, str, str, str], tuple[str, str, str, str, str]]:
    source_tooltip = item.source_text
    resolved_tooltip = str(item.resolved_path) if item.resolved_path else item.source_text if is_url(item.source_text) else ""
    output_tooltip = str(item.output_path) if item.output_path else suggested_output_name(item.source_text) if is_url(item.source_text) else ""
    display = (
        compact_cell_text(item.source_text),
        compact_cell_text(str(item.resolved_path)) if item.resolved_path else compact_cell_text(item.source_text) if is_url(item.source_text) else "",
        item.status,
        compact_cell_text(str(item.output_path)) if item.output_path else output_tooltip,
        item.error,
    )
    tooltips = (
        source_tooltip,
        resolved_tooltip,
        item.status,
        output_tooltip,
        item.error,
    )
    return display, tooltips


def compact_cell_text(value: str) -> str:
    text = value.strip()
    if not text:
        return ""
    if is_url(text):
        parsed = urlparse(text)
        name = Path(parsed.path).name
        return name or parsed.netloc or text
    path = Path(text)
    if path.name and (path.suffix or "\\" in text or "/" in text):
        return path.name
    return text


def suggested_output_name(source_text: str) -> str:
    parsed = urlparse(source_text.strip())
    name = Path(parsed.path).name if parsed.path else ""
    return f"{sanitize_stem(name or parsed.netloc)}_scorm12_flipbook.zip"


def bulk_row_full_values(item: BulkItem) -> tuple[str, str, str, str, str]:
    return (
        item.source_text,
        str(item.resolved_path) if item.resolved_path else "",
        item.status,
        str(item.output_path) if item.output_path else "",
        item.error,
    )


def resolve_bulk_item(value: str, root: Path, index: dict[str, list[Path]]) -> BulkItem:
    text = value.strip()
    if not text:
        return BulkItem(value, None, "Failed", error="Empty Excel row.")
    if is_url(text):
        return BulkItem(value, None, "Failed", error="URL download is not available in this desktop build.")

    candidate = Path(text).expanduser()
    if candidate.exists() and candidate.is_file() and candidate.suffix.lower() == ".pdf":
        return BulkItem(value, candidate.resolve())

    matches = index.get(Path(text).name.lower(), [])
    if len(matches) == 1:
        return BulkItem(value, matches[0])
    if len(matches) > 1:
        return BulkItem(value, None, "Failed", error=f"Multiple matches found for {text}. Use a full path.")
    return BulkItem(value, None, "Failed", error=f"No PDF found for {text} under {root}.")


def build_pdf_index(root: Path) -> dict[str, list[Path]]:
    index: dict[str, list[Path]] = {}
    for path in root.rglob("*.pdf"):
        if path.is_file():
            index.setdefault(path.name.lower(), []).append(path.resolve())
    return index


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme.lower() in {"http", "https"} and bool(parsed.netloc)


def read_excel_pdf_values(path: Path) -> list[str]:
    rows = read_xlsx_rows(path)
    if not rows:
        return []
    headers = [cell.strip().lower() for cell in rows[0]]
    preferred = ["file", "filename", "file name", "path", "pdf", "pdf file", "url"]
    matched_header = next((name for name in preferred if name in headers), "")
    column = headers.index(matched_header) if matched_header else 0
    data_rows = rows[1:] if matched_header else rows
    values: list[str] = []
    for row in data_rows:
        if column < len(row) and row[column].strip():
            values.append(row[column].strip())
    return values


def write_bulk_template(path: Path) -> None:
    rows = [
        ["filename"],
        ["chapter-01.pdf"],
        ["D:\\Course PDFs\\chapter-02.pdf"],
        ["https://example.com/sample.pdf"],
    ]
    write_xlsx_rows(path, rows)


def write_xlsx_rows(path: Path, rows: list[list[str]]) -> None:
    shared: list[str] = []
    index: dict[str, int] = {}

    def shared_index(value: str) -> int:
        if value not in index:
            index[value] = len(shared)
            shared.append(value)
        return index[value]

    row_xml = []
    for row_number, row in enumerate(rows, start=1):
        cells = []
        for column_number, value in enumerate(row, start=1):
            ref = f"{column_letters(column_number)}{row_number}"
            cells.append(f'<c r="{ref}" t="s"><v>{shared_index(value)}</v></c>')
        row_xml.append(f'<row r="{row_number}">{"".join(cells)}</row>')

    shared_xml = "".join(f"<si><t>{escape(value)}</t></si>" for value in shared)
    sheet_xml = "".join(row_xml)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        archive.writestr("_rels/.rels", ROOT_RELS_XML)
        archive.writestr("xl/workbook.xml", WORKBOOK_XML)
        archive.writestr("xl/_rels/workbook.xml.rels", WORKBOOK_RELS_XML)
        archive.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(shared)}" uniqueCount="{len(shared)}">{shared_xml}</sst>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{sheet_xml}</sheetData></worksheet>',
        )


def column_letters(column_number_value: int) -> str:
    letters = ""
    while column_number_value:
        column_number_value, remainder = divmod(column_number_value - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters or "A"


def read_xlsx_rows(path: Path) -> list[list[str]]:
    namespace = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as workbook:
        shared_strings = read_shared_strings(workbook, namespace)
        sheet_name = first_sheet_name(workbook)
        root = ElementTree.fromstring(workbook.read(sheet_name))
    rows: list[list[str]] = []
    for row_el in root.findall(".//a:sheetData/a:row", namespace):
        cells: list[str] = []
        for cell_el in row_el.findall("a:c", namespace):
            ref = cell_el.attrib.get("r", "")
            column_index = column_number(ref) - 1 if ref else len(cells)
            while len(cells) < column_index:
                cells.append("")
            cells.append(cell_value(cell_el, shared_strings, namespace))
        rows.append(cells)
    return rows


def read_shared_strings(workbook: zipfile.ZipFile, namespace: dict[str, str]) -> list[str]:
    try:
        root = ElementTree.fromstring(workbook.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    strings: list[str] = []
    for item in root.findall("a:si", namespace):
        parts = [node.text or "" for node in item.findall(".//a:t", namespace)]
        strings.append("".join(parts))
    return strings


def first_sheet_name(workbook: zipfile.ZipFile) -> str:
    for name in workbook.namelist():
        if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
            return name
    raise ValueError("Excel file does not contain a worksheet.")


def cell_value(cell_el: ElementTree.Element, shared_strings: list[str], namespace: dict[str, str]) -> str:
    value_el = cell_el.find("a:v", namespace)
    if value_el is None or value_el.text is None:
        inline = cell_el.find("a:is/a:t", namespace)
        return inline.text if inline is not None and inline.text else ""
    value = value_el.text
    if cell_el.attrib.get("t") == "s":
        try:
            return shared_strings[int(value)]
        except (ValueError, IndexError):
            return ""
    return value


def column_number(cell_ref: str) -> int:
    letters = "".join(ch for ch in cell_ref if ch.isalpha()).upper()
    number = 0
    for char in letters:
        number = number * 26 + ord(char) - ord("A") + 1
    return number or 1


CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
</Types>"""

ROOT_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

WORKBOOK_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="Bulk PDFs" sheetId="1" r:id="rId1"/>
  </sheets>
</workbook>"""

WORKBOOK_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
</Relationships>"""


def main() -> None:
    try:
        from .qt_gui import main as qt_main
    except ImportError:
        qt_main = None

    if qt_main:
        qt_main()
        return

    try:
        from tkinter import Tk
    except ImportError as exc:
        raise SystemExit(
            "No supported GUI toolkit is available. Install PySide6 or use a Python build that includes tkinter."
        ) from exc

    root = Tk()
    Pdf2ScormApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
