from pathlib import Path

from pdf2scorm.paths import page_image_name, sanitize_stem, safe_zip_member


def test_sanitize_stem_removes_unsafe_characters():
    assert sanitize_stem("../../My Course!.pdf") == "My_Course"


def test_page_image_name_uses_minimum_three_digit_padding():
    assert page_image_name(7, 8, "jpg") == "page-007.jpg"


def test_page_image_name_expands_padding_for_large_documents():
    assert page_image_name(7, 2000, "jpg") == "page-0007.jpg"


def test_safe_zip_member_is_relative(tmp_path):
    root = tmp_path / "pkg"
    target = root / "js" / "app.js"
    target.parent.mkdir(parents=True)
    target.write_text("", encoding="utf-8")

    assert safe_zip_member(target, root) == "js/app.js"
