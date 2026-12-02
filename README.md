# pdf2scorm

CLI-first PDF-to-FlipBook SCORM 1.2 builder.

## Install

```text
pip install -e .
```

For the desktop UI:

```text
pip install -e ".[gui]"
pdf2scorm-ui
```

## Build Windows EXE

```text
pip install -e ".[gui,exe]"
python tools/build_windows_exe.py
```

The default build creates:

```text
dist\PDF2SCORMBuilder\PDF2SCORMBuilder.exe
```

Use `python tools/build_windows_exe.py --onefile` only when you need a single EXE file; the folder build starts faster for this PySide desktop app.

## Convert A PDF

```text
pdf2scorm convert source.pdf --output course.zip
```

Useful options:

```text
pdf2scorm convert source.pdf --output course.zip --title "Course Title" --completion-threshold 100 --dpi 144 --quality 88
pdf2scorm convert source.pdf --output course.zip --watermark logo.png --watermark-transparency 90
```

The generated ZIP contains a static offline flipbook and SCORM 1.2 runtime tracking.

To create an offline flipbook ZIP without SCORM manifest metadata:

```text
pdf2scorm convert source.pdf --output flipbook.zip --offline-html
```

## Notes

- Password-protected PDFs are rejected.
- The PDF is rendered to page images, preserving layout and diagrams.
- The viewer falls back to localStorage when no LMS SCORM API is present.
- Generated page images are visual assets and are not equivalent to fully accessible PDF text.
