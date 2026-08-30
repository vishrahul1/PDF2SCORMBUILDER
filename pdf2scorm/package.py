from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from .paths import safe_zip_member


class ZipPackager:
    def package(self, package_dir: Path, output_path: Path) -> Path:
        with ZipFile(output_path, "w", compression=ZIP_DEFLATED) as archive:
            for path in sorted(package_dir.rglob("*")):
                if path.is_file():
                    archive.write(path, safe_zip_member(path, package_dir))
        return output_path
