# PDF-to-FlipBook SCORM Builder Sprint Backlog

## Release Target

V1 production release: a CLI-first converter that creates offline SCORM 1.2 flipbook ZIP packages from PDFs.

## Sprint 0: Project Foundation

Goal: establish the repository, package structure, and test harness.

Stories:

- As a developer, I can install the project locally.
- As a developer, I can run a placeholder `pdf2scorm` CLI command.
- As QA, I can run the test suite.

Tasks:

- Create Python package layout.
- Add `pyproject.toml`.
- Add CLI entry point.
- Add pytest configuration.
- Add README skeleton.
- Add fixture directory.

Acceptance criteria:

- `pdf2scorm --help` runs.
- `pytest` runs.
- Package imports successfully.

## Sprint 1: PDF Inspection And Configuration

Goal: accept PDFs, inspect metadata, and validate settings.

Tasks:

- Implement `ConversionConfig`.
- Validate source path, DPI, quality, completion threshold, and watermark options.
- Implement `PdfInspector`.
- Extract page count, dimensions, title, author, subject, version, and encryption status.
- Implement title resolution.
- Add fixture PDFs.
- Add tests for validation, title resolution, and inspection.

Acceptance criteria:

- Valid PDF inspection returns page count and dimensions.
- Encrypted PDFs are rejected.
- Invalid inputs return clear errors.
- Title precedence matches the PRD.

## Sprint 2: Page Rendering Engine

Goal: render every PDF page into local page images.

Tasks:

- Add PyMuPDF dependency.
- Implement `PageRenderer`.
- Implement DPI scaling.
- Implement zero-padded page naming.
- Implement JPEG quality.
- Add optional PNG output.
- Render sequentially.
- Add render progress logging.
- Add tests for padding and page count parity.

Acceptance criteria:

- A valid PDF produces one image per page.
- Page files follow `page-001.jpg` naming.
- Padding expands for 1,000+ pages.
- Rendered page count equals PDF page count.

## Sprint 3: Static Flipbook MVP

Goal: generate a standalone viewer with single-page navigation.

Tasks:

- Create `index.html`.
- Create `css/style.css`.
- Create `js/app.js`.
- Inject runtime config.
- Render single-page mode.
- Add previous and next controls.
- Add page indicator.
- Add disabled boundary states.
- Add image alt text.
- Add browser tests for first page, previous, and next.

Acceptance criteria:

- `index.html` opens without a server.
- First page appears.
- Previous is disabled on page 1.
- Next advances pages.
- Next is disabled on final page.

## Sprint 4: SCORM Runtime And Fallback Storage

Goal: persist progress, resume position, and communicate SCORM 1.2 state.

Tasks:

- Implement `js/scorm.js`.
- Implement SCORM API discovery.
- Implement initialize, load, save, commit, and finish.
- Store `lesson_location`.
- Store compact `suspend_data`.
- Store score min, max, and raw.
- Implement highest-page progress.
- Implement completion threshold.
- Implement localStorage fallback.
- Add periodic commit.
- Add unload handling.
- Add SCORM simulator tests.
- Add localStorage resume browser test.

Acceptance criteria:

- `LMSInitialize("")` is called when an API exists.
- Initial status becomes `incomplete`.
- Progress equals highest page divided by total pages.
- Status becomes `completed` at threshold.
- Completed status does not revert.
- No LMS API does not block viewing.
- localStorage resume works.

## Sprint 5: Manifest, Validation, And ZIP Packaging

Goal: create a valid SCORM 1.2 package with independent validation.

Tasks:

- Implement `ManifestGenerator`.
- Generate SCORM 1.2 `imsmanifest.xml`.
- List all runtime files under the resource.
- Implement package directory validator.
- Validate XML parseability.
- Validate manifest launch file.
- Validate file references.
- Validate no path traversal.
- Implement ZIP builder.
- Add result object.
- Add positive and negative integration tests.

Acceptance criteria:

- `imsmanifest.xml` is at ZIP root.
- `index.html` is at ZIP root.
- Manifest declares `ADL SCORM` and `1.2`.
- Manifest resource launches `index.html`.
- Every listed file exists.
- ZIP contains no outer directory.
- Package is not emitted when validation fails.

## Sprint 6: Desktop Spread And Responsive Mobile

Goal: support book-style desktop reading and mobile single-page reading.

Tasks:

- Implement spread-pairing function.
- Render cover as `[blank][page 1]`.
- Render pages 2 and 3 as a spread.
- Render unmatched final page with blank placeholder.
- Add one/two-page toggle.
- Add responsive breakpoint.
- Force visual single-page mode on mobile.
- Preserve stored desktop preference.
- Add unit tests for spread pairs.
- Add browser tests for desktop and mobile layouts.

Acceptance criteria:

- Cover behavior is correct.
- Spread pairing is correct.
- Final odd-page behavior is correct.
- Mobile viewport renders one page.
- Returning to desktop restores spread preference.

## Sprint 7: Navigation, Zoom, Fullscreen, Keyboard, And Swipe

Goal: complete expected learner controls.

Tasks:

- Add first and last controls.
- Add direct page input.
- Add zoom in and zoom out.
- Add fit command.
- Add fullscreen command.
- Add keyboard shortcuts.
- Prevent shortcuts from interfering with page input.
- Add swipe detection.
- Add ARIA labels and focus states.
- Add browser tests for controls.

Acceptance criteria:

- First, previous, next, last, and direct page work.
- Invalid page numbers are handled safely.
- Zoom range is `0.5` to `2.5`.
- Fit resets zoom to `1`.
- Fullscreen failures do not break the app.
- Keyboard shortcuts work outside inputs.
- Horizontal swipe navigates.

## Sprint 8: Page-Turn Animation

Goal: add deterministic CSS 3D page-turn animation.

Tasks:

- Add animation state model.
- Render destination pages under the turning page.
- Add CSS perspective and 3D transforms.
- Implement next animation.
- Implement previous animation.
- Lock navigation while animating.
- Add reduced-motion fallback.
- Add browser tests for animation completion and double-click lockout.

Acceptance criteria:

- Next turns right to left.
- Previous turns left to right.
- Navigation is ignored while animation is running.
- Final state matches requested destination page.
- Reduced-motion users are supported.

## Sprint 9: Watermark System

Goal: support optional branding overlays without modifying rendered page images.

Tasks:

- Add watermark CLI options.
- Validate watermark image path.
- Copy watermark to `assets/watermark.png`.
- Add watermark config to runtime.
- Render watermark overlay on page content.
- Implement position mapping.
- Implement opacity conversion.
- Implement cover include/exclude behavior.
- Exclude blank placeholders.
- Add unit and browser tests.

Acceptance criteria:

- Watermark is optional.
- Default position is center.
- Default width is 25%.
- 90% transparency maps to opacity `0.10`.
- Logo aspect ratio is preserved.
- Blank placeholders have no watermark.
- Cover behavior respects configuration.

## Sprint 10: CLI Polish, Reports, And Documentation

Goal: make the product usable by non-developer operators.

Tasks:

- Finalize CLI command structure.
- Add conversion progress output.
- Add human-readable result report.
- Add warning for large ZIPs.
- Add installation docs.
- Add CLI usage docs.
- Add LMS upload docs.
- Add troubleshooting docs.
- Add sample commands.

Acceptance criteria:

- Successful conversion prints output path, page count, ZIP size, and validation result.
- Failed conversion prints a clear error and non-zero exit code.
- Documentation covers common settings and failure modes.

## Sprint 11: End-To-End QA And Release Hardening

Goal: verify the V1 acceptance criteria.

Tasks:

- Add end-to-end conversion test.
- Add representative sample PDFs.
- Add large PDF smoke test.
- Run Playwright desktop tests.
- Run Playwright mobile tests.
- Run SCORM simulator tests.
- Manually test package in SCORM Cloud or target LMS.
- Fix release-blocking bugs.
- Freeze V1 defaults.
- Set version to `1.0.0`.

Acceptance criteria:

- All automated tests pass.
- Generated sample package validates.
- Generated sample package runs offline.
- SCORM simulator verifies lifecycle and completion.
- Manual LMS smoke test is documented.

## Cross-Cutting Work

Security:

- Sanitize filenames.
- Reject traversal paths.
- Avoid shell execution.
- Keep ZIP member paths generated internally.
- Use isolated temporary directories.
- Clean temporary files.
- Avoid logging document content.

Accessibility:

- Use semantic buttons.
- Add ARIA labels.
- Add visible keyboard focus.
- Add image alt text.
- Expose progress state.
- Document that rendered page images are not full text accessibility.

Performance:

- Render sequentially or with capped concurrency.
- Lazy-load runtime page images.
- Preload current, previous, and next spread only.
- Warn above large package thresholds.

## Requirement Traceability

| PRD Area | Sprint |
| --- | --- |
| PDF input and inspection | Sprint 1 |
| Page rendering and optimization | Sprint 2 |
| Static flipbook MVP | Sprint 3 |
| SCORM tracking and resume | Sprint 4 |
| Manifest and ZIP packaging | Sprint 5 |
| Desktop spread and mobile behavior | Sprint 6 |
| Navigation, zoom, fullscreen, keyboard, swipe | Sprint 7 |
| Page-turn animation | Sprint 8 |
| Watermarks | Sprint 9 |
| CLI, reports, docs | Sprint 10 |
| Release validation | Sprint 11 |

## V1 Release Checklist

- Valid PDF converts.
- Every PDF page becomes one page image.
- Source page count equals generated page count.
- Cover renders independently.
- Spread pairing is correct.
- Single mode works.
- Mobile mode works.
- Navigation controls work.
- Zoom works.
- Fullscreen works.
- Keyboard works.
- Swipe works.
- Animation does not corrupt state.
- Current page persists.
- Highest page persists.
- View mode persists.
- SCORM initialization works.
- SCORM score is written.
- Completion threshold works.
- localStorage fallback works.
- Manifest is valid XML.
- SCORM 1.2 metadata is present.
- ZIP has root-level `imsmanifest.xml`.
- ZIP has no outer directory.
- Package has no remote runtime dependencies.
- Optional watermark works.
- Documentation is complete.
