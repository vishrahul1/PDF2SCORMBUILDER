# CLI Usage

Convert a PDF into a SCORM 1.2 ZIP:

```text
pdf2scorm convert source.pdf --output course.zip
```

Common options:

```text
--title "Course Title"
--completion-threshold 100
--dpi 144
--quality 88
--image-format jpg
--watermark logo.png
--watermark-position center
--watermark-width 25
--watermark-transparency 90
--no-watermark-cover
--offline-html
```

The command exits with `0` on success, `1` for conversion or validation failures, and `2` for invalid usage.

Use `--offline-html` to create a standalone flipbook ZIP without `imsmanifest.xml`.
