# SPDX-FileCopyrightText: 2024 Toon Verstraelen <Toon.Verstraelen@UGent.be>
# SPDX-License-Identifier: LGPL-3.0-or-later
"""Render the pages of a PDF into a new PDF with JPEG bitmaps, or into PNG files.

A rasterized PDF is mainly intended to impede (the quality of) unauthorized copies.
"""

import argparse
import contextlib
import sys
from collections.abc import Iterator, Sequence

import pymupdf

from stepup.core.api import amend
from stepup.core.converters import positive_int
from stepup.core.exceptions import ReportedError, StepUpError
from stepup.core.extapi import (
    check_in_step,
    check_input_file,
    check_positive_int,
    console_script,
    convert_env_var,
    write_step_info,
)
from stepup.core.path import (
    Path,
    check_extension,
    lower_extension,
    make_path_out,
    parent_dir,
    to_slash,
)

from .arguments import check_jpeg_quality, check_page_placeholders, has_page_placeholder
from .converters import jpeg_quality
from .pdf_files import open_pdf

__all__ = ("main",)


@console_script("sr-raster-pdf")
def main(argv: Sequence[str] | None = None) -> None:
    """Run the `sr-raster-pdf` console script."""
    args = parse_args(argv)
    check_input_file(args.pdf, "pdf")
    if args.info is not None:
        check_in_step("--info")
    if args.resolution is None:
        args.resolution = convert_env_var("STEPUP_REPORT_RASTER_RESOLUTION", "100", positive_int)
    if args.extension == ".png":
        paths_png = raster_png(args.pdf, args.path_out, args.resolution)
        if has_page_placeholder(args.path_out):
            amend(out=paths_png)
    else:
        if args.quality is None:
            args.quality = convert_env_var("STEPUP_REPORT_RASTER_QUALITY", "50", jpeg_quality)
        raster_pdf(args.pdf, args.path_out, args.resolution, args.quality)
    if args.info is not None:
        write_step_info(args.info)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse and check the command-line arguments of `sr-raster-pdf`.

    Returns
    -------
    args
        The arguments, with the output file derived from `dest` in `path_out`,
        and its extension in lower case in `extension`.
    """
    parser = argparse.ArgumentParser(
        prog="sr-raster-pdf",
        description="Render the pages of a PDF into a new PDF with JPEG bitmaps, "
        "or into PNG files.",
    )
    parser.add_argument("pdf", type=Path, help="The input PDF file.")
    parser.add_argument(
        "dest",
        type=to_slash,
        help="Output destination: a directory with a trailing slash, or a file. "
        "When it is a directory, the output is a PDF with the name of the input PDF. "
        "A file must have the extension .pdf or .png, which selects the output format. "
        "The name of a PNG file may contain the page placeholders {p}, {0p} and {t}, "
        "and it must contain {p} or {0p} when the input has more than one page.",
    )
    parser.add_argument(
        "--resolution",
        type=int,
        help="The resolution of the bitmap in dots per inch. "
        "The default is ${STEPUP_REPORT_RASTER_RESOLUTION}, or 100 when the variable is not set.",
    )
    parser.add_argument(
        "--quality",
        type=int,
        help="The JPEG quality of the bitmap, from 1 to 100. "
        "The default is ${STEPUP_REPORT_RASTER_QUALITY}, or 50 when the variable is not set. "
        "Only used for PDF output.",
    )
    parser.add_argument(
        "--info",
        metavar="PATH",
        type=Path,
        help="Write a step info file with the dependencies of the step, "
        "including the PNG files named with page placeholders, useful for archiving. "
        "Only possible in a step of StepUp.",
    )
    args = parser.parse_args(argv)
    try:
        check_extension(args.pdf, ".pdf", "pdf")
        args.path_out = make_path_out(
            args.pdf, args.dest, ".pdf", [".png"], reject_existing_dir=True
        )
        check_page_placeholders(args.path_out, [".png"], "dest")
        check_positive_int(args.resolution, "--resolution")
        check_jpeg_quality(args.quality, "--quality")
        if args.info is not None:
            check_extension(args.info, ".json", "--info")
    except StepUpError as exc:
        parser.error(str(exc))
    args.extension = lower_extension(args.path_out)
    return args


def raster_pdf(path_inp: str, path_out: str, resolution: int, quality: int):
    """Convert a PDF into a rasterized version.

    Each output page has the size of the input page as it is displayed,
    i.e. of its crop box, turned by its rotation.

    Parameters
    ----------
    path_inp
        The input PDF file.
    path_out
        The output PDF file, in which each page is a JPEG image.
    resolution
        The resolution of the images in dots per inch.
    quality
        The JPEG quality of the images, from 1 to 100.
    """
    check_extension(path_inp, ".pdf", "path_inp")
    check_extension(path_out, ".pdf", "path_out")
    with open_pdf(path_inp) as src, pymupdf.open() as dst:
        for src_page in src:
            src_page.wrap_contents()
            pix = src_page.get_pixmap(dpi=resolution)
            stream = pix.tobytes(output="jpg", jpg_quality=quality)
            dst_page = dst.new_page(-1, src_page.rect.width, src_page.rect.height)
            dst_page.insert_image(dst_page.rect, stream=stream)
        with _report_write_error(path_out):
            dst.save(path_out, garbage=4, deflate=True, no_new_id=True)


def raster_png(path_inp: str, path_out: str, resolution: int) -> list[str]:
    """Render each page of a PDF into a PNG file.

    Parameters
    ----------
    path_inp
        The input PDF file.
    path_out
        The output PNG file, whose name may contain the placeholders
        in `PAGE_PLACEHOLDERS` of `stepup.report.arguments`.
        It must contain `{p}` or `{0p}` when the input has more than one page.
        When `path_out` contains a placeholder, its directory is created if needed.
    resolution
        The resolution of the PNG files in dots per inch.

    Returns
    -------
    paths_png
        The PNG files that were written, in the order of the pages.
    """
    check_extension(path_inp, ".pdf", "path_inp")
    check_extension(path_out, ".png", "path_out")
    paths_png = []
    with open_pdf(path_inp) as src:
        npage = len(src)
        if npage > 1 and not ("{p}" in path_out or "{0p}" in path_out):
            raise ReportedError(
                f"The input has {npage} pages, so the output must contain {{p}} or {{0p}}, "
                f"got {str(path_out)!r}."
            )
        if has_page_placeholder(path_out):
            # No output is declared in advance, so StepUp does not create the directory.
            Path(parent_dir(path_out)).makedirs_p()
        for ipage, page in enumerate(src, 1):
            path_png = (
                path_out.replace("{p}", str(ipage))
                .replace("{0p}", str(ipage).zfill(len(str(npage))))
                .replace("{t}", str(npage))
            )
            with _report_write_error(path_png):
                page.get_pixmap(dpi=resolution).save(path_png)
            paths_png.append(path_png)
    return paths_png


@contextlib.contextmanager
def _report_write_error(path_out: str) -> Iterator[None]:
    """Turn an I/O error of PyMuPDF, while writing `path_out`, into a `ReportedError`."""
    try:
        yield
    except pymupdf.mupdf.FzErrorSystem as exc:
        raise ReportedError(f"Could not write {path_out}: {exc}") from exc


if __name__ == "__main__":
    sys.exit(main())
