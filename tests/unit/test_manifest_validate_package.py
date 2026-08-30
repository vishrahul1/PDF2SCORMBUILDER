from pathlib import Path
from zipfile import ZipFile

from pdf2scorm.manifest import ManifestGenerator
from pdf2scorm.models import PdfInfo, PdfPageInfo
from pdf2scorm.package import ZipPackager
from pdf2scorm.validate import PackageValidator


def test_manifest_validator_and_zip_packager(tmp_path):
    package_dir = tmp_path / "package"
    (package_dir / "css").mkdir(parents=True)
    (package_dir / "js").mkdir()
    (package_dir / "pages").mkdir()
    (package_dir / "index.html").write_text("<html></html>", encoding="utf-8")
    (package_dir / "css" / "style.css").write_text("body{}", encoding="utf-8")
    (package_dir / "js" / "app.js").write_text("window.app = true;", encoding="utf-8")
    (package_dir / "js" / "scorm.js").write_text("window.ScormStore = {};", encoding="utf-8")
    (package_dir / "pages" / "page-001.jpg").write_bytes(b"fake")
    (package_dir / "build.json").write_text("{}", encoding="utf-8")

    pdf_info = PdfInfo(
        source_path=Path("source.pdf"),
        filename="source.pdf",
        title="Source",
        metadata_title=None,
        author=None,
        subject=None,
        pdf_version="PDF 1.7",
        page_count=1,
        pages=(PdfPageInfo(1, 612, 792),),
        encrypted=False,
    )

    ManifestGenerator().generate(package_dir, pdf_info)
    validation = PackageValidator().validate(package_dir, pdf_info)

    assert validation.passed

    output = tmp_path / "course.zip"
    ZipPackager().package(package_dir, output)

    with ZipFile(output) as archive:
        names = set(archive.namelist())

    assert "imsmanifest.xml" in names
    assert "index.html" in names
    assert "package/index.html" not in names
