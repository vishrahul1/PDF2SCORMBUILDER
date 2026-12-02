from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import ConversionConfig
from .converter import Converter
from .errors import Pdf2ScormError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pdf2scorm", description="Convert PDFs to SCORM 1.2 flipbook ZIP packages.")
    subparsers = parser.add_subparsers(dest="command")

    convert = subparsers.add_parser("convert", help="Convert a PDF into a SCORM 1.2 ZIP.")
    convert.add_argument("source", help="Source PDF path.")
    convert.add_argument("--output", "-o", help="Output ZIP path.")
    convert.add_argument("--title", help="Course title.")
    convert.add_argument("--completion-threshold", type=int, default=100, help="Completion threshold percentage.")
    convert.add_argument("--dpi", type=int, default=144, help="Render DPI.")
    convert.add_argument("--quality", type=int, default=88, help="JPEG quality.")
    convert.add_argument("--image-format", default="jpg", choices=["jpg", "jpeg", "png"], help="Rendered page image format.")
    convert.add_argument("--watermark", type=Path, help="Optional watermark image.")
    convert.add_argument(
        "--watermark-position",
        default="center",
        choices=["center", "top-left", "top-right", "bottom-left", "bottom-right"],
    )
    convert.add_argument("--watermark-width", type=int, default=25, help="Watermark width as a page percentage.")
    convert.add_argument("--watermark-transparency", type=int, default=90, help="Watermark transparency percentage.")
    convert.add_argument("--no-watermark-cover", action="store_true", help="Do not show watermark on page 1.")
    convert.add_argument("--preserve-build-dir", action="store_true", help="Keep temporary build directory for debugging.")
    convert.add_argument("--offline-html", action="store_true", help="Create an offline flipbook ZIP without SCORM manifest.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "convert":
        parser.print_help()
        return 2

    config = ConversionConfig(
        title=args.title,
        completion_threshold=args.completion_threshold,
        dpi=args.dpi,
        jpeg_quality=args.quality,
        image_format=args.image_format,
        watermark_path=args.watermark,
        watermark_position=args.watermark_position,
        watermark_width_percent=args.watermark_width,
        watermark_transparency_percent=args.watermark_transparency,
        watermark_cover=not args.no_watermark_cover,
        preserve_build_dir=args.preserve_build_dir,
        offline_html=args.offline_html,
    )

    try:
        result = Converter(config).convert(args.source, args.output)
    except Pdf2ScormError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 1

    if args.offline_html:
        print("Offline HTML flipbook package successfully generated.")
    else:
        print("SCORM 1.2 package successfully generated.")
    print(f"Title: {result.title}")
    print(f"Pages: {result.page_count}")
    print(f"Output: {result.output_path}")
    print(f"Size: {result.zip_size_bytes} bytes")
    print("Validation: passed")
    if result.build_dir:
        print(f"Build directory: {result.build_dir}")
    if result.zip_size_bytes > 500 * 1024 * 1024:
        print("Warning: package exceeds 500 MB.")
    elif result.zip_size_bytes > 250 * 1024 * 1024:
        print("Warning: package exceeds 250 MB.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
