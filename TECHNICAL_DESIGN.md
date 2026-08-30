# PDF-to-FlipBook SCORM Builder Technical Design

## 1. Purpose

`pdf2scorm` converts a source PDF into an offline HTML flipbook packaged as a valid SCORM 1.2 ZIP. The first production release is CLI-first, with a reusable Python engine that can later support a desktop app, REST API, or web UI.

The architecture is split into three layers:

1. Conversion engine: PDF inspection and page rendering.
2. Flipbook runtime: static HTML, CSS, and JavaScript learner experience.
3. SCORM packaging/runtime: SCORM adapter, manifest generation, validation, and ZIP assembly.

## 2. V1 Scope

V1 includes PDF input validation, metadata inspection, page rendering, static flipbook generation, desktop spreads, mobile single-page mode, CSS page-turn animation, zoom, fullscreen, keyboard and swipe navigation, optional watermarks, SCORM 1.2 tracking, localStorage fallback, manifest generation, package validation, ZIP creation, CLI, and automated tests.

V1 excludes PDF editing, OCR editing, quizzes, SCORM 2004, xAPI, annotations, search, cloud hosting, and collaborative authoring.

## 3. Technology Stack

- Python 3.11+
- PyMuPDF for PDF inspection and rendering
- Pillow only if post-render image processing becomes necessary
- Standard-library `xml.etree.ElementTree` for manifest XML
- Standard-library `zipfile` for packaging
- `argparse` or `typer` for CLI
- `pytest` for unit and integration tests
- Playwright for browser smoke tests
- Static HTML, CSS, and vanilla JavaScript for generated courses

Generated packages must have no remote runtime dependencies.

## 4. Repository Layout

```text
pdf2scorm/
  __init__.py
  config.py
  converter.py
  inspect.py
  render.py
  runtime.py
  manifest.py
  validate.py
  package.py
  paths.py
  cli.py

pdf2scorm/templates/
  index.html
  css/style.css
  js/app.js
  js/scorm.js

tests/
  unit/
  integration/
  browser/
  fixtures/

docs/
  cli.md
  lms-deployment.md

pyproject.toml
README.md
```

## 5. Public API

```python
from pdf2scorm import Converter
from pdf2scorm.config import ConversionConfig

config = ConversionConfig(
    completion_threshold=90,
    dpi=144,
    jpeg_quality=88,
)

result = Converter(config).convert(
    source="book.pdf",
    output="book_scorm12_flipbook.zip",
)
```

`ConversionResult` should include:

- `success`
- `source_filename`
- `title`
- `page_count`
- `output_path`
- `zip_size_bytes`
- `validation`
- `warnings`

## 6. Configuration Model

Defaults:

| Setting | Default |
| --- | --- |
| Output format | SCORM 1.2 |
| Launch file | `index.html` |
| Completion threshold | `90` |
| DPI | `144` |
| JPEG quality | `88` |
| Page format | `jpg` |
| Desktop view mode | `spread` |
| Mobile view mode | `single` |
| Animation duration | `740ms` |
| Resume | enabled |
| Watermark | disabled unless provided |
| Watermark position | `center` |
| Watermark width | `25%` |
| Watermark transparency | `90%` |

Validation rules:

- DPI must be `96` to `300`.
- JPEG quality must be `1` to `100`.
- Completion threshold must be `1` to `100`.
- Watermark position must be `center`, `top-left`, `top-right`, `bottom-left`, or `bottom-right`.
- Input PDF must exist and have a `.pdf` extension.
- Password-protected PDFs are rejected.

## 7. Conversion Pipeline

`Converter.convert()` executes:

1. Create an isolated temporary build directory.
2. Validate the source path and configuration.
3. Inspect the PDF.
4. Resolve the course title.
5. Render pages into `pages/`.
6. Copy flipbook runtime files.
7. Copy optional watermark into `assets/watermark.png`.
8. Generate runtime configuration and `build.json`.
9. Generate `imsmanifest.xml`.
10. Validate the package directory independently.
11. Build the final ZIP with files at the ZIP root.
12. Return a result object.
13. Clean temporary files unless debugging is enabled.

Each stage should be independently testable.

## 8. PDF Inspection

`PdfInspector.inspect(path) -> PdfInfo`

Extract:

- Source filename
- Metadata title
- Author and subject when present
- PDF version
- Page count
- First-page dimensions
- Per-page dimensions
- Orientation
- Encryption status

Title precedence:

1. Explicit user title
2. PDF metadata title
3. Sanitized source filename

Cover-page title extraction is deferred for V1 unless it can be implemented without OCR fragility.

## 9. Page Rendering

`PageRenderer.render(pdf_info, output_dir, config) -> list[PageAsset]`

Output naming:

```text
pages/page-001.jpg
pages/page-002.jpg
pages/page-003.jpg
```

Padding:

```python
padding = max(3, len(str(page_count)))
```

Rendering rules:

- Use PyMuPDF matrix scaling from DPI.
- Render sequentially for predictable memory use.
- Default to JPEG at quality `88`.
- Never execute PDF-embedded JavaScript.
- Never load external document URLs.
- Never hold all page bitmaps in memory.

## 10. Generated Package Structure

```text
imsmanifest.xml
index.html
build.json
css/style.css
js/app.js
js/scorm.js
pages/page-001.jpg
assets/watermark.png
```

`assets/watermark.png` is included only when configured.

## 11. Flipbook Runtime

Runtime state:

```javascript
{
  page: 1,
  highest: 1,
  totalPages: 0,
  viewMode: "spread",
  zoom: 1,
  animating: false,
  completed: false
}
```

Desktop spread rules:

- Page 1 renders as `[blank][page 1]`.
- Pages 2 and 3 render as `[page 2][page 3]`.
- Later spreads continue in pairs.
- An unmatched final page renders as `[final page][blank]`.
- Blank placeholders never receive watermarks.

Mobile rules:

- Breakpoint: `max-width: 760px`.
- Mobile forces visual single-page mode.
- Stored desktop view preference remains unchanged.
- Returning to desktop restores the stored preference.

Required controls:

- First
- Previous
- Next
- Last
- Direct page input
- Zoom in
- Zoom out
- Fit
- Fullscreen
- One/two-page toggle
- Progress indicator

Boundary controls must be disabled when invalid.

## 12. Animation

Page turns use CSS 3D transforms:

- `perspective`
- `transform-style: preserve-3d`
- `backface-visibility: hidden`
- `rotateY()`

Navigation must lock while `animating === true`. Destination pages must be rendered underneath before the animation starts.

## 13. Zoom And Fullscreen

Zoom limits:

- Minimum: `0.5`
- Maximum: `2.5`
- Step: `0.1`
- Fit: reset to `1`

Fullscreen uses `requestFullscreen()` and `exitFullscreen()`. Failures are caught and do not break the viewer.

## 14. Watermarks

Watermarks are HTML overlays, not modifications to rendered page images.

Opacity conversion:

```javascript
opacity = 1 - transparencyPercent / 100;
```

Rules:

- Preserve logo aspect ratio.
- Apply only to real page content.
- Exclude blank placeholders.
- Respect cover include/exclude configuration.
- Render correctly on static and turning pages.

## 15. SCORM Runtime

`js/scorm.js` exposes `ScormStore`:

- `initialize()`
- `load()`
- `save(state)`
- `commit()`
- `finish()`

API discovery checks `window.API`, parent windows up to 20 levels, and `window.opener.API`.

SCORM calls:

- `LMSInitialize("")`
- `LMSGetValue(key)`
- `LMSSetValue(key, value)`
- `LMSCommit("")`
- `LMSFinish("")`

Required data:

- `cmi.core.lesson_status`
- `cmi.core.lesson_location`
- `cmi.core.score.raw`
- `cmi.core.score.min`
- `cmi.core.score.max`
- `cmi.suspend_data`

On first launch, empty or `not attempted` status becomes `incomplete`.

Progress:

```javascript
progress = Math.round((highestPageViewed / totalPages) * 100);
```

Completion:

```javascript
if (progress >= completionThreshold) {
  lesson_status = "completed";
}
```

Completion must not revert after the threshold is reached.

Commit strategy:

- Commit after navigation.
- Commit after view-mode changes.
- Commit after persisted zoom changes.
- Commit every 60 seconds.
- Save, commit, and finish on unload.

## 16. Standalone Fallback

If no SCORM API exists, the viewer must continue silently using localStorage.

Storage key:

```text
scorm_flipbook_<document_identifier>
```

Stored payload:

```json
{
  "page": 5,
  "highest": 8,
  "viewMode": "spread",
  "zoom": 1,
  "completed": false
}
```

## 17. Manifest Generation

`ManifestGenerator.generate(package_files, config, pdf_info) -> str`

Requirements:

- `imsmanifest.xml` at package root.
- SCORM schema: `ADL SCORM`.
- Schema version: `1.2`.
- One organization.
- One SCO item.
- One resource with `adlcp:scormtype="sco"`.
- Resource `href="index.html"`.
- Every runtime file listed under the resource.
- XML values escaped through structured XML APIs.

## 18. Independent Validation

`PackageValidator.validate(package_dir, pdf_info) -> ValidationResult`

Checks:

- `imsmanifest.xml` exists at root.
- `index.html` exists at root.
- `css/style.css`, `js/app.js`, and `js/scorm.js` exist.
- Rendered image count equals PDF page count.
- Manifest parses as XML.
- Manifest declares SCORM 1.2.
- Manifest launch file is `index.html`.
- Manifest-listed files exist.
- ZIP member paths are relative and contain no traversal.
- No remote runtime URLs are present in HTML, CSS, or JS.

Validation must fail closed: no ZIP should be emitted when validation fails.

## 19. CLI

Primary command:

```text
pdf2scorm convert source.pdf --output course.zip
```

Options:

- `--title`
- `--completion-threshold`
- `--dpi`
- `--quality`
- `--image-format`
- `--watermark`
- `--watermark-position`
- `--watermark-width`
- `--watermark-transparency`
- `--no-watermark-cover`
- `--preserve-build-dir`
- `--offline-html`

Exit codes:

- `0`: success
- `1`: conversion or validation error
- `2`: invalid CLI usage

## 20. Security And Privacy

Required controls:

- Normalize and validate paths.
- Reject traversal input.
- Generate ZIP member paths internally.
- Avoid `shell=True`.
- Use isolated temporary directories.
- Clean temporary files.
- Do not log document page contents.
- Reject encrypted PDFs.
- Do not use remote runtime dependencies.

For local CLI mode, the PDF never leaves the machine.

## 21. Logging

Log events:

- Job started
- PDF inspected
- Render started
- Render progress
- Runtime generated
- Manifest generated
- Validation passed
- ZIP generated
- Job completed

Do not log document text or rendered page content.

## 22. Testing Strategy

Unit tests:

- Config validation
- Title resolution
- Page filename padding
- Spread pairing
- Progress calculation
- Watermark opacity
- Manifest generation
- Path sanitization

Integration tests:

- Valid PDF conversion
- Rendered page count parity
- Package directory validation
- ZIP root structure
- Watermark asset inclusion

Browser tests:

- Viewer loads first page.
- Navigation works.
- Direct page entry works.
- Mobile viewport forces single page.
- Keyboard shortcuts work.
- Zoom and fit work.
- Fullscreen does not throw.
- Swipe navigation works.
- Animation state resolves correctly.

SCORM simulator tests:

- `LMSInitialize` is called.
- Initial status becomes `incomplete`.
- Location is saved.
- Suspend data is saved.
- Score min, max, and raw are saved.
- Completion occurs at threshold.
- Completion does not revert.
- `LMSCommit` and `LMSFinish` are called.

## 23. Requirement Mapping

| PRD Area | Modules | Tests |
| --- | --- | --- |
| PDF input and inspection | `config.py`, `inspect.py`, `cli.py` | Unit, integration |
| Rendering | `render.py` | Unit, integration |
| Flipbook runtime | `runtime.py`, templates | Browser |
| Spread/mobile behavior | `js/app.js`, `css/style.css` | Unit, browser |
| Animation | `js/app.js`, `css/style.css` | Browser |
| Watermarks | `runtime.py`, `js/app.js`, templates | Unit, browser |
| SCORM | `js/scorm.js` | Simulator, browser |
| Manifest | `manifest.py` | Unit, integration |
| Validation and ZIP | `validate.py`, `package.py` | Integration |

## 24. Main Risks

- Large PDFs can create large ZIPs. Mitigate with DPI and JPEG quality settings plus warnings.
- LMS SCORM behavior varies. Mitigate with simulator tests and SCORM Cloud/manual LMS testing.
- Page-turn animation can corrupt state. Mitigate with deterministic state and navigation locking.
- Browser unload can skip persistence. Mitigate by committing during navigation.
- Large images can consume memory. Mitigate with sequential rendering and runtime lazy loading.
- Manifest omissions can break LMS import. Mitigate by generating from actual filesystem entries and validating independently.

## 25. Definition Of Done

V1 is complete when:

- CLI conversion works for representative PDFs.
- Generated ZIPs validate locally.
- Generated courses run offline without a server.
- Desktop and mobile browser smoke tests pass.
- SCORM simulator tests pass.
- Documentation covers installation, CLI usage, output structure, and LMS upload.
- At least one generated package is manually tested in SCORM Cloud or the target LMS.
