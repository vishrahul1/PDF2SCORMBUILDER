from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .models import PdfInfo, ValidationResult


REMOTE_URL_RE = re.compile(r"https?://|//[A-Za-z0-9.-]+", re.IGNORECASE)


class PackageValidator:
    def validate(self, package_dir: Path, pdf_info: PdfInfo, require_scorm: bool = True) -> ValidationResult:
        result = ValidationResult(passed=True)
        self._check(
            result,
            "manifest_exists",
            not require_scorm or (package_dir / "imsmanifest.xml").is_file(),
            "Missing imsmanifest.xml.",
        )
        self._check(result, "index_exists", (package_dir / "index.html").is_file(), "Missing index.html.")
        self._check(result, "style_exists", (package_dir / "css" / "style.css").is_file(), "Missing css/style.css.")
        self._check(result, "app_exists", (package_dir / "js" / "app.js").is_file(), "Missing js/app.js.")
        self._check(result, "scorm_exists", (package_dir / "js" / "scorm.js").is_file(), "Missing js/scorm.js.")

        page_files = list((package_dir / "pages").glob("page-*.*")) if (package_dir / "pages").exists() else []
        self._check(
            result,
            "page_count",
            len(page_files) == pdf_info.page_count,
            f"Expected {pdf_info.page_count} page images, found {len(page_files)}.",
        )

        manifest_files: set[str] = set()
        manifest_path = package_dir / "imsmanifest.xml"
        if manifest_path.exists():
            try:
                root = ET.parse(manifest_path).getroot()
                result.checks["manifest_xml"] = True
                text_values = [element.text or "" for element in root.iter()]
                self._check(result, "scorm_schema", "ADL SCORM" in text_values, "Manifest does not declare ADL SCORM.")
                self._check(result, "scorm_version", "1.2" in text_values, "Manifest does not declare SCORM 1.2.")
                hrefs = [element.attrib.get("href") for element in root.iter() if element.attrib.get("href")]
                self._check(result, "launch_file", "index.html" in hrefs, "Manifest does not launch index.html.")
                manifest_files = {href for href in hrefs if href != "index.html"} | {"index.html"}
            except ET.ParseError as exc:
                self._check(result, "manifest_xml", False, f"Manifest XML is invalid: {exc}")
        elif require_scorm:
            result.checks["manifest_xml"] = False

        for rel_path in manifest_files:
            self._check(
                result,
                f"manifest_file:{rel_path}",
                (package_dir / rel_path).is_file(),
                f"Manifest references missing file: {rel_path}",
            )

        for path in package_dir.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(package_dir).as_posix()
            safe = not rel.startswith("/") and ".." not in rel.split("/")
            self._check(result, f"safe_path:{rel}", safe, f"Unsafe package path: {rel}")
            if path.suffix.lower() in {".html", ".css", ".js"}:
                text = path.read_text(encoding="utf-8", errors="ignore")
                self._check(result, f"offline:{rel}", REMOTE_URL_RE.search(text) is None, f"Remote URL found in {rel}")

        result.passed = not result.errors and all(result.checks.values())
        return result

    def _check(self, result: ValidationResult, name: str, passed: bool, message: str) -> None:
        result.checks[name] = passed
        if not passed:
            result.errors.append(message)
