from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


APP_NAME = "PDF2SCORMBuilder"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the PDF to SCORM Windows desktop executable.")
    parser.add_argument("--onefile", action="store_true", help="Build a single EXE. Startup is slower than the default folder build.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    icon_path = root / "build_assets" / "pdf2scorm.ico"
    create_icon(icon_path)

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        APP_NAME,
        "--icon",
        str(icon_path),
        "--hidden-import",
        "pdf2scorm.qt_gui",
        "--hidden-import",
        "pymupdf",
        "--add-data",
        f"{root / 'pdf2scorm' / 'templates'}{os.pathsep}pdf2scorm/templates",
    ]
    if args.onefile:
        command.append("--onefile")
    command.append(str(root / "pdf2scorm" / "ui_entry.py"))

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("PyInstaller is not installed. Run: python -m pip install pyinstaller", file=sys.stderr)
        return 1

    completed = subprocess.run(command, cwd=root)
    if completed.returncode != 0:
        return completed.returncode

    if args.onefile:
        exe_path = root / "dist" / f"{APP_NAME}.exe"
    else:
        exe_path = root / "dist" / APP_NAME / f"{APP_NAME}.exe"
    print(f"Built: {exe_path}")
    return 0


def create_icon(path: Path) -> None:
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath, QPen

    app = QGuiApplication.instance() or QGuiApplication([])
    _ = app

    size = 256
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    badge = QPainterPath()
    badge.addRoundedRect(QRectF(20, 20, 216, 216), 44, 44)
    painter.fillPath(badge, QColor("#24292f"))

    page = QPainterPath()
    page.addRoundedRect(QRectF(68, 44, 122, 158), 14, 14)
    painter.fillPath(page, QColor("#ffffff"))

    fold = QPainterPath()
    fold.moveTo(158, 44)
    fold.lineTo(190, 76)
    fold.lineTo(158, 76)
    fold.closeSubpath()
    painter.fillPath(fold, QColor("#dce3ea"))

    painter.setPen(QPen(QColor("#2f3438"), 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(86, 105), QPointF(172, 105))
    painter.drawLine(QPointF(86, 128), QPointF(160, 128))
    painter.drawLine(QPointF(86, 151), QPointF(150, 151))

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#1b7f64"))
    painter.drawRoundedRect(QRectF(46, 160, 164, 48), 18, 18)

    font = QFont("Segoe UI", 22, QFont.Weight.Bold)
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(QRectF(46, 160, 164, 48), Qt.AlignmentFlag.AlignCenter, "SCORM")

    painter.end()

    path.parent.mkdir(parents=True, exist_ok=True)
    if not image.save(str(path), "ICO"):
        raise RuntimeError(f"Could not write icon: {path}")


if __name__ == "__main__":
    raise SystemExit(main())
