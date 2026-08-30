from __future__ import annotations

from pathlib import Path
from zipfile import ZipFile

from pdf2scorm.gui import BulkItem, bulk_row_display_and_tooltips, compact_cell_text, read_excel_pdf_values, write_bulk_template


def write_xlsx(path: Path, rows: list[list[str]]) -> None:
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
            ref = f"{chr(ord('A') + column_number - 1)}{row_number}"
            cells.append(f'<c r="{ref}" t="s"><v>{shared_index(value)}</v></c>')
        row_xml.append(f'<row r="{row_number}">{"".join(cells)}</row>')

    shared_xml = "".join(f"<si><t>{value}</t></si>" for value in shared)
    sheet_xml = "".join(row_xml)
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{shared_xml}</sst>',
        )
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{sheet_xml}</sheetData></worksheet>',
        )


def test_read_excel_pdf_values_uses_named_file_column(tmp_path: Path) -> None:
    workbook = tmp_path / "bulk.xlsx"
    write_xlsx(workbook, [["title", "filename"], ["Intro", "lesson.pdf"], ["Extra", "unit.pdf"]])

    assert read_excel_pdf_values(workbook) == ["lesson.pdf", "unit.pdf"]


def test_read_excel_pdf_values_supports_headerless_first_column(tmp_path: Path) -> None:
    workbook = tmp_path / "bulk.xlsx"
    write_xlsx(workbook, [["lesson.pdf"], ["unit.pdf"]])

    assert read_excel_pdf_values(workbook) == ["lesson.pdf", "unit.pdf"]


def test_write_bulk_template_creates_readable_xlsx(tmp_path: Path) -> None:
    workbook = tmp_path / "template.xlsx"

    write_bulk_template(workbook)

    values = read_excel_pdf_values(workbook)
    assert values == [
        "chapter-01.pdf",
        "D:\\Course PDFs\\chapter-02.pdf",
        "https://example.com/sample.pdf",
    ]


def test_compact_cell_text_shows_file_name_for_paths_and_urls() -> None:
    assert compact_cell_text("D:\\Course PDFs\\chapter-02.pdf") == "chapter-02.pdf"
    assert compact_cell_text("https://example.com/assets/sample.pdf") == "sample.pdf"


def test_bulk_row_display_keeps_full_values_as_tooltips() -> None:
    item = BulkItem(
        "https://example.com/assets/sample.pdf",
        None,
        "Failed",
        error="URL download is not available in this desktop build.",
    )

    display, tooltips = bulk_row_display_and_tooltips(item)

    assert display[0] == "sample.pdf"
    assert display[1] == "sample.pdf"
    assert display[3] == "sample_scorm12_flipbook.zip"
    assert tooltips[0] == "https://example.com/assets/sample.pdf"
    assert tooltips[1] == "https://example.com/assets/sample.pdf"
