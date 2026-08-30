from __future__ import annotations

import queue
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .config import ConversionConfig
from .converter import Converter
from .errors import Pdf2ScormError
from .gui import (
    BulkItem,
    build_pdf_index,
    bulk_row_display_and_tooltips,
    read_excel_pdf_values,
    resolve_bulk_item,
    stage_percent,
    write_bulk_template,
)


class Pdf2ScormQtApp(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.messages: queue.Queue[tuple[str, object]] = queue.Queue()
        self.bulk_items: list[BulkItem] = []
        self.busy = False

        self.setWindowTitle("PDF to SCORM Builder")
        self.setMinimumSize(980, 650)
        self._build_ui()
        self._apply_style()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll_messages)
        self.timer.start(100)

    def _build_ui(self) -> None:
        root = QWidget()
        shell = QVBoxLayout(root)
        shell.setContentsMargins(18, 18, 18, 18)
        shell.setSpacing(12)

        title = QLabel("PDF to SCORM Builder")
        title.setObjectName("title")
        subtitle = QLabel("Convert PDFs into SCORM 1.2 flipbook packages.")
        subtitle.setObjectName("subtitle")
        shell.addWidget(title)
        shell.addWidget(subtitle)

        tabs = QTabWidget()
        tabs.addTab(self._single_tab(), "Single PDF")
        tabs.addTab(self._bulk_tab(), "Bulk Convert")
        shell.addWidget(tabs, 1)
        self.setCentralWidget(root)

    def _single_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 14, 0, 0)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QGridLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setHorizontalSpacing(10)
        card_layout.setVerticalSpacing(8)

        heading = QLabel("Single PDF Conversion")
        heading.setObjectName("sectionTitle")
        hint = QLabel("The SCORM ZIP is saved beside the selected PDF.")
        hint.setObjectName("hint")
        self.single_path = QLineEdit()
        self.single_path.setPlaceholderText("Select a PDF file")
        browse = QPushButton("Browse")
        browse.clicked.connect(self._browse_single_pdf)
        self.single_start = QPushButton("Start Convert")
        self.single_start.setObjectName("primaryButton")
        self.single_start.clicked.connect(self._start_single_conversion)
        self.single_progress = QProgressBar()
        self.single_progress.setRange(0, 100)
        self.single_status = QLabel("Select a PDF to convert.")
        self.single_status.setObjectName("hint")

        card_layout.addWidget(heading, 0, 0, 1, 3)
        card_layout.addWidget(hint, 1, 0, 1, 3)
        card_layout.addWidget(QLabel("PDF file"), 2, 0, 1, 3)
        card_layout.addWidget(self.single_path, 3, 0, 1, 2)
        card_layout.addWidget(browse, 3, 2)
        card_layout.addWidget(self.single_progress, 4, 0, 1, 3)
        card_layout.addWidget(self.single_status, 5, 0, 1, 3)
        card_layout.addWidget(self.single_start, 6, 0, alignment=Qt.AlignmentFlag.AlignLeft)
        card_layout.setColumnStretch(0, 1)
        card_layout.setColumnStretch(1, 1)

        layout.addWidget(card)
        layout.addStretch(1)
        return tab

    def _bulk_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 14, 0, 0)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QGridLayout(card)
        card_layout.setContentsMargins(18, 18, 18, 18)
        card_layout.setHorizontalSpacing(10)
        card_layout.setVerticalSpacing(8)

        heading = QLabel("Bulk Conversion")
        heading.setObjectName("sectionTitle")
        hint = QLabel("Use an .xlsx file with a file, filename, path, pdf, or url column. Headerless first-column lists also work.")
        hint.setObjectName("hint")
        self.excel_path = QLineEdit()
        self.excel_path.setPlaceholderText("Select Excel file")
        excel_browse = QPushButton("Browse")
        excel_browse.clicked.connect(self._browse_bulk_excel)
        self.search_dir = QLineEdit()
        self.search_dir.setPlaceholderText("Select directory to search for filename-only rows")
        dir_browse = QPushButton("Browse")
        dir_browse.clicked.connect(self._browse_bulk_directory)

        actions = QWidget()
        action_layout = QHBoxLayout(actions)
        action_layout.setContentsMargins(0, 0, 0, 0)
        self.bulk_load = QPushButton("Load List")
        self.bulk_load.clicked.connect(self._load_bulk_items)
        self.bulk_start = QPushButton("Start Bulk Convert")
        self.bulk_start.setObjectName("primaryButton")
        self.bulk_start.clicked.connect(self._start_bulk_conversion)
        self.bulk_template = QPushButton("Download Template")
        self.bulk_template.clicked.connect(self._download_bulk_template)
        action_layout.addWidget(self.bulk_load)
        action_layout.addWidget(self.bulk_start)
        action_layout.addWidget(self.bulk_template)
        action_layout.addStretch(1)

        self.bulk_progress = QProgressBar()
        self.bulk_progress.setRange(0, 100)
        self.bulk_status = QLabel("Select an Excel file and search directory.")
        self.bulk_status.setObjectName("hint")
        self.bulk_table = QTableWidget(0, 5)
        self.bulk_table.setHorizontalHeaderLabels(["Excel value", "Resolved PDF", "Status", "Output ZIP", "Error"])
        self.bulk_table.verticalHeader().setVisible(False)
        self.bulk_table.setAlternatingRowColors(True)
        self.bulk_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.bulk_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.bulk_table.horizontalHeader().setStretchLastSection(True)
        for column, width in enumerate([190, 285, 110, 260, 260]):
            self.bulk_table.setColumnWidth(column, width)

        card_layout.addWidget(heading, 0, 0, 1, 4)
        card_layout.addWidget(hint, 1, 0, 1, 4)
        card_layout.addWidget(QLabel("Excel file"), 2, 0, 1, 4)
        card_layout.addWidget(self.excel_path, 3, 0, 1, 3)
        card_layout.addWidget(excel_browse, 3, 3)
        card_layout.addWidget(QLabel("Search directory"), 4, 0, 1, 4)
        card_layout.addWidget(self.search_dir, 5, 0, 1, 3)
        card_layout.addWidget(dir_browse, 5, 3)
        card_layout.addWidget(actions, 6, 0, 1, 4)
        card_layout.addWidget(self.bulk_progress, 7, 0, 1, 4)
        card_layout.addWidget(self.bulk_status, 8, 0, 1, 4)
        card_layout.addWidget(self.bulk_table, 9, 0, 1, 4)
        card_layout.setColumnStretch(0, 1)
        card_layout.setColumnStretch(1, 1)
        card_layout.setColumnStretch(2, 1)
        card_layout.setRowStretch(9, 1)

        layout.addWidget(card, 1)
        return tab

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #f3f5f7;
                color: #202327;
                font-family: Segoe UI, Arial, sans-serif;
                font-size: 10pt;
            }
            QLabel#title {
                font-size: 21px;
                font-weight: 700;
            }
            QLabel#subtitle, QLabel#hint {
                color: #69727c;
            }
            QLabel#sectionTitle {
                font-size: 13px;
                font-weight: 700;
                background: #ffffff;
            }
            QFrame#card {
                background: #ffffff;
                border: 1px solid #dfe5ea;
                border-radius: 8px;
            }
            QLineEdit {
                min-height: 34px;
                border: 1px solid #cfd6dd;
                border-radius: 5px;
                padding: 0 10px;
                background: #ffffff;
            }
            QPushButton {
                min-height: 34px;
                min-width: 92px;
                border: 1px solid #cfd6dd;
                border-radius: 5px;
                background: #f9fafb;
                padding: 0 12px;
            }
            QPushButton:hover {
                background: #eef2f5;
            }
            QPushButton#primaryButton {
                background: #2f3438;
                border-color: #2f3438;
                color: #ffffff;
                font-weight: 700;
            }
            QPushButton#primaryButton:hover {
                background: #202327;
            }
            QPushButton:disabled {
                color: #9aa3ab;
                background: #eef1f3;
            }
            QProgressBar {
                min-height: 12px;
                border: 1px solid #d4dae0;
                border-radius: 6px;
                text-align: center;
                background: #eef1f3;
            }
            QProgressBar::chunk {
                border-radius: 5px;
                background: #2f3438;
            }
            QTabWidget::pane {
                border: 0;
            }
            QTabBar::tab {
                background: #e8edf1;
                border: 1px solid #d5dce2;
                border-radius: 5px;
                padding: 8px 18px;
                margin-right: 6px;
            }
            QTabBar::tab:selected {
                background: #ffffff;
                font-weight: 700;
            }
            QTableWidget {
                background: #ffffff;
                alternate-background-color: #f7f9fa;
                border: 1px solid #dfe5ea;
                gridline-color: #e6eaee;
            }
            QHeaderView::section {
                background: #eef2f5;
                border: 0;
                border-right: 1px solid #d7dde3;
                padding: 7px;
                font-weight: 700;
            }
            """
        )

    def _browse_single_pdf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF files (*.pdf)")
        if path:
            self.single_path.setText(path)
            self.single_status.setText("Ready to convert.")

    def _browse_bulk_excel(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Excel file", "", "Excel files (*.xlsx)")
        if path:
            self.excel_path.setText(path)

    def _browse_bulk_directory(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select search directory")
        if path:
            self.search_dir.setText(path)

    def _download_bulk_template(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save bulk Excel template",
            "pdf2scorm_bulk_template.xlsx",
            "Excel files (*.xlsx)",
        )
        if not path:
            return
        output = Path(path)
        if output.suffix.lower() != ".xlsx":
            output = output.with_suffix(".xlsx")
        try:
            write_bulk_template(output)
        except Exception as exc:
            QMessageBox.critical(self, "Template Error", str(exc))
            return
        QMessageBox.information(self, "Template Saved", f"Excel template saved:\n{output}")

    def _start_single_conversion(self) -> None:
        if self.busy:
            return
        source = Path(self.single_path.text().strip())
        if not source.exists() or source.suffix.lower() != ".pdf":
            QMessageBox.critical(self, "Invalid PDF", "Select a valid PDF file.")
            return
        self._set_busy(True)
        self.single_progress.setValue(0)
        self.single_status.setText("Starting conversion...")
        threading.Thread(target=self._single_worker, args=(source,), daemon=True).start()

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
        if self.busy:
            return
        excel = Path(self.excel_path.text().strip())
        root = Path(self.search_dir.text().strip())
        if not excel.exists() or excel.suffix.lower() != ".xlsx":
            QMessageBox.critical(self, "Invalid Excel", "Select a valid .xlsx file.")
            return
        if not root.exists() or not root.is_dir():
            QMessageBox.critical(self, "Invalid Directory", "Select a valid search directory.")
            return
        self.bulk_items = []
        self._refresh_bulk_table()
        self._set_busy(True)
        self.bulk_progress.setRange(0, 0)
        self.bulk_status.setText("Loading Excel rows and searching PDF files...")
        threading.Thread(target=self._bulk_load_worker, args=(excel, root), daemon=True).start()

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
        self.bulk_progress.setRange(0, 100)
        self.bulk_progress.setValue(0)
        threading.Thread(target=self._bulk_worker, daemon=True).start()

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
        try:
            while True:
                kind, payload = self.messages.get_nowait()
                if kind == "single_progress":
                    message, percent = payload  # type: ignore[misc]
                    self.single_progress.setValue(int(percent))
                    self.single_status.setText(f"{message}... {int(percent)}%")
                elif kind == "single_done":
                    self.single_progress.setValue(100)
                    self.single_status.setText(f"Done: {payload}")
                    self._set_busy(False)
                    QMessageBox.information(self, "Conversion Complete", f"SCORM package created:\n{payload}")
                elif kind == "single_error":
                    self.single_status.setText(f"Failed: {payload}")
                    self._set_busy(False)
                    QMessageBox.critical(self, "Conversion Failed", str(payload))
                elif kind == "bulk_progress":
                    self.bulk_progress.setRange(0, 100)
                    percent, text = payload  # type: ignore[misc]
                    self.bulk_progress.setValue(int(percent))
                    self.bulk_status.setText(text)
                elif kind == "bulk_row":
                    row_index, item = payload  # type: ignore[misc]
                    self.bulk_items[row_index] = item
                    self._update_bulk_row(row_index, item)
                elif kind == "bulk_overall":
                    done, total, converted, failed, note = payload  # type: ignore[misc]
                    self.bulk_progress.setValue(int(done / max(1, total) * 100))
                    suffix = f" {note}" if note else ""
                    self.bulk_status.setText(f"{done}/{total} processed. Done: {converted}. Failed: {failed}.{suffix}")
                elif kind == "bulk_done":
                    items, converted, failed = payload  # type: ignore[misc]
                    self.bulk_items = items
                    self.bulk_progress.setRange(0, 100)
                    self.bulk_progress.setValue(100)
                    self.bulk_status.setText(f"Bulk complete. Done: {converted}. Failed: {failed}.")
                    self._set_busy(False)
                    QMessageBox.information(self, "Bulk Complete", f"Done: {converted}\nFailed: {failed}")
                elif kind == "bulk_load_status":
                    self.bulk_status.setText(str(payload))
                elif kind == "bulk_load_done":
                    items, found = payload  # type: ignore[misc]
                    self.bulk_progress.setRange(0, 100)
                    self.bulk_progress.setValue(0)
                    self.bulk_items = items
                    self._refresh_bulk_table()
                    self.bulk_status.setText(f"Loaded {len(items)} rows. Resolved {found} PDF files.")
                    self._set_busy(False)
                elif kind == "bulk_load_error":
                    self.bulk_progress.setRange(0, 100)
                    self.bulk_progress.setValue(0)
                    self.bulk_status.setText(f"Load failed: {payload}")
                    self._set_busy(False)
                    QMessageBox.critical(self, "Excel Error", str(payload))
        except queue.Empty:
            pass

    def _refresh_bulk_table(self) -> None:
        self.bulk_table.setRowCount(len(self.bulk_items))
        for row, item in enumerate(self.bulk_items):
            self._update_bulk_row(row, item)

    def _update_bulk_row(self, row: int, item: BulkItem) -> None:
        if row >= self.bulk_table.rowCount():
            self.bulk_table.setRowCount(row + 1)
        values, tooltips = bulk_row_display_and_tooltips(item)
        for column, value in enumerate(values):
            cell = QTableWidgetItem(value)
            if tooltips[column]:
                cell.setToolTip(tooltips[column])
            cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.bulk_table.setItem(row, column, cell)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        for button in (self.single_start, self.bulk_load, self.bulk_start, self.bulk_template):
            button.setEnabled(not busy)


def main() -> None:
    app = QApplication.instance() or QApplication(sys.argv)
    window = Pdf2ScormQtApp()
    window.show()
    app.exec()
